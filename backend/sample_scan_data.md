# 📋 Sample Scan Inputs for Testing

This document contains realistic sample scan requests for testing the Cyber Watchtower API with authenticated users.

---

## 🔐 Prerequisites

Before using these samples, you need:
1. **JWT Token** - Login to get your token
2. **User Account** - Register an account first

### Quick Login to Get Token:
```bash
# Register a user (first time only)
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "testuser@example.com",
    "password": "SecurePass123!",
    "full_name": "Test User"
  }'

# Login to get token
TOKEN=$(curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "testuser@example.com",
    "password": "SecurePass123!"
  }' | jq -r '.access_token')

# Verify token
echo "Your token: $TOKEN"
```

---

## 📦 Sample Scan Requests

### **1. Basic Full Scan (Test Scanner)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://example.com",
    "scan_type": "full"
  }'
```

**Expected Response:**
```json
{
  "id": 1,
  "user_id": 1,
  "target_url": "https://example.com",
  "scan_type": "full",
  "status": "running",
  "progress": 0,
  "container_id": "9ab247366d43fc...",
  "result": null,
  "created_at": "2025-11-15T10:00:00Z",
  "started_at": null,
  "completed_at": null
}
```

---

### **2. E-commerce Website Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://shop.example.com",
    "scan_type": "full"
  }'
```

**Use Case:** Scanning an online store for vulnerabilities before launch

---

### **3. Corporate Website Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://www.acmecorp.com",
    "scan_type": "full"
  }'
```

**Use Case:** Regular security audit of company website

---

### **4. API Endpoint Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://api.myservice.com",
    "scan_type": "full"
  }'
```

**Use Case:** Testing REST API security

---

### **5. Blog/CMS Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://blog.techcompany.com",
    "scan_type": "full"
  }'
```

**Use Case:** WordPress/CMS vulnerability assessment

---

### **6. Local Development Server**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "http://localhost:3000",
    "scan_type": "full"
  }'
```

**Use Case:** Testing local app before deployment

---

### **7. Staging Environment Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://staging.myapp.com",
    "scan_type": "full"
  }'
```

**Use Case:** Pre-production security check

---

### **8. Mobile API Backend**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://mobile-api.startup.io",
    "scan_type": "full"
  }'
```

**Use Case:** Mobile app backend security testing

---

### **9. Login Portal Scan**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://login.enterprise.com",
    "scan_type": "full"
  }'
```

**Use Case:** Authentication system vulnerability check

---

### **10. Payment Gateway Integration**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://checkout.payments.com",
    "scan_type": "full"
  }'
```

**Use Case:** PCI compliance security scan

---

## 🎯 Different Scan Types (Future - When Other Scanners Available)

### **SQLMap Scan (SQL Injection Detection)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://webapp.example.com/login",
    "scan_type": "sqlmap"
  }'
```
**Note:** Currently will return error: `Scanner image 'sqlmap:latest' not found`

---

### **Nmap Scan (Port Scanning)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://server.example.com",
    "scan_type": "nmap"
  }'
```
**Note:** Currently will return error: `Scanner image 'nmap:latest' not found`

---

### **ZAP Scan (OWASP Web Application)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://webapp.example.com",
    "scan_type": "zap"
  }'
```
**Note:** Currently will return error: `Scanner image 'zap:latest' not found`

---

### **Nikto Scan (Web Server Vulnerabilities)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://webserver.example.com",
    "scan_type": "nikto"
  }'
```
**Note:** Currently will return error: `Scanner image 'nikto:latest' not found`

---

## 📊 Monitoring Scan Progress

### **Check Scan Status**
```bash
# Get specific scan
curl -X GET "http://localhost:8000/api/v1/scans/1" \
  -H "Authorization: Bearer $TOKEN"

# List all your scans
curl -X GET "http://localhost:8000/api/v1/scans?my_scans=true" \
  -H "Authorization: Bearer $TOKEN"

# Get real-time progress (Phase 7)
curl -X GET "http://localhost:8000/api/v1/scans/1/progress" \
  -H "Authorization: Bearer $TOKEN"
```

---

## 🎬 Complete Demo Workflow

### **Scenario: Security Audit for 3 Websites**

```bash
# 1. Setup: Get authentication token
TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "securityteam@company.com",
    "password": "AuditPass2025!"
  }' | jq -r '.access_token')

# 2. Start scan for production website
echo "🔍 Scanning production website..."
SCAN1=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://www.company.com",
    "scan_type": "full"
  }' | jq -r '.id')
echo "✅ Production scan started: ID=$SCAN1"

# 3. Start scan for API server
echo "🔍 Scanning API server..."
SCAN2=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://api.company.com",
    "scan_type": "full"
  }' | jq -r '.id')
echo "✅ API scan started: ID=$SCAN2"

# 4. Start scan for admin portal
echo "🔍 Scanning admin portal..."
SCAN3=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://admin.company.com",
    "scan_type": "full"
  }' | jq -r '.id')
echo "✅ Admin portal scan started: ID=$SCAN3"

# 5. Wait for scans to complete (10 seconds each)
echo "⏳ Waiting for scans to complete (30 seconds)..."
sleep 30

# 6. Check results
echo "📊 Fetching scan results..."
curl -s -X GET "http://localhost:8000/api/v1/scans/$SCAN1" \
  -H "Authorization: Bearer $TOKEN" | jq '.status, .progress, .result.summary'

curl -s -X GET "http://localhost:8000/api/v1/scans/$SCAN2" \
  -H "Authorization: Bearer $TOKEN" | jq '.status, .progress, .result.summary'

curl -s -X GET "http://localhost:8000/api/v1/scans/$SCAN3" \
  -H "Authorization: Bearer $TOKEN" | jq '.status, .progress, .result.summary'

# 7. List all scans
echo "📋 All completed scans:"
curl -s -X GET "http://localhost:8000/api/v1/scans?my_scans=true" \
  -H "Authorization: Bearer $TOKEN" | jq '.scans[] | {id, target_url, status, progress}'
```

---

## 🔧 Testing Different Scenarios

### **Test 1: Invalid URL Format (Should Fail)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "not-a-valid-url",
    "scan_type": "full"
  }'
```

**Expected Response:**
```json
{
  "detail": [
    {
      "loc": ["body", "target_url"],
      "msg": "URL must start with http:// or https://",
      "type": "value_error"
    }
  ]
}
```

---

### **Test 2: Invalid Scan Type (Should Fail)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://example.com",
    "scan_type": "invalid_type"
  }'
```

**Expected Response:**
```json
{
  "detail": [
    {
      "loc": ["body", "scan_type"],
      "msg": "Input should be 'sqlmap', 'nmap', 'zap', 'nikto' or 'full'",
      "type": "enum"
    }
  ]
}
```

---

### **Test 3: Missing Authentication (Should Fail)**
```bash
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "https://example.com",
    "scan_type": "full"
  }'
```

**Expected Response:**
```json
{
  "detail": "Not authenticated"
}
```

---

### **Test 4: Access Another User's Scan (Should Fail)**
```bash
# Login as user 1
TOKEN1=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "user1@example.com", "password": "pass123"}' \
  | jq -r '.access_token')

# Create scan as user 1
SCAN_ID=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN1" \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com", "scan_type": "full"}' \
  | jq -r '.id')

# Login as user 2
TOKEN2=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "user2@example.com", "password": "pass456"}' \
  | jq -r '.access_token')

# Try to access user 1's scan as user 2 (should fail)
curl -X GET "http://localhost:8000/api/v1/scans/$SCAN_ID" \
  -H "Authorization: Bearer $TOKEN2"
```

**Expected Response:**
```json
{
  "detail": "Not authorized to access this scan"
}
```

---

### **Test 5: Update Scan (Only Owner Can)**
```bash
# Try to update scan status (should work for owner)
curl -X PUT "http://localhost:8000/api/v1/scans/1" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "completed",
    "progress": 100
  }'
```

---

### **Test 6: Delete Scan (Only Owner Can)**
```bash
# Delete your own scan
curl -X DELETE "http://localhost:8000/api/v1/scans/1" \
  -H "Authorization: Bearer $TOKEN"
```

**Expected Response:**
```json
{
  "message": "Scan deleted successfully"
}
```

---

## 📦 Bulk Testing Script

### **Create Multiple Test Scans**

Save this as `create_test_scans.sh`:

```bash
#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Get token (update credentials)
echo -e "${BLUE}🔐 Authenticating...${NC}"
TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "testuser@example.com",
    "password": "SecurePass123!"
  }' | jq -r '.access_token')

if [ "$TOKEN" == "null" ] || [ -z "$TOKEN" ]; then
    echo "❌ Authentication failed!"
    exit 1
fi

echo -e "${GREEN}✅ Authenticated successfully${NC}\n"

# Test URLs
URLS=(
    "https://example.com"
    "https://google.com"
    "https://github.com"
    "https://stackoverflow.com"
    "https://reddit.com"
    "https://medium.com"
    "https://dev.to"
    "https://producthunt.com"
    "https://hackernews.com"
    "https://wikipedia.org"
)

# Create scans
echo -e "${BLUE}🚀 Creating test scans...${NC}\n"

SCAN_IDS=()

for URL in "${URLS[@]}"; do
    echo "📝 Creating scan for: $URL"
    
    RESPONSE=$(curl -s -X POST "http://localhost:8000/api/v1/scans" \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d "{
        \"target_url\": \"$URL\",
        \"scan_type\": \"full\"
      }")
    
    SCAN_ID=$(echo $RESPONSE | jq -r '.id')
    STATUS=$(echo $RESPONSE | jq -r '.status')
    
    if [ "$SCAN_ID" != "null" ]; then
        echo -e "${GREEN}✅ Scan created: ID=$SCAN_ID, Status=$STATUS${NC}"
        SCAN_IDS+=($SCAN_ID)
    else
        echo -e "❌ Failed to create scan"
        echo $RESPONSE | jq
    fi
    
    echo ""
    sleep 1
done

echo -e "\n${BLUE}📊 Summary:${NC}"
echo "Total scans created: ${#SCAN_IDS[@]}"
echo "Scan IDs: ${SCAN_IDS[@]}"

# Wait for scans to complete
echo -e "\n${BLUE}⏳ Waiting 15 seconds for scans to complete...${NC}"
sleep 15

# Check results
echo -e "\n${BLUE}📋 Checking scan results:${NC}\n"

for SCAN_ID in "${SCAN_IDS[@]}"; do
    RESULT=$(curl -s -X GET "http://localhost:8000/api/v1/scans/$SCAN_ID" \
      -H "Authorization: Bearer $TOKEN")
    
    TARGET=$(echo $RESULT | jq -r '.target_url')
    STATUS=$(echo $RESULT | jq -r '.status')
    PROGRESS=$(echo $RESULT | jq -r '.progress')
    
    echo "Scan $SCAN_ID: $TARGET"
    echo "  Status: $STATUS | Progress: $PROGRESS%"
    echo ""
done

echo -e "${GREEN}✅ All done!${NC}"
```

**Make it executable and run:**
```bash
chmod +x create_test_scans.sh
./create_test_scans.sh
```

---

## 📋 JSON Collection for Postman/Insomnia

Save this as `cyber_watchtower_collection.json`:

```json
{
  "name": "Cyber Watchtower API",
  "requests": [
    {
      "name": "1. Register User",
      "method": "POST",
      "url": "http://localhost:8000/api/v1/auth/register",
      "headers": {
        "Content-Type": "application/json"
      },
      "body": {
        "email": "demo@example.com",
        "password": "DemoPass123!",
        "full_name": "Demo User"
      }
    },
    {
      "name": "2. Login",
      "method": "POST",
      "url": "http://localhost:8000/api/v1/auth/login",
      "headers": {
        "Content-Type": "application/json"
      },
      "body": {
        "email": "demo@example.com",
        "password": "DemoPass123!"
      }
    },
    {
      "name": "3. Create Full Scan",
      "method": "POST",
      "url": "http://localhost:8000/api/v1/scans",
      "headers": {
        "Content-Type": "application/json",
        "Authorization": "Bearer {{TOKEN}}"
      },
      "body": {
        "target_url": "https://example.com",
        "scan_type": "full"
      }
    },
    {
      "name": "4. Get Scan by ID",
      "method": "GET",
      "url": "http://localhost:8000/api/v1/scans/1",
      "headers": {
        "Authorization": "Bearer {{TOKEN}}"
      }
    },
    {
      "name": "5. List My Scans",
      "method": "GET",
      "url": "http://localhost:8000/api/v1/scans?my_scans=true",
      "headers": {
        "Authorization": "Bearer {{TOKEN}}"
      }
    },
    {
      "name": "6. List All Scans",
      "method": "GET",
      "url": "http://localhost:8000/api/v1/scans",
      "headers": {
        "Authorization": "Bearer {{TOKEN}}"
      }
    },
    {
      "name": "7. Update Scan",
      "method": "PUT",
      "url": "http://localhost:8000/api/v1/scans/1",
      "headers": {
        "Content-Type": "application/json",
        "Authorization": "Bearer {{TOKEN}}"
      },
      "body": {
        "status": "completed",
        "progress": 100
      }
    },
    {
      "name": "8. Delete Scan",
      "method": "DELETE",
      "url": "http://localhost:8000/api/v1/scans/1",
      "headers": {
        "Authorization": "Bearer {{TOKEN}}"
      }
    }
  ]
}
```

---

## 🎯 Quick Reference

### **Most Common Commands**

```bash
# Set your token (do this once)
export TOKEN="your_jwt_token_here"

# Create scan
curl -X POST "http://localhost:8000/api/v1/scans" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com", "scan_type": "full"}'

# List scans
curl "http://localhost:8000/api/v1/scans?my_scans=true" \
  -H "Authorization: Bearer $TOKEN" | jq

# Get scan
curl "http://localhost:8000/api/v1/scans/1" \
  -H "Authorization: Bearer $TOKEN" | jq
```

---

## 📊 Expected Results

Each scan will complete in approximately **10 seconds** and produce:

**Progress File:** `/tmp/scan_output/{scan_id}/{scan_id}_progress.json`
```json
{
  "scan_id": "1",
  "progress": 100,
  "status": "running",
  "message": "Scan completed successfully",
  "timestamp": "2025-11-15T10:00:27Z"
}
```

**Results File:** `/tmp/scan_output/{scan_id}/{scan_id}_results.json`
```json
{
  "scan_id": "1",
  "target": "https://example.com",
  "scan_type": "test_scan",
  "status": "completed",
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
```

---

**Happy Testing! 🚀**
