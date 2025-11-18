# 🧪 Nmap Scanner Testing Guide

Complete testing guide for the Nmap scanner integration with curl commands and payloads.

---

## 📋 Table of Contents
1. [Prerequisites](#prerequisites)
2. [Authentication Setup](#authentication-setup)
3. [Nmap Scan Test Cases](#nmap-scan-test-cases)
4. [Monitoring & Results](#monitoring--results)
5. [Troubleshooting](#troubleshooting)

---

## 🔐 Prerequisites

### 1. Start Required Services

```bash
# Start PostgreSQL and Redis
docker ps --filter "name=postgres" --filter "name=redis"

# If not running, start PostgreSQL (or use native)
sudo systemctl start postgresql
# OR
docker start cyber-watchtower-postgres

# Start Redis
docker start cyber-watchtower-redis
```

### 2. Start FastAPI Server

```bash
cd /home/nayan/workspace/pentestingautomation/cyber-watchtower-66/backend
source venv/bin/activate
python3 -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Verify Nmap Scanner Image

```bash
# Check if nmap-scanner image exists
docker images | grep nmap-scanner

# If not found, build it
cd backend/nmap_scanner
docker build -t nmap-scanner:latest .
```

---

## 🔑 Authentication Setup

### Option A: Quick Setup (New User)

```bash
# 1. Register a new test user
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "nmaptest@example.com",
    "password": "NmapTest123!",
    "full_name": "Nmap Tester"
  }'

# 2. Login and save token to environment variable
export TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "nmaptest@example.com",
    "password": "NmapTest123!"
  }' | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 3. Verify token is set
echo "Token: ${TOKEN:0:50}..."
```

### Option B: Use Existing User

```bash
# Login with existing credentials
export TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "testuser@example.com",
    "password": "SecurePass123!"
  }' | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# Verify token
echo "Token saved: ${TOKEN:0:50}..."
```

---

## 🎯 Nmap Scan Test Cases

### Test Case 1: Basic Nmap Scan (Official Test Target)

```bash
# Scan the official Nmap test server
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://scanme.nmap.org",
    "scan_type": "nmap"
  }' | python3 -m json.tool

# Expected: Returns scan object with ID and container_id
# Duration: ~10-12 seconds
```

**Expected Output:**
```json
{
    "id": 7,
    "target_url": "https://scanme.nmap.org",
    "scan_type": "nmap",
    "status": "running",
    "container_id": "abc123...",
    "user_id": 6,
    "created_at": "2025-11-17T..."
}
```

### Test Case 2: Scan Public Website

```bash
# Scan a public website
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://example.com",
    "scan_type": "nmap"
  }' | python3 -m json.tool

# Note: May have fewer open ports than scanme.nmap.org
```

### Test Case 3: Scan with IP Address

```bash
# Scan using direct IP instead of domain
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "45.33.32.156",
    "scan_type": "nmap"
  }' | python3 -m json.tool

# Note: 45.33.32.156 is scanme.nmap.org IP
```

### Test Case 4: Multiple Scans (Batch Testing)

```bash
# Create multiple scans quickly
for target in "scanme.nmap.org" "example.com" "github.com"; do
  echo "Scanning: $target"
  curl -s -X POST "http://localhost:8000/api/v1/scans" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{
      \"target_url\": \"https://$target\",
      \"scan_type\": \"nmap\"
    }" | python3 -c "import sys, json; d=json.load(sys.stdin); print(f'Scan ID: {d[\"id\"]}, Target: {d[\"target_url\"]}')"
  sleep 2
done
```

### Test Case 5: Invalid Target (Error Handling)

```bash
# Test with invalid URL
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "not-a-valid-url",
    "scan_type": "nmap"
  }' | python3 -m json.tool

# Expected: Should still create scan, but may fail during execution
```

### Test Case 6: Localhost Scan (Network Testing)

```bash
# Scan localhost (useful for testing network isolation)
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "127.0.0.1",
    "scan_type": "nmap"
  }' | python3 -m json.tool

# Note: Will scan your own machine's ports
```

---

## 📊 Monitoring & Results

### 1. Get Scan Status

```bash
# Replace <SCAN_ID> with actual scan ID
SCAN_ID=7

curl -X GET "http://localhost:8000/api/v1/scans/$SCAN_ID" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
```

### 2. List All Scans

```bash
# Get all scans (public dashboard)
curl -X GET "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

# Get only my scans
curl -X GET "http://localhost:8000/api/v1/scans?my_scans=true" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

# Filter by status
curl -X GET "http://localhost:8000/api/v1/scans?status=completed" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
```

### 3. Check Container Status

```bash
# Check if container is running
CONTAINER_ID="abc123..."  # Get from scan response
docker ps --filter "id=$CONTAINER_ID"

# View live container logs
docker logs -f $CONTAINER_ID

# Check all scan containers
docker ps --filter "name=scan_"
```

### 4. View Output Files Directly

```bash
# Check scan output directory
SCAN_ID=7
ls -lh /tmp/scan_output/$SCAN_ID/

# View progress file
cat /tmp/scan_output/$SCAN_ID/${SCAN_ID}_progress.json | python3 -m json.tool

# View results file
cat /tmp/scan_output/$SCAN_ID/${SCAN_ID}_results.json | python3 -m json.tool
```

### 5. Monitor Progress in Real-Time

```bash
# Watch progress file update (Ctrl+C to stop)
SCAN_ID=7
watch -n 1 "cat /tmp/scan_output/$SCAN_ID/${SCAN_ID}_progress.json 2>/dev/null | python3 -m json.tool"
```

---

## 🔬 Advanced Testing Scripts

### Automated Test Suite

```bash
#!/bin/bash
# Save as: test_nmap_scanner.sh

echo "🧪 Nmap Scanner Test Suite"
echo "=========================="

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Test targets
TARGETS=(
  "scanme.nmap.org"
  "example.com"
)

# Login and get token
echo "🔑 Logging in..."
export TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "nmaptest@example.com",
    "password": "NmapTest123!"
  }' | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

if [ -z "$TOKEN" ]; then
  echo -e "${RED}❌ Login failed${NC}"
  exit 1
fi

echo -e "${GREEN}✅ Login successful${NC}"

# Run tests
for target in "${TARGETS[@]}"; do
  echo ""
  echo "🎯 Testing: $target"
  
  # Create scan
  RESPONSE=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{
      \"target_url\": \"https://$target\",
      \"scan_type\": \"nmap\"
    }")
  
  SCAN_ID=$(echo $RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")
  
  echo "📋 Scan ID: $SCAN_ID"
  echo "⏳ Waiting for scan to complete..."
  
  # Wait for completion (max 30 seconds)
  for i in {1..30}; do
    sleep 1
    if [ -f "/tmp/scan_output/$SCAN_ID/${SCAN_ID}_results.json" ]; then
      VULNS=$(cat "/tmp/scan_output/$SCAN_ID/${SCAN_ID}_results.json" | \
        python3 -c "import sys, json; print(json.load(sys.stdin)['summary']['vulnerabilities_found'])")
      DURATION=$(cat "/tmp/scan_output/$SCAN_ID/${SCAN_ID}_results.json" | \
        python3 -c "import sys, json; print(json.load(sys.stdin)['duration_seconds'])")
      
      echo -e "${GREEN}✅ Completed in ${DURATION}s - Found $VULNS vulnerabilities${NC}"
      break
    fi
  done
done

echo ""
echo "🎉 Test suite completed!"
```

### Performance Testing

```bash
#!/bin/bash
# Test scan performance

echo "⚡ Nmap Scanner Performance Test"

# Run 5 scans and measure timing
for i in {1..5}; do
  START=$(date +%s)
  
  SCAN_ID=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "target_url": "https://scanme.nmap.org",
      "scan_type": "nmap"
    }' | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")
  
  # Wait for completion
  while [ ! -f "/tmp/scan_output/$SCAN_ID/${SCAN_ID}_results.json" ]; do
    sleep 0.5
  done
  
  END=$(date +%s)
  DURATION=$((END - START))
  
  echo "Test $i: Scan ID $SCAN_ID completed in ${DURATION}s"
done
```

---

## 🐛 Troubleshooting

### Check Docker Image

```bash
# Verify nmap-scanner image exists
docker images nmap-scanner

# Rebuild if needed
cd backend/nmap_scanner
docker build -t nmap-scanner:latest .
```

### Check Container Logs

```bash
# Find scan containers
docker ps -a --filter "name=scan_"

# View logs of specific container
docker logs <container_id>

# View logs of failed containers
docker ps -a --filter "status=exited" --filter "name=scan_"
```

### Verify Output Directory

```bash
# Check if output directory exists
ls -la /tmp/scan_output/

# Check permissions
stat /tmp/scan_output/

# Create if missing
mkdir -p /tmp/scan_output
chmod 777 /tmp/scan_output
```

### Test Nmap Container Manually

```bash
# Run nmap-scanner container manually
docker run --rm -v /tmp/nmap_test:/output nmap-scanner:latest https://scanme.nmap.org test-manual

# Check results
cat /tmp/nmap_test/test-manual_results.json | python3 -m json.tool
```

### API Server Issues

```bash
# Check if server is running
curl http://localhost:8000/docs

# Check database connection
docker ps --filter "name=postgres"

# Check Redis
docker ps --filter "name=redis"

# View server logs
tail -f backend/server.log
```

---

## 📈 Expected Results

### Typical Scan Results for scanme.nmap.org:

```json
{
    "scan_id": "7",
    "target": "scanme.nmap.org",
    "scan_type": "nmap",
    "status": "completed",
    "duration_seconds": 10.22,
    "vulnerabilities": [
        {
            "severity": "info",
            "title": "Open Port: 22/tcp (ssh)",
            "description": "Port 22 is open and running ssh (OpenSSH)",
            "port": 22,
            "service": "ssh",
            "product": "OpenSSH"
        },
        {
            "severity": "info",
            "title": "Open Port: 80/tcp (http)",
            "description": "Port 80 is open and running http (Apache httpd)",
            "port": 80,
            "service": "http",
            "product": "Apache httpd"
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

---

## 🎯 Quick Reference Commands

```bash
# Complete test flow (copy-paste ready)

# 1. Login
export TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "nmaptest@example.com", "password": "NmapTest123!"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Create scan
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://scanme.nmap.org", "scan_type": "nmap"}' \
  | python3 -m json.tool

# 3. Check results (replace SCAN_ID)
cat /tmp/scan_output/SCAN_ID/SCAN_ID_results.json | python3 -m json.tool
```

---

## 📝 Notes

- **Scan Duration**: Typically 10-15 seconds for 100 ports
- **Timeout**: 3 minutes (180 seconds)
- **Ports Scanned**: Top 100 most common ports
- **Output Location**: `/tmp/scan_output/{scan_id}/`
- **Container Auto-Removal**: Containers are removed after completion (`--rm` flag)
- **Legal Notice**: Only scan targets you have permission to test

---

**Last Updated**: November 17, 2025  
**Phase**: Phase 8 - Nmap Scanner Integration  
**Status**: ✅ Fully Functional
