# Test Execution Integration with Threat Modeler

## Overview

This guide demonstrates how to integrate the test execution system with the existing threat modeler workflow.

## The Complete Pipeline

```
1. User initiates scan with threat modeling
   ↓
2. Threat Modeler analyzes target
   → Generates threat model (JSON)
   ↓
3. Test Case Generator creates tests from threats
   → Generates test cases (JSON)
   ↓
4. Test Execution Engine runs tests
   → Stores results in database
   ↓
5. Results aggregated and reported
```

## Integration Points

### Point 1: AI Services Endpoint Enhancement

**Location**: `backend/app/api/v1/endpoints/ai_services.py`

Add endpoint to trigger full pipeline:

```python
@router.post("/analyze-and-test/{scan_id}")
async def analyze_and_test(
    scan_id: int,
    service_type: str,
    model: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Complete pipeline: Threat Modeling + Test Generation + Test Execution
    """
    # Get scan
    scan = db.query(Scan).filter(
        Scan.id == scan_id,
        Scan.user_id == current_user.id
    ).first()
    
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    # Queue complete pipeline
    from app.tasks.test_tasks import generate_and_execute_tests_task
    from app.ai_modules.threat_modeler import UniversalThreatModeler
    
    try:
        # Step 1: Generate threat model
        threat_modeler = UniversalThreatModeler()
        threat_model = threat_modeler.analyze(
            target_url=scan.target_url,
            service_type=service_type,
            model=model
        )
        
        # Step 2: Queue test generation and execution
        task = generate_and_execute_tests_task.delay(
            scan_id=scan_id,
            threat_model=threat_model
        )
        
        return {
            "success": True,
            "message": "Analysis and testing pipeline initiated",
            "task_id": task.id,
            "threat_model_summary": {
                "threats_identified": len(threat_model.get("threats", [])),
                "attack_vectors": len(threat_model.get("attack_vectors", []))
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
```

### Point 2: Scan Endpoint Enhancement

**Location**: `backend/app/api/v1/endpoints/scans.py`

Modify scan creation to optionally run tests:

```python
@router.post("", response_model=ScanResponse, status_code=status.HTTP_201_CREATED)
def create_scan(
    scan_data: ScanCreate,
    auto_test: bool = False,  # NEW: Auto-run tests
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create scan and optionally auto-execute tests.
    
    - **auto_test**: If true, automatically run threat modeling and tests
    """
    # ... existing scan creation code ...
    
    if auto_test:
        from app.tasks.test_tasks import generate_and_execute_tests_task
        from app.ai_modules.threat_modeler import UniversalThreatModeler
        
        # Generate threat model and queue test execution
        threat_modeler = UniversalThreatModeler()
        threat_model = threat_modeler.analyze(
            target_url=scan_data.target_url,
            service_type="ollama"  # or use configured default
        )
        
        task = generate_and_execute_tests_task.delay(
            scan_id=new_scan.id,
            threat_model=threat_model
        )
    
    return new_scan
```

### Point 3: Threat Modeler Module Enhancement

**Location**: `backend/app/ai_modules/threat_modeler_universal.py`

Add hook for test case generation:

```python
class UniversalThreatModeler:
    
    def analyze(self, target_url, **kwargs):
        """Generate threat model and optionally trigger tests"""
        
        # ... existing threat modeling code ...
        
        threat_model = {
            "target_url": target_url,
            "threats": threats_list,
            "attack_vectors": attack_vectors,
            "vulnerabilities": vulnerabilities
        }
        
        return threat_model
```

### Point 4: Test Case Generator Integration

**Location**: `backend/app/ai_modules/test_case_generator.py`

Ensure generator outputs proper format:

```python
class TestCaseGenerator:
    
    def generate_tests(self, threat_model):
        """
        Generate test cases from threat model.
        
        Returns list of test case dictionaries with this structure:
        [
            {
                "name": "Test name",
                "description": "Test description",
                "test_type": "sql_injection|xss|authentication|etc",
                "severity": "critical|high|medium|low|info",
                "test_steps": [
                    {
                        "type": "http_request|validation|injection",
                        "name": "Step name",
                        "method": "GET|POST|PUT|DELETE",
                        "endpoint": "/api/endpoint",
                        "payload": "test payload",
                        "expected_status": 200,
                        ...
                    },
                    ...
                ],
                "expected_result": "Expected outcome description",
                "tags": ["tag1", "tag2"]
            },
            ...
        ]
        """
        test_cases = []
        
        for threat in threat_model.get("threats", []):
            test_case = self._create_test_from_threat(threat)
            test_cases.append(test_case)
        
        return test_cases
    
    def _create_test_from_threat(self, threat):
        """Create test case from specific threat"""
        return {
            "name": f"Test: {threat.get('name')}",
            "test_type": threat.get("category", "general"),
            "severity": threat.get("severity", "medium"),
            "test_steps": self._generate_steps_for_threat(threat),
            "expected_result": f"Validate {threat.get('name')} is mitigated"
        }
```

## Workflow Examples

### Example 1: User Initiates Complete Analysis

```python
# 1. User calls endpoint
POST /api/v1/ai/analyze-and-test/1?service_type=ollama&model=llama2

# 2. Backend processes:
# Step A: Generate threat model
threat_model = UniversalThreatModeler().analyze("https://target.com")
# Result: 15 threats identified

# Step B: Generate test cases
test_cases = TestCaseGenerator().generate_tests(threat_model)
# Result: 25 test cases created

# Step C: Queue test execution
task = generate_and_execute_tests_task.delay(scan_id=1, threat_model)
# Result: Tests scheduled for execution

# 3. User receives task ID
{
    "task_id": "abc123-def456",
    "status": "Analysis and testing pipeline initiated",
    "threats_identified": 15,
    "tests_to_run": 25
}

# 4. User polls progress
GET /api/v1/tests/task-status/abc123-def456
# Response: Shows current step and progress

# 5. Results available when complete
GET /api/v1/tests/results/1
# Response: All test results with pass/fail status

GET /api/v1/tests/statistics/1
# Response: Summary stats (88% pass rate, etc)
```

### Example 2: Manual Test Creation and Execution

```python
# 1. User manually creates test case
POST /api/v1/tests/cases
{
    "name": "SQL Injection in Login",
    "test_type": "sql_injection",
    "severity": "critical",
    "scan_id": 1,
    "test_steps": [
        {
            "type": "http_request",
            "method": "POST",
            "endpoint": "/login",
            "body": {"username": "admin' OR '1'='1", "password": "anything"},
            "expected_status": 401
        }
    ],
    "expected_result": "SQL injection should be blocked"
}

# 2. Response includes test_case_id
{
    "id": 42,
    "status": "pending"
}

# 3. User executes test
POST /api/v1/tests/execute/42

# 4. Receives task ID
{
    "task_id": "xyz789"
}

# 5. Polls for results
GET /api/v1/tests/task-status/xyz789
# Shows: PASSED, output, execution_time_ms
```

### Example 3: Suite Execution After Threat Modeling

```python
# 1. Threat modeling completed - multiple tests created
# (This happened via generate_and_execute_tests_task)

# 2. Later, user wants to re-run all tests
POST /api/v1/tests/execute/scan/1

# 3. Receives task ID
{
    "task_id": "batch123"
}

# 4. Monitor execution progress
GET /api/v1/tests/task-status/batch123
# Shows: Step 1/25 completed, 4 passed so far

# 5. Get final results
GET /api/v1/tests/statistics/1
# Returns:
{
    "total_tests": 25,
    "passed": 22,
    "failed": 3,
    "success_rate": 88.0,
    "avg_execution_time_ms": 1200
}
```

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface                            │
│  (Frontend form or API request)                              │
└────────────────┬────────────────────────────────────────────┘
                 │
                 │ POST /api/v1/ai/analyze-and-test/{scan_id}
                 ↓
┌─────────────────────────────────────────────────────────────┐
│               API Layer (FastAPI)                            │
│  - Validate scan ownership                                   │
│  - Queue background task                                    │
│  - Return task ID to user                                   │
└────────────────┬────────────────────────────────────────────┘
                 │
                 │ celery task_id
                 ↓
┌─────────────────────────────────────────────────────────────┐
│              Background Task (Celery)                        │
│                                                              │
│  ┌──────────────────────────────┐                           │
│  │ 1. Threat Modeler            │                           │
│  │    - Analyze target          │                           │
│  │    - Generate threats        │                           │
│  │    - Return threat model     │                           │
│  └──────────────────┬───────────┘                           │
│                     │                                        │
│  ┌──────────────────▼───────────┐                           │
│  │ 2. Test Case Generator       │                           │
│  │    - Read threat model       │                           │
│  │    - Generate test cases     │                           │
│  │    - Save to DB              │                           │
│  └──────────────────┬───────────┘                           │
│                     │                                        │
│  ┌──────────────────▼───────────┐                           │
│  │ 3. Test Executor             │                           │
│  │    - Execute each test       │                           │
│  │    - Record results          │                           │
│  │    - Update statistics       │                           │
│  └──────────────────┬───────────┘                           │
│                     │                                        │
└────────────────┬────────────────────────────────────────────┘
                 │
    ┌────────────┴────────────┐
    │                         │
    ↓                         ↓
┌──────────────┐      ┌──────────────┐
│ Database     │      │ Cache        │
│              │      │ (Redis)      │
│ - test_cases │      │              │
│ - test_results│     │ Task status  │
│ - statistics │      │              │
└──────────────┘      └──────────────┘
    │                         │
    └────────────┬────────────┘
                 │
                 │ Polling: GET /api/v1/tests/{scan_id}
                 ↓
        ┌──────────────────┐
        │  User gets       │
        │  Results         │
        │  Statistics      │
        │  Progress        │
        └──────────────────┘
```

## Database Relationships

```
scans
├── test_cases (1:N)
│   ├── test_steps (JSON array)
│   └── test_results (1:N)
└── vulnerabilities (1:N)

users (1:N) test_cases
users (1:N) test_results

test_cases (1:N) test_results
```

## Monitoring and Visualizing Results

### Real-time Monitoring
```python
# Frontend polling approach
setInterval(async () => {
    const result = await fetch(
        `/api/v1/tests/task-status/${taskId}`,
        { headers: { Authorization: `Bearer ${token}` } }
    );
    const data = await result.json();
    updateProgressBar(data.state, data.progress);
}, 1000);
```

### Results Visualization
```javascript
// After test suite completed
const stats = await fetch(
    `/api/v1/tests/statistics/${scanId}`,
    { headers: { Authorization: `Bearer ${token}` } }
).then(r => r.json());

// Display: Pie chart (passed vs failed)
// Display: Bar chart (severity distribution)
// Display: Timeline (execution times)
```

## Error Handling

### Common Issues and Solutions

1. **Test Timeout**
   - Increase `TEST_EXECUTION_TIMEOUT` in env
   - Optimize slow test steps
   - Check network connectivity

2. **Celery Task Failed**
   - Check Celery logs
   - Verify Redis connection
   - Check database connectivity

3. **Test Case Generation Failed**
   - Check threat model format
   - Verify test generator module imports
   - Check required dependencies

4. **Execution Errors**
   - Review test step configuration
   - Validate target URL is accessible
   - Check test step payloads

## Performance Tips

1. **Optimize Test Steps**
   - Remove redundant validations
   - Use targeted HTTP requests
   - Keep test steps minimal

2. **Parallel Execution**
   - Configure Celery concurrency
   - Use multiple worker processes
   - Balance load across workers

3. **Database Optimization**
   - Index frequently queried columns
   - Archive old test results
   - Regular database maintenance

## Next Steps

1. **Test the Implementation**
   - Run the integration guide examples
   - Monitor Celery task execution
   - Verify database records

2. **Customize Test Steps**
   - Extend test step executors
   - Add custom validation types
   - Support additional injection types

3. **Add Frontend Integration**
   - Create test execution UI
   - Build results dashboard
   - Add real-time progress updates

4. **Production Deployment**
   - Configure production Celery setup
   - Set up monitoring/alerting
   - Plan test data retention policy
