# Docker Nmap Scanner - Ready for Use! ✅

## Built Images

```bash
$ docker images | grep scanner
test-scanner    latest    88215ccdaf26    6 days ago    124MB
nmap-scanner    latest    6ac38f446578    6 days ago    99.2MB
```

## Nmap Scanner Test Results

Successfully tested on `scanme.nmap.org`:
- ✅ Scan completed in 15.43 seconds
- ✅ Found 2 open ports (SSH on 22, HTTP on 25)
- ✅ Generated JSON results with vulnerability data
- ✅ Progress tracking working (0% → 100%)

## How to Use with Your Backend API

### 1. Start a Scan via API

```bash
# First, get your JWT token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "your@email.com", "password": "yourpassword"}'

# Then create a scan (replace YOUR_TOKEN with actual token)
curl -X POST http://localhost:8000/api/v1/scans/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "scanme.nmap.org",
    "scan_type": "nmap",
    "parameters": {}
  }'
```

### 2. Check Scan Status

```bash
curl http://localhost:8000/api/v1/scans/{scan_id} \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 3. Manual Docker Test (Direct)

```bash
# Create output directory
mkdir -p /tmp/scan_test

# Run scan
docker run --rm -v /tmp/scan_test:/output \
  nmap-scanner:latest scanme.nmap.org test_001

# Check results
cat /tmp/scan_test/test_001_results.json | jq .
```

## Safe Targets for Testing

These sites allow security scanning for testing:
- `scanme.nmap.org` - Official Nmap test server
- `testphp.vulnweb.com` - Acunetix vulnerable web app
- `testhtml5.vulnweb.com` - HTML5 test site
- `testasp.vulnweb.com` - ASP.NET test site

⚠️ **Important**: Only scan sites you own or have explicit permission to test!

## Scanner Features

### Nmap Scanner (`nmap-scanner:latest`)
- **Port Scanning**: Top 100 most common ports
- **Service Detection**: Identifies services and versions
- **Fast Mode**: 15-30 second scan time
- **Vulnerability Detection**:
  - Open ports identification
  - Insecure services (FTP, Telnet)
  - Database exposure (MySQL, MongoDB)
  - RDP exposure
- **Output**: JSON format with severity levels (high/medium/low/info)

### Test Scanner (`test-scanner:latest`)
- Simulated scan for development/testing
- Fast execution (2-3 seconds)
- Generates sample vulnerability data

## Output Format

```json
{
  "scan_id": "test_scan_001",
  "target": "scanme.nmap.org",
  "scan_type": "nmap",
  "status": "completed",
  "started_at": "2025-11-27T09:37:16.995150",
  "completed_at": "2025-11-27T09:37:32.429641",
  "duration_seconds": 15.43,
  "vulnerabilities": [
    {
      "severity": "info",
      "title": "Open Port: 22/tcp (ssh)",
      "description": "Port 22 is open and running ssh (OpenSSH)",
      "port": 22,
      "service": "ssh",
      "product": "OpenSSH",
      "recommendation": "Ensure ssh on port 22 is properly secured and up to date"
    }
  ],
  "summary": {
    "total_ports_scanned": 100,
    "open_ports": 2,
    "vulnerabilities_found": 2,
    "high": 0,
    "medium": 0,
    "low": 0,
    "info": 2
  }
}
```

## Next Steps

1. **Register a user** (if not done):
   ```bash
   curl -X POST http://localhost:8000/api/v1/auth/register \
     -H "Content-Type: application/json" \
     -d '{
       "email": "admin@cyberwatchtower.local",
       "password": "SecurePassword123!",
       "full_name": "Admin User"
     }'
   ```

2. **Login and get token**:
   ```bash
   curl -X POST http://localhost:8000/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -d '{
       "email": "admin@cyberwatchtower.local",
       "password": "SecurePassword123!"
     }'
   ```

3. **Start your first penetration test**:
   ```bash
   curl -X POST http://localhost:8000/api/v1/scans/ \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "target_url": "scanme.nmap.org",
       "scan_type": "nmap"
     }'
   ```

## Troubleshooting

### Image not found error
```bash
# Rebuild the image
cd ~/pentestingtool/cyber-watchtower-66/backend/nmap_scanner
docker build -t nmap-scanner:latest .
```

### Permission denied on /tmp/scan_output
```bash
# Ensure directory exists and is writable
sudo mkdir -p /tmp/scan_output
sudo chmod 777 /tmp/scan_output
```

### Container not starting
```bash
# Check Docker daemon is running
docker ps

# Check Docker logs
docker logs scan_{scan_id}
```

---

**Your penetration testing platform is now ready! 🚀**
