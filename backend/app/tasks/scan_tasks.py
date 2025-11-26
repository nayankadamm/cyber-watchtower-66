"""
Celery Tasks for Security Scans
"""
from celery import Task
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Scan, ScanStatus, Vulnerability, NmapResult, SQLMapResult
from app.services.docker_service import docker_service
import logging
import json
import os
from datetime import datetime
import time

logger = logging.getLogger(__name__)


class DatabaseTask(Task):
    """Base task with database session management"""
    _db = None

    @property
    def db(self):
        if self._db is None:
            self._db = SessionLocal()
        return self._db

    def after_return(self, *args, **kwargs):
        if self._db is not None:
            self._db.close()
            self._db = None


def parse_and_save_nmap_results(db, scan: Scan, scan_results: dict):
    """
    Parse Nmap scan results and save to normalized tables
    
    Args:
        db: Database session
        scan: Scan object
        scan_results: Raw Nmap results JSON
    """
    try:
        # Extract overall scan metrics from summary
        summary = scan_results.get("summary", {})
        
        # Create NmapResult entry
        nmap_result = NmapResult(
            scan_id=scan.id,
            total_ports_scanned=summary.get("total_ports_scanned", 0),
            open_ports=summary.get("open_ports", 0),
            closed_ports=summary.get("total_ports_scanned", 0) - summary.get("open_ports", 0),
            filtered_ports=0,  # Not provided in current results
            host_status="up",  # Assume up if scan completed
            os_detection=None  # Can be added when Nmap provides it
        )
        db.add(nmap_result)
        
        # Parse vulnerabilities from open ports
        vulnerabilities = scan_results.get("vulnerabilities", [])
        
        for vuln_data in vulnerabilities:
            # Get severity
            severity = vuln_data.get("severity", "info")
            
            # Create Vulnerability entry
            vulnerability = Vulnerability(
                scan_id=scan.id,
                user_id=scan.user_id,
                severity=severity,
                title=vuln_data.get("title", "Unknown vulnerability"),
                description=vuln_data.get("description", ""),
                recommendation=vuln_data.get("recommendation", "Review and assess risk"),
                port=vuln_data.get("port"),
                service=vuln_data.get("service"),
                product=vuln_data.get("product"),
                version=vuln_data.get("version"),
                cve_id=vuln_data.get("cve_id")
            )
            db.add(vulnerability)
        
        db.commit()
        logger.info(f"Saved {len(vulnerabilities)} vulnerabilities and Nmap metrics for scan {scan.id}")
        
    except Exception as e:
        logger.error(f"Error parsing Nmap results for scan {scan.id}: {e}", exc_info=True)
        db.rollback()
        raise


def parse_and_save_sqlmap_results(db, scan: Scan, scan_results: dict):
    """
    Parse SQLMap scan results and save to normalized tables
    
    Args:
        db: Database session
        scan: Scan object
        scan_results: Raw SQLMap results JSON
    """
    try:
        # Extract summary data
        summary = scan_results.get("summary", {})
        metadata = scan_results.get("metadata", {})
        
        # Create SQLMapResult entry
        sqlmap_result = SQLMapResult(
            scan_id=scan.id,
            target_url=scan_results.get("target_url", scan.target_url),
            vulnerable=scan_results.get("vulnerable", False),
            database_type=scan_results.get("database_type"),
            database_version=scan_results.get("database_version"),
            total_injection_points=summary.get("total_injection_points", 0),
            injection_points=scan_results.get("injection_points", []),
            duration_seconds=summary.get("duration_seconds"),
            scanner_version=metadata.get("scanner_version"),
            raw_output=scan_results.get("raw_output", "")[:5000]  # Truncate to 5000 chars
        )
        db.add(sqlmap_result)
        
        # Parse vulnerabilities from SQLMap results
        vulnerabilities = scan_results.get("vulnerabilities", [])
        
        for vuln_data in vulnerabilities:
            # Get severity
            severity = vuln_data.get("severity", "high")  # Default to high for SQLi
            
            # Create Vulnerability entry
            vulnerability = Vulnerability(
                scan_id=scan.id,
                user_id=scan.user_id,
                severity=severity,
                title=vuln_data.get("title", "SQL Injection Detected"),
                description=vuln_data.get("description", "SQL injection vulnerability detected"),
                recommendation=vuln_data.get("remediation", "Use parameterized queries or prepared statements"),
                # SQLMap-specific fields (store in description if needed)
                cve_id=vuln_data.get("cwe_id", "CWE-89"),  # SQL Injection CWE
            )
            db.add(vulnerability)
        
        db.commit()
        logger.info(f"Saved {len(vulnerabilities)} vulnerabilities and SQLMap metrics for scan {scan.id}")
        
    except Exception as e:
        logger.error(f"Error parsing SQLMap results for scan {scan.id}: {e}", exc_info=True)
        db.rollback()
        raise



@celery_app.task(base=DatabaseTask, bind=True, name="app.tasks.scan_tasks.execute_scan")
def execute_scan_task(self, scan_id: int):
    """
    Execute a security scan asynchronously
    
    Args:
        scan_id: The ID of the scan to execute
        
    Returns:
        dict: Scan results
    """
    db = self.db
    
    try:
        # Get scan from database
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        
        if not scan:
            logger.error(f"Scan {scan_id} not found")
            return {"error": "Scan not found"}
        
        logger.info(f"Starting scan {scan_id}: {scan.scan_type} on {scan.target_url}")
        
        # Update scan status to running
        scan.status = ScanStatus.RUNNING
        scan.started_at = datetime.utcnow()
        scan.progress = 10
        db.commit()
        
        # Update progress
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "progress": 10,
                "status": "Starting scan..."
            }
        )
        
        # Run the scan using Docker service
        logger.info(f"Launching Docker container for scan {scan_id}")
        scan.progress = 20
        db.commit()
        
        result = docker_service.run_scan(
            scan_id=str(scan_id),
            target_url=scan.target_url,
            scan_type=scan.scan_type
        )
        
        if not result.get("success"):
            # Scan failed
            logger.error(f"Scan {scan_id} failed: {result.get('error')}")
            scan.status = ScanStatus.FAILED
            scan.completed_at = datetime.utcnow()
            db.commit()
            
            return {
                "scan_id": scan_id,
                "status": "failed",
                "error": result.get("error")
            }
        
        # Container started successfully
        scan.container_id = result.get("container_id")
        scan.progress = 50
        db.commit()
        
        logger.info(f"Container {scan.container_id} started for scan {scan_id}")
        
        # Update progress - scanning in progress
        self.update_state(
            state="PROGRESS",
            meta={
                "scan_id": scan_id,
                "progress": 50,
                "status": "Scanning in progress..."
            }
        )
        
        # Wait for scan to complete and read results
        # Check for results file
        output_dir = f"/tmp/scan_output/{scan_id}"
        results_file = f"{output_dir}/{scan_id}_results.json"
        progress_file = f"{output_dir}/{scan_id}_progress.json"
        
        import time
        max_wait = 300  # 5 minutes max wait
        waited = 0
        
        while waited < max_wait:
            # Check if results file exists
            if os.path.exists(results_file):
                logger.info(f"Results file found for scan {scan_id}")
                break
                
            # Update progress from progress file if it exists
            if os.path.exists(progress_file):
                try:
                    with open(progress_file, 'r') as f:
                        progress_data = json.load(f)
                        current_progress = progress_data.get("progress", scan.progress)
                        if current_progress > scan.progress:
                            scan.progress = current_progress
                            db.commit()
                            
                            self.update_state(
                                state="PROGRESS",
                                meta={
                                    "scan_id": scan_id,
                                    "progress": current_progress,
                                    "status": progress_data.get("message", "Scanning...")
                                }
                            )
                except Exception as e:
                    logger.warning(f"Error reading progress file: {e}")
            
            time.sleep(2)
            waited += 2
        
        # Read final results
        if os.path.exists(results_file):
            try:
                with open(results_file, 'r') as f:
                    scan_results = json.load(f)
                
                logger.info(f"Scan {scan_id} completed successfully")
                
                # Update scan status
                scan.status = ScanStatus.COMPLETED
                scan.progress = 100
                scan.completed_at = datetime.utcnow()
                db.commit()
                
                # Parse and save to normalized tables
                try:
                    # Use Enum value for comparison; scan.scan_type is a ScanType enum
                    scan_type_value = getattr(scan.scan_type, "value", scan.scan_type)
                    
                    if scan_type_value == "nmap":
                        parse_and_save_nmap_results(db, scan, scan_results)
                        logger.info(f"Successfully saved normalized Nmap data for scan {scan_id}")
                    elif scan_type_value == "sqlmap":
                        parse_and_save_sqlmap_results(db, scan, scan_results)
                        logger.info(f"Successfully saved normalized SQLMap data for scan {scan_id}")
                except Exception as parse_error:
                    logger.error(f"Error saving normalized data for scan {scan_id}: {parse_error}")
                    # Don't fail the scan if normalization fails - we still have JSON backup
                
                return {
                    "scan_id": scan_id,
                    "status": "completed",
                    "results": scan_results
                }
                
            except Exception as e:
                logger.error(f"Error reading results file for scan {scan_id}: {e}")
                scan.status = ScanStatus.FAILED
                scan.completed_at = datetime.utcnow()
                db.commit()
                
                return {
                    "scan_id": scan_id,
                    "status": "failed",
                    "error": str(e)
                }
        else:
            # Results file not found - timeout
            logger.error(f"Scan {scan_id} timed out - no results file")
            scan.status = ScanStatus.FAILED
            scan.completed_at = datetime.utcnow()
            db.commit()
            
            return {
                "scan_id": scan_id,
                "status": "failed",
                "error": "Timeout waiting for results"
            }
            
    except Exception as e:
        logger.error(f"Unexpected error in scan task {scan_id}: {e}", exc_info=True)
        
        # Update scan status to failed
        try:
            scan = db.query(Scan).filter(Scan.id == scan_id).first()
            if scan:
                scan.status = ScanStatus.FAILED
                scan.completed_at = datetime.utcnow()
                db.commit()
        except Exception as db_error:
            logger.error(f"Error updating scan status: {db_error}")
        
        return {
            "scan_id": scan_id,
            "status": "failed",
            "error": str(e)
        }
