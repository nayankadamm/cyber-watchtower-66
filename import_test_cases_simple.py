#!/usr/bin/env python3
"""
Simple test case importer - loads SECURITY_TEST_CASES.json and imports via API
Run on Ubuntu VM: python3 import_test_cases_simple.py
"""

import json
import requests
import sys
from pathlib import Path

# Configuration
API_BASE = "http://localhost:8000"
EMAIL = "testuser@demo.com"
PASSWORD = "testpass123"

def load_test_cases():
    """Load test cases from JSON file"""
    test_file = Path("SECURITY_TEST_CASES.json")
    if not test_file.exists():
        print(f"❌ File not found: {test_file}")
        sys.exit(1)
    
    with open(test_file) as f:
        return json.load(f)

def get_token():
    """Get authentication token"""
    url = f"{API_BASE}/api/v1/auth/login"
    data = {"email": EMAIL, "password": PASSWORD}
    
    try:
        response = requests.post(url, json=data)
        response.raise_for_status()
        token = response.json().get("access_token")
        if not token:
            print("❌ No access_token in response")
            sys.exit(1)
        print(f"✅ Got token: {token[:30]}...")
        return token
    except Exception as e:
        print(f"❌ Failed to authenticate: {e}")
        sys.exit(1)

def import_test_case(token, test_case):
    """Import a single test case"""
    test_id = test_case.get("id")
    title = test_case.get("title")
    
    url = f"{API_BASE}/api/v1/tests/execute/{test_id}"
    
    # Prepare request body
    body = {
        "variables": {"base_url": API_BASE},
        "test_case": test_case
    }
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, json=body, headers=headers)
        response.raise_for_status()
        result = response.json()
        
        if "task_id" in result:
            task_id = result["task_id"]
            print(f"  ✅ {test_id}: {title[:50]}")
            print(f"     → Task ID: {task_id[:20]}...")
            return True
        else:
            print(f"  ⚠️  {test_id}: Unexpected response: {result}")
            return False
    except requests.exceptions.HTTPError as e:
        print(f"  ❌ {test_id}: HTTP Error {e.response.status_code}")
        print(f"     Response: {e.response.text[:100]}")
        return False
    except Exception as e:
        print(f"  ❌ {test_id}: {e}")
        return False

def main():
    print("🚀 Importing test cases from SECURITY_TEST_CASES.json...\n")
    
    # Load test cases
    test_cases = load_test_cases()
    print(f"📋 Loaded {len(test_cases)} test cases\n")
    
    # Get token
    print("🔐 Authenticating...")
    token = get_token()
    print()
    
    # Import test cases
    print("📤 Importing test cases...")
    successful = 0
    failed = 0
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"{i}/{len(test_cases)}", end=" ")
        if import_test_case(token, test_case):
            successful += 1
        else:
            failed += 1
    
    print(f"\n✅ Import complete!")
    print(f"   Successful: {successful}")
    print(f"   Failed: {failed}")
    
    if successful > 0:
        print(f"\n🌐 View on frontend: http://172.31.42.159:8081")
        print(f"   Login: {EMAIL}")

if __name__ == "__main__":
    main()
