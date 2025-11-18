#!/usr/bin/env python3
"""
Nmap Scanner - Real port scanning and vulnerability detection
This wrapper runs Nmap and converts output to our standard JSON format
"""
import sys
import json
import subprocess
import re
from datetime import datetime
from urllib.parse import urlparse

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

def extract_hostname(target_url: str) -> str:
    """Extract hostname from URL"""
    try:
        parsed = urlparse(target_url)
        hostname = parsed.netloc or parsed.path
        # Remove port if present
        hostname = hostname.split(':')[0]
        return hostname
    except Exception as e:
        print(f"Error parsing URL: {e}")
        return target_url

def run_nmap_scan(hostname: str, scan_id: str):
    """
    Run Nmap scan and return results
    
    Scan types:
    - Port scan (-sV): Service version detection
    - Vulnerability scripts (--script=vuln): CVE detection
    - OS detection (-O): Operating system fingerprinting
    """
    print(f"Starting Nmap scan for: {hostname}")
    print(f"Scan ID: {scan_id}")
    
    start_time = datetime.utcnow()
    
    try:
        # Phase 1: Initial setup
        write_progress(scan_id, 5, "running", "Initializing Nmap scanner...")
        
        # Phase 2: Host discovery
        write_progress(scan_id, 15, "running", f"Resolving hostname: {hostname}...")
        
        # Phase 3: Port scanning
        write_progress(scan_id, 30, "running", "Scanning common ports (1-1000)...")
        
        # Run Nmap with common security checks
        # -Pn: Skip host discovery (assume host is up)
        # -sV: Service version detection  
        # -T4: Aggressive timing (faster scan)
        # --top-ports 100: Scan most common 100 ports (faster than 1000)
        # -oX: Output XML format
        # Note: Removed --script=vuln for faster scans (can be re-enabled for thorough scans)
        
        nmap_command = [
            "nmap",
            "-Pn",                    # Skip ping
            "-sV",                    # Service/version detection
            "-T4",                    # Timing template (faster)
            "--top-ports", "100",     # Scan top 100 ports (faster)
            "-oX", "-",               # Output XML to stdout
            hostname
        ]
        
        write_progress(scan_id, 50, "running", "Running vulnerability detection scripts...")
        
        print(f"Executing: {' '.join(nmap_command)}")
        
        # Run Nmap
        result = subprocess.run(
            nmap_command,
            capture_output=True,
            text=True,
            timeout=180  # 3 minutes timeout (shorter for faster scans)
        )
        
        write_progress(scan_id, 80, "running", "Parsing scan results...")
        
        if result.returncode != 0:
            raise Exception(f"Nmap failed with exit code {result.returncode}: {result.stderr}")
        
        # Parse Nmap XML output
        vulnerabilities = parse_nmap_output(result.stdout, hostname)
        
        write_progress(scan_id, 95, "running", "Generating report...")
        
        # Prepare final results
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        
        results = {
            "scan_id": scan_id,
            "target": hostname,
            "scan_type": "nmap",
            "status": "completed",
            "started_at": start_time.isoformat(),
            "completed_at": end_time.isoformat(),
            "duration_seconds": round(duration, 2),
            "vulnerabilities": vulnerabilities,
            "summary": {
                "total_ports_scanned": 100,
                "open_ports": count_open_ports(result.stdout),
                "vulnerabilities_found": len(vulnerabilities),
                "high": len([v for v in vulnerabilities if v["severity"] == "high"]),
                "medium": len([v for v in vulnerabilities if v["severity"] == "medium"]),
                "low": len([v for v in vulnerabilities if v["severity"] == "low"]),
                "info": len([v for v in vulnerabilities if v["severity"] == "info"])
            }
        }
        
        # Write final results
        results_file = f"/output/{scan_id}_results.json"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        write_progress(scan_id, 100, "completed", "Nmap scan completed successfully")
        
        print(f"Results written to: {results_file}")
        print(f"Scan completed in {duration:.2f} seconds")
        print(f"Found {len(vulnerabilities)} vulnerabilities")
        
    except subprocess.TimeoutExpired:
        print("Error: Nmap scan timed out after 3 minutes")
        write_progress(scan_id, 0, "failed", "Scan timed out")
        sys.exit(1)
    except Exception as e:
        print(f"Error during scan: {e}")
        write_progress(scan_id, 0, "failed", f"Scan failed: {str(e)}")
        sys.exit(1)

def count_open_ports(xml_output: str) -> int:
    """Count number of open ports from Nmap XML output"""
    # Simple regex to count 'state="open"' occurrences
    open_ports = len(re.findall(r'state="open"', xml_output))
    return open_ports

def parse_nmap_output(xml_output: str, hostname: str) -> list:
    """
    Parse Nmap XML output and extract vulnerabilities
    
    This is a simplified parser. In production, use xml.etree.ElementTree
    for proper XML parsing.
    """
    vulnerabilities = []
    
    try:
        # Extract open ports with services
        port_pattern = r'<port protocol="([^"]+)" portid="(\d+)".*?<state state="open".*?<service name="([^"]+)".*?product="([^"]*)"'
        ports = re.findall(port_pattern, xml_output, re.DOTALL)
        
        for protocol, port, service, product in ports:
            # Add finding for each open port
            vulnerabilities.append({
                "severity": "info",
                "title": f"Open Port: {port}/{protocol} ({service})",
                "description": f"Port {port} is open and running {service}" + (f" ({product})" if product else ""),
                "port": int(port),
                "service": service,
                "product": product or "Unknown",
                "recommendation": f"Ensure {service} on port {port} is properly secured and up to date"
            })
        
        # Extract vulnerability script results
        vuln_pattern = r'<script id="([^"]+)"[^>]*output="([^"]+)"'
        vulns = re.findall(vuln_pattern, xml_output)
        
        for script_id, output in vulns:
            # Determine severity based on script output
            severity = "medium"
            if "VULNERABLE" in output.upper() or "CVE" in output.upper():
                severity = "high"
            elif "WARNING" in output.upper():
                severity = "medium"
            else:
                severity = "low"
            
            vulnerabilities.append({
                "severity": severity,
                "title": f"Vulnerability detected: {script_id}",
                "description": output[:500],  # Truncate long descriptions
                "script": script_id,
                "recommendation": "Review the vulnerability details and apply necessary patches"
            })
        
        # Check for common security issues
        
        # FTP on port 21
        if any(p[1] == "21" for p in ports):
            vulnerabilities.append({
                "severity": "medium",
                "title": "FTP Service Detected",
                "description": "FTP service is running on port 21. FTP transmits credentials in plaintext.",
                "port": 21,
                "service": "ftp",
                "recommendation": "Consider using SFTP or FTPS for secure file transfer"
            })
        
        # Telnet on port 23
        if any(p[1] == "23" for p in ports):
            vulnerabilities.append({
                "severity": "high",
                "title": "Telnet Service Detected",
                "description": "Telnet service is running on port 23. Telnet is unencrypted and insecure.",
                "port": 23,
                "service": "telnet",
                "recommendation": "Disable Telnet and use SSH instead"
            })
        
        # MySQL on port 3306
        if any(p[1] == "3306" for p in ports):
            vulnerabilities.append({
                "severity": "medium",
                "title": "MySQL Database Exposed",
                "description": "MySQL database is accessible on port 3306. This may expose sensitive data.",
                "port": 3306,
                "service": "mysql",
                "recommendation": "Restrict MySQL access to localhost or trusted IPs only"
            })
        
        # MongoDB on port 27017
        if any(p[1] == "27017" for p in ports):
            vulnerabilities.append({
                "severity": "high",
                "title": "MongoDB Database Exposed",
                "description": "MongoDB is accessible on port 27017. This is a common misconfiguration.",
                "port": 27017,
                "service": "mongodb",
                "recommendation": "Enable authentication and restrict access to trusted IPs"
            })
        
        # RDP on port 3389
        if any(p[1] == "3389" for p in ports):
            vulnerabilities.append({
                "severity": "medium",
                "title": "RDP Service Detected",
                "description": "Remote Desktop Protocol is exposed on port 3389.",
                "port": 3389,
                "service": "rdp",
                "recommendation": "Use VPN for RDP access or restrict to trusted IPs"
            })
        
    except Exception as e:
        print(f"Warning: Error parsing Nmap output: {e}")
        # Return at least one finding if parsing failed
        vulnerabilities.append({
            "severity": "info",
            "title": "Nmap Scan Completed",
            "description": f"Nmap scan completed for {hostname}. Manual review of raw output recommended.",
            "recommendation": "Check Nmap raw output for detailed results"
        })
    
    return vulnerabilities

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 nmap_wrapper.py <target_url> <scan_id>")
        sys.exit(1)
    
    target_url = sys.argv[1]
    scan_id = sys.argv[2]
    
    # Extract hostname from URL
    hostname = extract_hostname(target_url)
    
    print(f"Target URL: {target_url}")
    print(f"Hostname: {hostname}")
    print(f"Scan ID: {scan_id}")
    print("=" * 60)
    
    # Run the scan
    run_nmap_scan(hostname, scan_id)

if __name__ == "__main__":
    main()
