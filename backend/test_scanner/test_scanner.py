#!/usr/bin/env python3
"""
Test Scanner - Simulates a security scan with progress tracking
This is a placeholder scanner for testing Docker integration
"""
import sys
import time
import json
from datetime import datetime

def write_progress(scan_id: str, progress: int, status: str, message: str):
    """Write progress information to output file"""
    output_file = f"/output/{scan_id}_progress.json"
    data = {
        "scan_id": scan_id,
        "progress": progress,
        "status": status,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    try:
        with open(output_file, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"Progress: {progress}% - {message}")
    except Exception as e:
        print(f"Error writing progress: {e}")

def simulate_scan(target_url: str, scan_id: str):
    """Simulate a security scan with progress updates"""
    print(f"Starting test scan for: {target_url}")
    print(f"Scan ID: {scan_id}")
    
    # Scan phases
    phases = [
        (0, "Initializing scan..."),
        (10, "Resolving target hostname..."),
        (25, "Establishing connection..."),
        (40, "Running port scan..."),
        (55, "Checking for vulnerabilities..."),
        (70, "Analyzing SSL/TLS configuration..."),
        (85, "Testing common exploits..."),
        (95, "Generating report..."),
        (100, "Scan completed successfully")
    ]
    
    try:
        for progress, message in phases:
            write_progress(scan_id, progress, "running", message)
            time.sleep(1)  # Simulate work (total ~9 seconds)
        
        # Write final results
        results_file = f"/output/{scan_id}_results.json"
        results = {
            "scan_id": scan_id,
            "target": target_url,
            "scan_type": "test_scan",
            "status": "completed",
            "started_at": datetime.utcnow().isoformat(),
            "completed_at": datetime.utcnow().isoformat(),
            "vulnerabilities": [
                {
                    "severity": "low",
                    "title": "Test Vulnerability 1",
                    "description": "This is a simulated finding for testing purposes"
                },
                {
                    "severity": "medium",
                    "title": "Test Vulnerability 2",
                    "description": "Another simulated finding"
                }
            ],
            "summary": {
                "total_checks": 10,
                "vulnerabilities_found": 2,
                "high": 0,
                "medium": 1,
                "low": 1,
                "info": 0
            }
        }
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        print(f"Results written to: {results_file}")
        print("Scan completed successfully!")
        
    except Exception as e:
        print(f"Error during scan: {e}")
        write_progress(scan_id, 0, "failed", f"Scan failed: {str(e)}")
        sys.exit(1)

def main():
    if len(sys.argv) < 3:
        print("Usage: python test_scanner.py <target_url> <scan_id>")
        sys.exit(1)
    
    target_url = sys.argv[1]
    scan_id = sys.argv[2]
    
    simulate_scan(target_url, scan_id)

if __name__ == "__main__":
    main()
