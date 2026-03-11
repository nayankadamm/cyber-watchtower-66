# Test Execution Implementation Guide

## Overview

This document describes the test case execution system that has been integrated into Cyber Watchtower. The system enables end-to-end test execution based on generated test cases.

**Status**: Complete implementation on `ToRelease1` branch

## Architecture

```
Threat Modeler
    ↓
Generates: Security Threats & Attack Vectors
    ↓
Test Case Generator
    ↓
Generates: JSON-based Test Cases
    ↓
Test Storage (Database)
    ↓
Test Execution Engine
    ↓
Executes: Individual & Suite Tests
    ↓
Test Results Storage
    ↓
Analytics & Reporting
```

## Components Implemented

### 1. Database Models (app/models/test_case.py)

#### TestCase Model
- Stores generated test cases
- Links to scans and users
- Contains test steps (JSON format)
- Tracks execution history
- Fields:
  - `name`: Test case name
  - `test_type`: Type of test (sql_injection, xss, etc.)
  - `severity`: Critical/High/Medium/Low/Info
  - `test_steps`: Array of step objects
  - `expected_result`: Expected outcome
  - `status`: pending/running/passed/failed/skipped
  - `execution_count`: Track how many times executed
  - `source_threat_model`: Reference to generating threat model

#### TestResult Model
- Records each test execution
- Allows execution history tracking
- Fields:
  - `test_case_id`: Reference to test case
  - `status`: Execution status
  - `passed`: Boolean result
  - `output`: Test execution output
  - `error_message`: Failure details
  - `execution_time_ms`: Performance metrics
  - `test_environment`: Context metadata

### 2. Test Execution Service (app/services/test_execution_service.py)

**Class**: `TestExecutionService`

**Key Methods**:

#### `execute_test_case(test_case, target_url, db, timeout=30)`
- Executes a single test case
- Processes test steps
- Records results
- Returns: TestResult object

#### `execute_test_suite(test_cases, scan_id, target_url, db)`
- Executes multiple test cases
- Tracks pass/fail statistics
- Returns: Execution summary

#### `_execute_single_step(step, target_url, step_number)`
- Executes individual test step
- Supports multiple step types:
  - `http_request`: Send HTTP requests
  - `validation`: Assertion checks
  - `injection`: Injection attack tests

**Supported Step Types**:

1. **HTTP Request Steps**
   ```json
   {
     "type": "http_request",
     "name": "Test Login Endpoint",
     "method": "POST",
     "endpoint": "/api/login",
     "headers": {"Content-Type": "application/json"},
     "body": {"username": "test", "password": "test"},
     "expected_status": 200
   }
   ```

2. **Validation Steps**
   ```json
   {
     "type": "validation",
     "name": "Validate Response",
     "validation_type": "contains",
     "expected_value": "success",
     "actual_value": "response_body"
   }
   ```

3. **Injection Steps**
   ```json
   {
     "type": "injection",
     "name": "SQL Injection Test",
     "injection_type": "sql",
     "endpoint": "/search",
     "parameter": "query",
     "payload": "' OR '1'='1"
   }
   ```

### 3. Celery Tasks (app/tasks/test_tasks.py)

**Tasks**:

1. **`execute_test_case_task(test_case_id, target_url)`**
   - Async execution of single test
   - Queue: celery
   - Returns: Execution result with metrics

2. **`execute_test_suite_task(scan_id)`**
   - Async execution of scan's test suite
   - Executes all pending test cases
   - Returns: Suite summary with pass/fail counts

3. **`generate_and_execute_tests_task(scan_id, threat_model)`**
   - Integration: Threat Model → Test Generation → Execution
   - Generates test cases from threat model
   - Automatically executes generated tests
   - Returns: Generation and execution results

### 4. API Endpoints (app/api/v1/endpoints/tests.py)

All endpoints require authentication (Bearer token)

#### Test Case Management

**POST `/api/v1/tests/cases`**
- Create manual test case
- Request body:
  ```json
  {
    "name": "SQL Injection Test",
    "description": "Test for SQL injection vulnerability",
    "test_type": "sql_injection",
    "severity": "critical",
    "test_steps": [...],
    "expected_result": "Injection should fail",
    "scan_id": 1,
    "tags": ["database", "input-validation"]
  }
  ```
- Response: Created test case with ID

**GET `/api/v1/tests/cases/{scan_id}`**
- List test cases for scan
- Query params:
  - `page`: Page number (default: 1)
  - `page_size`: Items per page (default: 20)
  - `status_filter`: Filter by status
- Response: Paginated test case list

**GET `/api/v1/tests/cases/{test_case_id}/details`**
- Get single test case details
- Response: Full test case object

#### Test Execution

**POST `/api/v1/tests/execute/{test_case_id}`**
- Execute single test case asynchronously
- Response:
  ```json
  {
    "success": true,
    "message": "Test case execution queued",
    "task_id": "celery-task-uuid",
    "test_case_id": 1
  }
  ```

**POST `/api/v1/tests/execute/scan/{scan_id}`**
- Execute all tests for a scan
- Response: Task ID for progress tracking

**GET `/api/v1/tests/task-status/{task_id}`**
- Get Celery task status
- Response example:
  ```json
  {
    "success": true,
    "task_id": "uuid",
    "state": "SUCCESS",
    "result": {...}
  }
  ```

#### Results & Analytics

**GET `/api/v1/tests/results/{scan_id}`**
- Get test results for scan
- Pagination supported
- Response: List of test result objects

**GET `/api/v1/tests/statistics/{scan_id}`**
- Get test execution statistics
- Response:
  ```json
  {
    "success": true,
    "scan_id": 1,
    "total_tests": 25,
    "passed": 22,
    "failed": 3,
    "success_rate": 88.0,
    "avg_execution_time_ms": 1250
  }
  ```

## Integration Points

### 1. Threat Modeler → Test Generator
```python
from app.ai_modules.threat_modeler import UniversalThreatModeler

threat_modeler = UniversalThreatModeler()
threat_model = threat_modeler.analyze(...)  # Generates threat model

from app.ai_modules.test_case_generator import TestCaseGenerator
test_generator = TestCaseGenerator()
test_cases = test_generator.generate_tests(threat_model)  # Generates test cases
```

### 2. Test Generator → Executor
```python
from app.services.test_execution_service import TestExecutionService

for test_case in test_cases:
    result = TestExecutionService.execute_test_case(
        test_case=test_case,
        target_url=target_url,
        db=db
    )
```

### 3. Scan Workflow Integration
Test execution can be triggered:

1. **After threat modeling**:
   ```python
   from app.tasks.test_tasks import generate_and_execute_tests_task
   
   task = generate_and_execute_tests_task.delay(
       scan_id=scan.id,
       threat_model=threat_model_data
   )
   ```

2. **Manual execution for existing tests**:
   ```python
   task = execute_test_suite_task.delay(scan_id=scan.id)
   ```

## Usage Examples

### 1. Create and Execute a Test

```bash
# Create test case
curl -X POST http://localhost:8000/api/v1/tests/cases \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Authentication Bypass Test",
    "test_type": "authentication",
    "severity": "high",
    "test_steps": [
      {
        "type": "http_request",
        "method": "POST",
        "endpoint": "/api/login",
        "body": {"username": "admin", "password": "wrongpass"},
        "expected_status": 401
      }
    ],
    "expected_result": "Login should fail with 401",
    "scan_id": 1
  }'

# Execute test
curl -X POST http://localhost:8000/api/v1/tests/execute/1 \
  -H "Authorization: Bearer <token>"

# Check status
curl http://localhost:8000/api/v1/tests/task-status/<task_id> \
  -H "Authorization: Bearer <token>"
```

### 2. Auto-Generate and Execute Tests

```python
# In your scan endpoint or background task
from app.tasks.test_tasks import generate_and_execute_tests_task

threat_model = threat_modeler.analyze(scan.target_url)

task = generate_and_execute_tests_task.delay(
    scan_id=scan.id,
    threat_model=threat_model
)

# Monitor progress
# User polls /api/v1/tests/task-status/{task_id}
```

### 3. Get Test Results

```bash
# Get results with pagination
curl "http://localhost:8000/api/v1/tests/results/1?page=1&page_size=10" \
  -H "Authorization: Bearer <token>"

# Get statistics
curl http://localhost:8000/api/v1/tests/statistics/1 \
  -H "Authorization: Bearer <token>"
```

## Database Schema

### test_cases table
```sql
id (PK)
scan_id (FK)
user_id (FK)
name VARCHAR(500)
description TEXT
test_type VARCHAR(100)
severity ENUM
test_steps JSON
expected_result TEXT
actual_result TEXT (nullable)
status ENUM (pending, running, passed, failed, skipped)
execution_count INT
last_executed_at DATETIME (nullable)
tags JSON
source_threat_model JSON
created_at DATETIME
updated_at DATETIME
```

### test_results table
```sql
id (PK)
test_case_id (FK)
scan_id (FK)
user_id (FK)
status ENUM
passed BOOLEAN
output TEXT
error_message TEXT
execution_time_ms INT
test_environment JSON
executed_at DATETIME
created_at DATETIME
```

## Configuration

### Environment Variables
```bash
# Celery Configuration
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Test Execution
TEST_EXECUTION_TIMEOUT=30  # seconds
MAX_PARALLEL_TESTS=5  # concurrent test executions
```

### Requirements
```
Add to requirements.txt:
celery==5.3.0  # Already included
redis==5.0.0   # For Celery broker
requests==2.31.0  # For HTTP test steps
```

## Migration Steps

1. **Run Database Migrations**
   ```bash
   cd backend
   alembic upgrade head
   ```

2. **Test the Implementation**
   ```bash
   # Start backend server
   python -m uvicorn app.main:app --reload
   
   # In another terminal, start Celery worker
   celery -A app.celery_app worker --loglevel=info
   
   # Test endpoints
   curl http://localhost:8000/api/v1/tests/cases/1
   ```

## Testing

### Unit Tests
```python
# backend/tests/test_execution.py

def test_execute_http_step():
    """Test HTTP request step execution"""
    step = {
        "type": "http_request",
        "method": "GET",
        "endpoint": "/api/health",
        "expected_status": 200
    }
    result = TestExecutionService._execute_http_step(step, "http://localhost:8000")
    assert result["passed"] == True

def test_execute_validation_step():
    """Test validation step execution"""
    step = {
        "type": "validation",
        "validation_type": "contains",
        "expected_value": "success",
        "actual_value": "success message"
    }
    result = TestExecutionService._execute_validation_step(step)
    assert result["passed"] == True
```

## Performance Considerations

1. **Test Execution Timeout**: Default 30 seconds per test
2. **Concurrent Execution**: Limited by pool size in Celery
3. **Result Storage**: TestResult records preserved indefinitely
4. **Database Queries**: Indexed on scan_id and user_id for fast queries

## Troubleshooting

### Tests Not Executing
1. Check Celery worker is running
2. Verify Redis connection (broker)
3. Check logs: `celery -A app.celery_app worker --loglevel=debug`

### Slow Test Execution
1. Check network latency to target
2. Reduce number of concurrent tests
3. Optimize test steps (remove unnecessary steps)

### Database Issues
1. Verify migrations: `alembic current`
2. Check table existence: `SELECT * FROM test_cases LIMIT 1`
3. Review alembic/versions/ for latest migration

## Future Enhancements

1. **Test Templates**: Pre-built test case templates for common vulnerabilities
2. **Parallel Execution**: Execute tests in parallel for faster suite completion
3. **Test Reporting**: Generate PDF/HTML reports with graphs
4. **Test Scheduling**: Schedule test execution at intervals
5. **Failure Analysis**: AI-powered analysis of test failures
6. **Test Optimization**: Deduplicate and optimize test suites
7. **Integration with SIEM**: Send results to security monitoring systems
8. **Risk Scoring**: Calculate risk based on test results

## Support

For issues or questions about the test execution implementation:
1. Check logs in `backend/logs/`
2. Review Celery task status
3. Verify database schema with migrations
4. Test API endpoints with curl/Postman
