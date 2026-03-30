#!/usr/bin/env python3
"""
Import test cases from SECURITY_TEST_CASES.json to the backend API
"""
import json
import requests
import sys
from pathlib import Path

API_BASE = "http://localhost:8000"
EMAIL = "testuser@demo.com"
PASSWORD = "testpass123"

def get_auth_token():
    """Get JWT token from backend"""
    response = requests.post(
        f"{API_BASE}/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD}
    )
    if response.status_code != 200:
        print(f"❌ Failed to authenticate: {response.text}")
        sys.exit(1)
    token = response.json()["access_token"]
    print(f"✅ Got auth token: {token[:20]}...")
    return token

def import_test_cases(token):
    """Import test cases from JSON file"""
    test_file = Path("SECURITY_TEST_CASES.json")
    
    if not test_file.exists():
        print(f"❌ File not found: {test_file}")
        sys.exit(1)
    
    with open(test_file) as f:
        test_cases = json.load(f)
    
    print(f"📋 Found {len(test_cases)} test cases to import")
    
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    
    for tc in test_cases:
        test_id = tc.get("id")
        print(f"\n  Importing {test_id}: {tc.get('title')}...")
        
        # Execute endpoint with test case definition
        # The backend will create it if it doesn't exist
        try:
            response = requests.post(
                f"{API_BASE}/api/v1/tests/execute/{test_id}",
                json={
                    "variables": {"base_url": "http://localhost:8000"},
                    "test_case": tc
                },
                headers=headers
            )
            
            if response.status_code in [200, 201, 202]:
                result = response.json()
                print(f"    ✅ Created/Updated - task_id: {result.get('task_id')}")
            else:
                print(f"    ⚠️  Response {response.status_code}: {response.text[:100]}")
                
        except Exception as e:
            print(f"    ❌ Error: {e}")
    
    print("\n✅ Import complete!")
    print(f"\nNext steps:")
    print(f"1. Go to http://172.31.42.159:8081")
    print(f"2. Login with: testuser@demo.com / testpass123")
    print(f"3. Pre-defined test cases should appear in the list")

if __name__ == "__main__":
    print("🚀 Importing Security Test Cases...\n")
    
    try:
        token = get_auth_token()
        import_test_cases(token)
    except KeyboardInterrupt:
        print("\n⏹️  Cancelled")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
