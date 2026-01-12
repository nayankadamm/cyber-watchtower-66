"""
Docker Service - Manages Docker containers for security scans
"""
import docker
import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

class DockerScanService:
    """Service for managing Docker-based security scans"""
    
    def __init__(self):
        """Initialize Docker client"""
        try:
            self.client = docker.from_env()
            logger.info("Docker client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Docker client: {e}")
            raise
    
    def get_scanner_image(self, scan_type: str) -> str:
        """Get the Docker image name for a scan type"""
        # Map scan types to Docker images
        image_map = {
            "sqlmap": "localhost/sqlmap-scanner:latest",  # SQLMap SQL injection scanner
            "nmap": "localhost/nmap-scanner:latest",  # Nmap port scanner
            "zap": "localhost/zap:latest",
            "nikto": "localhost/nikto:latest",
            "nessus": "localhost/nessus-scanner:latest",  # Nessus vulnerability scanner
            "full": "localhost/test-scanner:latest",
            "test": "localhost/test-scanner:latest"
        }
        return image_map.get(scan_type, "localhost/test-scanner:latest")
    
    def create_output_directory(self, scan_id: str) -> str:
        """Create output directory for scan results"""
        output_dir = f"/tmp/scan_output/{scan_id}"
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Created output directory: {output_dir}")
        return output_dir
    
    def run_scan(
        self, 
        scan_id: str, 
        target_url: str, 
        scan_type: str = "test"
    ) -> Dict[str, Any]:
        """
        Run a security scan in a Docker container
        
        Args:
            scan_id: Unique identifier for the scan
            target_url: Target URL to scan
            scan_type: Type of scan to perform
            
        Returns:
            Dictionary with container info and status
        """
        try:
            # Get the appropriate scanner image
            image_name = self.get_scanner_image(scan_type)
            
            # Create output directory
            output_dir = self.create_output_directory(scan_id)
            
            # Container configuration
            container_config = {
                "image": image_name,
                "command": [target_url, scan_id],
                "volumes": {
                    output_dir: {"bind": "/output", "mode": "rw"}
                },
                "name": f"scan_{scan_id}",
                "detach": True,  # Run in background
                "remove": True,  # Auto-remove when done
                "environment": {
                    "SCAN_ID": scan_id,
                    "TARGET_URL": target_url,
                    "SCAN_TYPE": scan_type
                }
            }            # Add special capabilities for nmap (needs raw socket access)
            if scan_type == "nmap":
                container_config["cap_add"] = ["NET_ADMIN", "NET_RAW"]
                container_config["privileged"] = True  # Required for rootless Podman
            
            logger.info(f"Starting scan container: {image_name} for {target_url}")
            
            # Run the container
            container = self.client.containers.run(**container_config)
            
            return {
                "success": True,
                "container_id": container.id,
                "scan_id": scan_id,
                "output_dir": output_dir,
                "status": "running",
                "started_at": datetime.utcnow().isoformat()
            }

            # Add special capabilities for nmap (needs raw socket access)
            if scan_type == "nmap":
                container_config["cap_add"] = ["NET_ADMIN", "NET_RAW"]
            
        except docker.errors.ImageNotFound:
            logger.error(f"Docker image not found: {image_name}")
            return {
                "success": False,
                "error": f"Scanner image '{image_name}' not found",
                "scan_id": scan_id
            }

            # Add special capabilities for nmap (needs raw socket access)
            if scan_type == "nmap":
                container_config["cap_add"] = ["NET_ADMIN", "NET_RAW"]
        except docker.errors.APIError as e:
            logger.error(f"Docker API error: {e}")
            return {
                "success": False,
                "error": f"Docker API error: {str(e)}",
                "scan_id": scan_id
            }

            # Add special capabilities for nmap (needs raw socket access)
            if scan_type == "nmap":
                container_config["cap_add"] = ["NET_ADMIN", "NET_RAW"]
        except Exception as e:
            logger.error(f"Unexpected error running scan: {e}")
            return {
                "success": False,
                "error": str(e),
                "scan_id": scan_id
            }

            # Add special capabilities for nmap (needs raw socket access)
            if scan_type == "nmap":
                container_config["cap_add"] = ["NET_ADMIN", "NET_RAW"]
    
    def get_container_status(self, container_id: str) -> Optional[str]:
        """Get the status of a container"""
        try:
            container = self.client.containers.get(container_id)
            return container.status
        except docker.errors.NotFound:
            return "completed"  # Container removed (auto-remove=True)
        except Exception as e:
            logger.error(f"Error getting container status: {e}")
            return None
    
    def stop_scan(self, container_id: str) -> bool:
        """Stop a running scan container"""
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=10)
            logger.info(f"Stopped container: {container_id}")
            return True
        except docker.errors.NotFound:
            logger.warning(f"Container not found: {container_id}")
            return False
        except Exception as e:
            logger.error(f"Error stopping container: {e}")
            return False
    
    def get_scan_logs(self, container_id: str) -> Optional[str]:
        """Get logs from a scan container"""
        try:
            container = self.client.containers.get(container_id)
            logs = container.logs().decode('utf-8')
            return logs
        except docker.errors.NotFound:
            logger.warning(f"Container not found: {container_id}")
            return None
        except Exception as e:
            logger.error(f"Error getting container logs: {e}")
            return None
    
    def cleanup_old_containers(self, max_age_hours: int = 24) -> int:
        """Remove old scan containers"""
        try:
            filters = {"name": "scan_"}
            containers = self.client.containers.list(all=True, filters=filters)
            removed = 0
            
            for container in containers:
                # Check container age and remove if too old
                created_at = datetime.fromisoformat(
                    container.attrs['Created'].replace('Z', '+00:00')
                )
                age_hours = (datetime.now() - created_at).total_seconds() / 3600
                
                if age_hours > max_age_hours:
                    container.remove(force=True)
                    removed += 1
                    logger.info(f"Removed old container: {container.id}")
            
            return removed
        except Exception as e:
            logger.error(f"Error cleaning up containers: {e}")
            return 0

# Singleton instance
docker_service = DockerScanService()
