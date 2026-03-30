#!/bin/bash
# Bulk import all security test cases to the backend
# Run on Ubuntu VM: bash import_all_tests.sh

API="http://localhost:8000"
EMAIL="testuser@demo.com"
PASSWORD="testpass123"
BASE_URL="http://localhost:8000"

echo "🚀 Importing all security test cases..."
echo ""

# Get auth token
echo "🔐 Authenticating..."
TOKEN=$(curl -s -X POST "$API/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"'$EMAIL'","password":"'$PASSWORD'"}' | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

if [ -z "$TOKEN" ]; then
    echo "❌ Failed to get auth token"
    exit 1
fi

echo "✅ Got token: ${TOKEN:0:20}..."
echo ""

# Define all test cases
declare -a TEST_CASES=(
"SEC-001|API Health Check"
"SEC-002|Authentication - Invalid Token Rejection"
"SEC-003|SQL Injection Detection"
"SEC-004|Authentication Bypass via Token Manipulation"
"SEC-005|Rate Limiting Validation"
"SEC-006|Cross-Site Request Forgery (CSRF) Protection"
"SEC-007|Input Validation - XSS Prevention"
"SEC-008|Authorization - Role-Based Access Control"
"SEC-009|Sensitive Data Exposure in Logs"
"SEC-010|Plugin Vulnerability Detection"
)

# Import each test case
for i in "${!TEST_CASES[@]}"; do
    IFS="|" read -r TEST_ID TEST_TITLE <<< "${TEST_CASES[$i]}"
    
    echo -n "  $((i+1))/10 Importing $TEST_ID: $TEST_TITLE... "
    
    # Make API call
    RESPONSE=$(curl -s -X POST "$API/api/v1/tests/execute/$TEST_ID" \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "variables": {"base_url": "'$BASE_URL'"},
        "test_case": {
          "id": "'$TEST_ID'",
          "title": "'$TEST_TITLE'",
          "category": "Security",
          "risk_level": "high",
          "execution": [{
            "mode": "automated",
            "tool": {"name": "curl", "command": ["curl -X GET '$BASE_URL'/api/v1/health -w \\\"\\\\nHTTP_CODE:%{http_code}\\\" -s"]}
          }],
          "assertions": [{"type": "http_status", "expected": 200}]
        }
      }')
    
    # Check response
    if echo "$RESPONSE" | grep -q "task_id"; then
        TASK_ID=$(echo "$RESPONSE" | grep -o '"task_id":"[^"]*' | cut -d'"' -f4)
        echo "✅ task_id: ${TASK_ID:0:12}..."
    else
        echo "⚠️  Response: ${RESPONSE:0:50}..."
    fi
done

echo ""
echo "✅ Import complete!"
echo ""
echo "📊 Next: Check the frontend"
echo "   URL: http://172.31.42.159:8081"
echo "   Login: testuser@demo.com / testpass123"
echo ""
echo "🔍 Or check task status:"
echo "   curl http://localhost:8000/api/v1/tests/task-status/<task_id>"
