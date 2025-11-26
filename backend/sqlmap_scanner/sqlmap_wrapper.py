#!/usr/bin/env python3
"""
SQLMap Scanner Wrapper
Executes SQLMap for SQL injection testing and outputs structured JSON results

Usage:
    python sqlmap_wrapper.py <target_url> <scan_id>

Example:
    python sqlmap_wrapper.py "http://example.com/page?id=1" "123"

Output:
    - /output/123_results.json (scan results)
    - /output/123_progress.json (progress updates)
"""

import sys
import json
import subprocess
import re
import os
from datetime import datetime

OUTPUT_DIR = "/output"


def write_progress(scan_id, progress, status, message):
    """Write progress update to JSON file"""
    progress_file = f"{OUTPUT_DIR}/{scan_id}_progress.json"
    progress_data = {
        "scan_id": scan_id,
        "progress": progress,
        "status": status,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    }
    with open(progress_file, 'w') as f:
        json.dump(progress_data, f, indent=2)
    print(f"Progress: {progress}% - {message}")


def parse_sqlmap_output(output_text):
    """
    Parse SQLMap text output and extract key information
    
    SQLMap output patterns to look for:
    - "Parameter: <name> (GET)"
    - "Type: <injection_type>"
    - "Title: <description>"
    - "Payload: <payload>"
    - "back-end DBMS: <database>"
    """
    results = {
        "vulnerable": False,
        "injection_points": [],
        "database_type": None,
        "database_version": None,
        "vulnerabilities": [],
        "raw_output": output_text
    }
    
    lines = output_text.split('\n')
    current_injection = None
    
    for line in lines:
        line = line.strip()
        
        # Check if vulnerable
        if "is vulnerable" in line.lower() or "sqlmap identified" in line.lower():
            results["vulnerable"] = True
        
        # Extract parameter info
        if line.startswith("Parameter:"):
            # Example: "Parameter: id (GET)"
            match = re.search(r"Parameter:\s+(\S+)\s+\((\w+)\)", line)
            if match:
                param_name = match.group(1)
                param_type = match.group(2)
                current_injection = {
                    "parameter": param_name,
                    "place": param_type,
                    "type": None,
                    "title": None,
                    "payload": None
                }
        
        # Extract injection type
        if line.startswith("Type:") and current_injection:
            injection_type = line.replace("Type:", "").strip()
            current_injection["type"] = injection_type
        
        # Extract title
        if line.startswith("Title:") and current_injection:
            title = line.replace("Title:", "").strip()
            current_injection["title"] = title
        
        # Extract payload
        if line.startswith("Payload:") and current_injection:
            payload = line.replace("Payload:", "").strip()
            current_injection["payload"] = payload
            
            # When we have all info, save the injection point
            if current_injection["parameter"]:
                results["injection_points"].append(current_injection.copy())
                
                # Also create a vulnerability entry
                severity = "high"  # SQL injection is always high/critical
                if "time-based blind" in (current_injection["type"] or "").lower():
                    severity = "medium"
                
                results["vulnerabilities"].append({
                    "title": f"SQL Injection - {current_injection['parameter']}",
                    "severity": severity,
                    "description": current_injection.get("title", "SQL injection vulnerability detected"),
                    "parameter": current_injection["parameter"],
                    "place": current_injection["place"],
                    "injection_type": current_injection["type"],
                    "payload": current_injection["payload"],
                    "cwe_id": "CWE-89",
                    "cvss_score": 9.0 if severity == "high" else 7.0,
                    "remediation": "Use parameterized queries or prepared statements. Never concatenate user input into SQL queries."
                })
                
                current_injection = None
        
        # Extract database type
        if "back-end DBMS:" in line:
            # Example: "back-end DBMS: MySQL >= 5.0"
            dbms_match = re.search(r"back-end DBMS:\s+(.+?)(?:\s+\(|$)", line)
            if dbms_match:
                results["database_type"] = dbms_match.group(1).strip()
        
        # Extract database version
        if "web server operating system:" in line.lower():
            # Sometimes version info is here
            pass
    
    return results


def run_sqlmap_scan(target_url: str, scan_id: str):
    """
    Run SQLMap scan and return results
    
    SQLMap tests for various SQL injection types:
    - Boolean-based blind
    - Error-based
    - Union query-based
    - Stacked queries
    - Time-based blind
    """
    print(f"Starting SQLMap scan for: {target_url}")
    print(f"Scan ID: {scan_id}")
    
    start_time = datetime.utcnow()
    
    try:
        # Phase 1: Initial setup
        write_progress(scan_id, 5, "running", "Initializing SQLMap scanner...")
        
        # Phase 2: Target analysis
        write_progress(scan_id, 15, "running", f"Analyzing target: {target_url}...")
        
        # Phase 3: SQL injection testing
        write_progress(scan_id, 30, "running", "Testing for SQL injection vulnerabilities...")
        
        # Build SQLMap command - AGGRESSIVE MODE for comprehensive testing
        sqlmap_cmd = [
            "python3", "/opt/sqlmap/sqlmap.py",
            "-u", target_url,
            "--batch",  # Never ask for user input
            "--level=5",  # Level of tests to perform (1-5) - MAXIMUM
            "--risk=3",  # Risk of tests to perform (1-3) - MAXIMUM
            "--random-agent",  # Use random HTTP User-Agent header
            "--technique=BEUSTQ",  # SQL injection techniques to use (all)
            "--threads=4",  # Max number of concurrent HTTP(s) requests
            "--timeout=30",  # Seconds to wait before timeout connection
            "--retries=3",  # Retries when the connection timeouts
            "--tamper=space2comment",  # Basic tamper script for bypassing filters
            "-v", "2"  # Verbosity level: 0-6 (increased for more details)
        ]
        
        print(f"Executing: {' '.join(sqlmap_cmd)}")
        
        # Phase 4: Running scan
        write_progress(scan_id, 50, "running", "SQLMap scan in progress...")
        
        # Execute SQLMap
        process = subprocess.run(
            sqlmap_cmd,
            capture_output=True,
            text=True,
            timeout=600  # 10 minutes max for aggressive scanning
        )
        
        output = process.stdout
        errors = process.stderr
        
        if errors:
            print(f"SQLMap stderr: {errors}")
        
        # Phase 5: Parsing results
        write_progress(scan_id, 80, "running", "Parsing SQL injection test results...")
        
        # Parse the output
        scan_results = parse_sqlmap_output(output)
        
        # Phase 6: Generating report
        write_progress(scan_id, 90, "running", "Generating security report...")
        
        # Calculate end time
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        # Build final results
        final_results = {
            "scan_id": scan_id,
            "target_url": target_url,
            "scan_type": "sqlmap",
            "status": "completed",
            "vulnerable": scan_results["vulnerable"],
            "database_type": scan_results["database_type"],
            "injection_points": scan_results["injection_points"],
            "vulnerabilities": scan_results["vulnerabilities"],
            "summary": {
                "total_injection_points": len(scan_results["injection_points"]),
                "total_vulnerabilities": len(scan_results["vulnerabilities"]),
                "injectable": scan_results["vulnerable"],
                "duration_seconds": duration
            },
            "metadata": {
                "scanner": "SQLMap",
                "scanner_version": "1.8",
                "scan_started": start_time.isoformat(),
                "scan_completed": end_time.isoformat(),
                "duration_seconds": duration
            },
            "raw_output": scan_results["raw_output"][:5000]  # Truncate to 5000 chars
        }
        
        # Write results to file
        results_file = f"{OUTPUT_DIR}/{scan_id}_results.json"
        with open(results_file, 'w') as f:
            json.dump(final_results, f, indent=2)
        
        # Final progress update
        write_progress(scan_id, 100, "completed", 
                      f"Scan completed! Found {len(scan_results['injection_points'])} injection point(s)")
        
        print(f"\n{'='*60}")
        print(f"SQLMap Scan Completed!")
        print(f"{'='*60}")
        print(f"Target: {target_url}")
        print(f"Vulnerable: {scan_results['vulnerable']}")
        print(f"Injection Points: {len(scan_results['injection_points'])}")
        print(f"Vulnerabilities: {len(scan_results['vulnerabilities'])}")
        if scan_results['database_type']:
            print(f"Database: {scan_results['database_type']}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Results saved to: {results_file}")
        print(f"{'='*60}\n")
        
        return final_results
        
    except subprocess.TimeoutExpired:
        error_msg = "SQLMap scan timed out after 5 minutes"
        print(f"ERROR: {error_msg}")
        write_progress(scan_id, 100, "failed", error_msg)
        
        # Write error results
        error_results = {
            "scan_id": scan_id,
            "target_url": target_url,
            "status": "failed",
            "error": error_msg
        }
        results_file = f"{OUTPUT_DIR}/{scan_id}_results.json"
        with open(results_file, 'w') as f:
            json.dump(error_results, f, indent=2)
        
        return error_results
        
    except Exception as e:
        error_msg = f"SQLMap scan failed: {str(e)}"
        print(f"ERROR: {error_msg}")
        write_progress(scan_id, 100, "failed", error_msg)
        
        # Write error results
        error_results = {
            "scan_id": scan_id,
            "target_url": target_url,
            "status": "failed",
            "error": str(e)
        }
        results_file = f"{OUTPUT_DIR}/{scan_id}_results.json"
        with open(results_file, 'w') as f:
            json.dump(error_results, f, indent=2)
        
        return error_results


def main():
    """Main entry point"""
    if len(sys.argv) != 3:
        print("Usage: python sqlmap_wrapper.py <target_url> <scan_id>")
        print("Example: python sqlmap_wrapper.py 'http://example.com/page?id=1' '123'")
        sys.exit(1)
    
    target_url = sys.argv[1]
    scan_id = sys.argv[2]
    
    # Create output directory if it doesn't exist
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Run the scan
    results = run_sqlmap_scan(target_url, scan_id)
    
    # Exit with appropriate code
    if results.get("status") == "failed":
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
