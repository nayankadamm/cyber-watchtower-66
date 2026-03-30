# Cyber Watchtower - Security Test Case Automation
## Work Breakdown Structure & Architecture Documentation

**Project Duration**: Nov 2025 - Present (Mar 2026)  
**Current Phase**: PoC (Proof of Concept) - Core Functionality Testing  
**Overall Completion**: ~65%

---

## 1. ARCHITECTURE & WORKFLOW

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     THREAT MODEL INPUT                       │
│  (Markdown/YAML/JSON file or free-text threat description)   │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                AI-BASED TEST CASE GENERATION                 │
│  • LLM Service (Ollama/LMStudio/OpenAI/Claude/Gemini)       │
│  • Generates: Test steps, assertions, preconditions         │
│  • Framework: FastAPI Backend + React Frontend              │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│          TEST CASES DISPLAYED IN UI (FRONTEND)              │
│  • React Component: TestCases.tsx & Reports.tsx             │
│  • Show: 10 automated test cases with details               │
│  • Actions: View, Download, Execute buttons                 │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│      TEST CASE EXECUTION (CURRENTLY IN DEVELOPMENT)        │
│  1. User selects test case & clicks Execute                │
│  2. Frontend collects required variables ({{base_url}}, etc)│
│  3. Backend creates TestResult record + saves TestCase    │
│  4. Celery queues async task for execution                 │
│  5. Test commands run (curl, nmap, sqlmap, etc)            │
│  6. Frontend polls for results via task_status endpoint    │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│            EXECUTION RESULTS & PERSISTENCE                  │
│  • Database: PostgreSQL stores all results                  │
│  • Status: PENDING → PROGRESS → SUCCESS/FAILURE            │
│  • Output: Command output, execution time, errors          │
│  • Reports: User can view/download results                 │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 Data Flow - Test Case Execution

```
FRONTEND (React)                 BACKEND (FastAPI)           DATABASE (PostgreSQL)
────────────────────────────    ──────────────────────       ──────────────────────
Select Test Case                                             
    │                                                        
    ├──> Collect Variables                                   
    │    (base_url = http://...)                             
    │                                                        
    └──> POST /api/v1/tests/execute/{id} ──────────────────>  ✓ Check/Create TestCase
                                         │                   │
                                         ├──────────────────> ✓ Create TestResult
                                         │    Status: pending │
                                         │                   ✓ Generate task_id
                                         │                   
                                         ├──> Queue Celery Task
                                         │    (execute_test_case_task)
                                         │
<─────── Response: {task_id, result_id} ◄─────────────────────
    │                                                        
    └──> Poll GET /api/v1/tests/task-status/{task_id}      
         (every 2 seconds)                                   
                                    │                        
                                    ├──> Check Celery Status  
                                    │    Update TestResult    
                                    │    Status: progress    
                                    │                        
                                    ├──────────────────────> ✓ Update Status & Result
                                    │                       │   when complete
                                    │                       │
<───────── Response: {status, result} ◄────────────────────────
    │                                                        
    └──> Display Results to User                            
         ✅ Test Passed                                      
         ❌ Test Failed                                      
         ⏳ Still executing...                               
```

### 1.3 Technology Stack

| Component | Technology | Version | Status |
|-----------|-----------|---------|--------|
| Frontend | React + TypeScript | 18.x | ✅ Working |
| Build Tool | Vite | 5.4 | ✅ Working |
| UI Framework | Shadcn + Tailwind | Latest | ✅ Working |
| Backend | FastAPI | 0.104+ | ✅ Working |
| Python | Python | 3.11 | ✅ Working |
| Database | PostgreSQL | 16-alpine | ✅ Working |
| Cache | Redis | 7-alpine | ✅ Working |
| Task Queue | Celery | Latest | ✅ Working |
| LLM Services | Ollama/LMStudio/OpenAI/Claude/Gemini | Multiple | ✅ Configurable |
| Container | Docker Compose | Latest | ✅ Working |
| Port | Frontend | 8082 (was 8081) | ✅ Configurable |
| Port | Backend | 8000 | ✅ Working |
| Port | PostgreSQL | 5432 | ✅ Working |
| Port | Redis | 6379 | ✅ Working |
| Port | Ollama | 11434 | ✅ Working |

---

## 2. WORK BREAKDOWN STRUCTURE (WBS)

### Phase 1: Foundation Setup (COMPLETED - 100%)
| Task | Description | Status | Completion | Owner | Notes |
|------|-------------|--------|-----------|-------|-------|
| 1.1 | Setup FastAPI Backend | ✅ Complete | 100% | Team | Database + migrations ready |
| 1.2 | Setup React Frontend | ✅ Complete | 100% | Team | Vite + TypeScript configured |
| 1.3 | PostgreSQL Database Schema | ✅ Complete | 100% | Team | TestCase, TestResult models created |
| 1.4 | Celery + Redis Setup | ✅ Complete | 100% | Team | Background task executor ready |
| 1.5 | LLM Service Integration | ✅ Complete | 100% | Team | Ollama/LMStudio/OpenAI available |
| 1.6 | Docker Containerization | ✅ Complete | 100% | Team | docker-compose.yml configured |

### Phase 2: Test Case Generation (COMPLETED - 100%)
| Task | Description | Status | Completion | Owner | Notes |
|------|-------------|--------|-----------|-------|-------|
| 2.1 | Threat Model Input (UI) | ✅ Complete | 100% | Team | Upload/paste/select reports |
| 2.2 | AI-Based Generation (Backend) | ✅ Complete | 100% | Team | LLM generates 10 test cases |
| 2.3 | Test Case Schema | ✅ Complete | 100% | Team | Automated + manual execution modes |
| 2.4 | Display Generated Cases (UI) | ✅ Complete | 100% | Team | TestCases.tsx + Reports.tsx |
| 2.5 | Download Functionality | ✅ Complete | 100% | Team | JSON + Markdown export |
| 2.6 | Save to Reports | ✅ Complete | 100% | Team | Persistent report storage |

### Phase 3: Test Case Execution - Infrastructure (COMPLETED - 95%)
| Task | Description | Status | Completion | Owner | Notes |
|------|-------------|--------|-----------|-------|-------|
| 3.1 | Variable Collection Modal (UI) | ✅ Complete | 100% | Team | Dialog for {{base_url}} input |
| 3.2 | API Endpoint: /execute/{id} (Backend) | ✅ Complete | 100% | Team | Accepts variables + test case |
| 3.3 | Database: TestResult Model | ✅ Complete | 100% | Team | Tracks execution state + result |
| 3.4 | Celery Task Setup | ✅ Complete | 100% | Team | execute_test_case_task created |
| 3.5 | Task Status Polling (UI) | ✅ Complete | 100% | Team | Every 2 seconds via GET /task-status/{id} |
| 3.6 | Enum Type Fixes | ✅ Complete | 98% | Team | Changed SQLEnum to String (case sensitivity) |
| 3.7 | Foreign Key Auto-Save | ✅ Complete | 100% | Team | TestCase auto-created before TestResult |
| 3.8 | State Management (Frontend) | ✅ Complete | 100% | Team | currentTestCase state in both components |

### Phase 4: Test Case Execution - Implementation (IN PROGRESS - 60%)
| Task | Description | Status | Completion | Owner | ETA | Notes |
|------|-------------|--------|-----------|-------|-----|-------|
| 4.1 | Command Execution Engine | 🔨 In Progress | 70% | Nandavardhan | 27-Mar | execute_command() in test_tasks.py |
| 4.2 | Variable Substitution {{}} | 🔨 In Progress | 80% | Nandavardhan | 27-Mar | Already supports {{base_url}} |
| 4.3 | Curl/HTTP Execution | 🔨 In Progress | 60% | Nandavardhan | 28-Mar | Test curl commands against targets |
| 4.4 | Nmap Command Execution | ⏳ Blocked | 0% | Nandavardhan | 29-Mar | Requires network access |
| 4.5 | SQLMap Command Execution | ⏳ Blocked | 0% | Nandavardhan | 29-Mar | Requires target setup |
| 4.6 | Assertion/Validation Logic | 🔨 In Progress | 50% | Nandavardhan | 28-Mar | Check response codes, output parsing |
| 4.7 | Output Capture & Storage | 🔨 In Progress | 70% | Nandavardhan | 27-Mar | Store execution time, stdout, stderr |
| 4.8 | Error Handling & Timeouts | 🔨 In Progress | 60% | Nandavardhan | 28-Mar | 30-second timeout per command |
| 4.9 | Results Display (UI) | 🔨 In Progress | 75% | Nandavardhan | 27-Mar | Show passed/failed with output |
| 4.10 | Retry Logic | ⏳ Not Started | 0% | Nandavardhan | 30-Mar | Configurable retry attempts |

### Phase 5: Test Case Execution - Testing & Validation (PLANNED - 0%)
| Task | Description | Status | Completion | Owner | ETA | Notes |
|------|-------------|--------|-----------|-------|-----|-------|
| 5.1 | End-to-End Execution Test | ⏳ Blocked | 0% | Nandavardhan | 30-Mar | Requires working infrastructure |
| 5.2 | Variable Substitution Tests | ⏳ Blocked | 0% | Nandavardhan | 30-Mar | Test {{}} replacement edge cases |
| 5.3 | Network Target Tests | ⏳ Blocked | 0% | Nandavardhan | 31-Mar | curl against real endpoints |
| 5.4 | Assertion Validation Tests | ⏳ Blocked | 0% | Nandavardhan | 31-Mar | Check status code validation |
| 5.5 | Error Scenario Tests | ⏳ Blocked | 0% | Nandavardhan | 01-Apr | Invalid targets, timeouts |
| 5.6 | Performance Testing | ⏳ Blocked | 0% | Nandavardhan | 02-Apr | Bulk test execution |
| 5.7 | Load Testing | ⏳ Blocked | 0% | Nandavardhan | 03-Apr | Multiple simultaneous executions |

### Phase 6: PoC Demo Readiness (PLANNED - 0%)
| Task | Description | Status | Completion | Owner | ETA | Notes |
|------|-------------|--------|-----------|-------|-----|-------|
| 6.1 | Demo Script Preparation | ⏳ Not Started | 0% | Nandavardhan | 03-Apr | Step-by-step execution scenario |
| 6.2 | Documentation | ⏳ Not Started | 0% | Nandavardhan | 03-Apr | User guide + architecture docs |
| 6.3 | Demo Environment Setup | ⏳ Not Started | 0% | Nandavardhan | 04-Apr | Standalone demo VM/Docker |
| 6.4 | PoC Demo Execution | ⏳ Not Started | 0% | Nandavardhan | 05-Apr | Live demonstration |

---

## 3. CURRENT STATUS SUMMARY

### ✅ COMPLETED (Phase 1-2, 60% of Phase 3-4)
- AI-based test case generation from threat models
- Test case UI display and management
- Database schema (TestCase, TestResult models)
- Variable collection modal
- API endpoints for execution
- Celery background task execution
- State management (currentTestCase)
- Enum type case sensitivity fix
- Foreign key constraint resolution
- Auto-save TestCase before execution

### 🔨 IN PROGRESS (Core execution engine)
- Command execution logic (`execute_command()`)
- Variable substitution in commands
- HTTP/Curl test execution
- Assertion validation logic
- Output capture and result storage
- Error handling and timeouts
- Frontend result display

### ⏳ BLOCKED (Infrastructure/environment dependencies)
- Nmap execution (requires network access to targets)
- SQLMap execution (requires active web application targets)
- Full end-to-end testing (environment not stable)
- Performance/load testing

### ❌ NOT STARTED (Phase 5-6)
- Comprehensive test coverage
- Retry/retry-with-backoff logic
- Demo preparation
- Production documentation

---

## 4. CURRENT BLOCKERS & DEPENDENCIES

### 🚨 CRITICAL BLOCKERS

| # | Blocker | Impact | Root Cause | Resolution | ETA |
|---|---------|--------|-----------|-----------|-----|
| B1 | **Disk Space Issue** | Can't rebuild containers | VM /dev/root 100% full | Removed old Docker images | ✅ Done |
| B2 | **PostgreSQL Enum Case Sensitivity** | Test execution fails with "invalid input value for enum" | SQLAlchemy SQLEnum sends uppercase (PENDING) but DB expects lowercase (pending) | Changed to String type | ✅ Done |
| B3 | **Test Case Foreign Key Violation** | Cannot find test case in database | Test cases displayed in UI but never persisted to DB | Auto-save TestCase before creating TestResult | ✅ Done |
| B4 | **Target Infrastructure** | Cannot test real commands (curl, nmap, sqlmap) | No active web application or network targets available | Need test application or mock endpoints | ⏳ Pending |
| B5 | **Environment Configuration** | Multiple port conflicts, unstable state | Previous containers on ports 8080/8081 not cleaned up | Document and script environment setup | 29-Mar |

### ⚠️ DEPENDENCIES

| # | Dependency | Blocking | Required By | Status |
|---|-----------|----------|------------|--------|
| D1 | PostgreSQL 16 running | 4.x | TestResult persistence | ✅ Running |
| D2 | Redis cache | 4.x | Task queue (Celery) | ✅ Running |
| D3 | Celery worker | 4.x | Async task execution | ✅ Running |
| D4 | LLM Service online | 2.x | Test case generation | ✅ Available (Ollama/LMStudio) |
| D5 | Active test targets | 4.x | Realistic command execution | ❌ Not available |
| D6 | Stable VM environment | All | Development & testing | ⚠️ Partially stable |

### 📋 TECHNICAL RISKS

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|-----------|
| R1 | Command injection in variable substitution | Medium | Security vulnerability | Validate/sanitize variables, use parameterized execution |
| R2 | Long-running tests timeout | High | Test fails on slow targets | Configurable timeout, add retry logic |
| R3 | Async task loss on worker crash | Medium | Lost execution results | Store state in DB before execution, add message queue ack |
| R4 | Database scaling | Low | Performance degrades | Already have indexes, but monitor growth |
| R5 | LLM generation quality varies | Medium | Poor test cases generated | Prompt engineering, test case validation |

---

## 5. OPEN ACTION ITEMS

| # | Action Item | Owner | Status | Priority | Due Date |
|---|-------------|-------|--------|----------|----------|
| A1 | **Complete command execution engine** | Nandavardhan | In Progress | 🔴 CRITICAL | 27-Mar |
| A2 | **Test curl execution against http://172.31.42.159:8000** | Nandavardhan | In Progress | 🔴 CRITICAL | 27-Mar |
| A3 | **Document environment setup & port allocation** | Nandavardhan | Not Started | 🟠 HIGH | 28-Mar |
| A4 | **Set up test application or mock API for validation** | Nandavardhan | Blocked | 🟠 HIGH | 29-Mar |
| A5 | **Implement assertion validation logic** | Nandavardhan | In Progress | 🟠 HIGH | 28-Mar |
| A6 | **Add retry logic for failed executions** | Nandavardhan | Not Started | 🟡 MEDIUM | 30-Mar |
| A7 | **Prepare PoC demo script & walkthrough** | Nandavardhan | Not Started | 🟠 HIGH | 03-Apr |
| A8 | **Final end-to-end testing** | Nandavardhan | Blocked | 🔴 CRITICAL | 04-Apr |
| A9 | **Create deployment guide** | Nandavardhan | Not Started | 🟡 MEDIUM | 02-Apr |
| A10 | **Record demo video** | Nandavardhan+Soubhagya | Not Started | 🟡 MEDIUM | 05-Apr |

---

## 6. GIT COMMITS - RECENT FIXES (Session 27-Mar)

| Commit Hash | Date | Message | Files Changed | Status |
|-------------|------|---------|----------------|--------|
| 034e2d4 | 27-Mar | Fix: Add missing currentTestCase state to Reports.tsx | Reports.tsx | ✅ |
| 676518c | 27-Mar | Fix: Use .value for TestExecutionStatus enum (uppercase→lowercase) | tests.py, test_tasks.py | ✅ |
| 0df4d30 | 27-Mar | Fix: Update TestResult model default to use .value | test_case.py | ✅ |
| e2ac2d0 | 27-Mar | Fix: Change status column from SQLEnum to String type | test_case.py | ✅ |
| 4e738f6 | 27-Mar | Fix: Auto-save test case to database before execution | tests.py | ✅ |

---

## 7. ESTIMATED TIMELINE

```
Phase 1-2: ✅ COMPLETE (100%)           [Nov 2025 - Feb 2026]
Phase 3: ✅ COMPLETE (95%)             [Feb - 27-Mar-2026]
Phase 4: 🔨 IN PROGRESS (60%)          [27-Mar - 02-Apr-2026]
Phase 5: ⏳ PLANNED (0%)               [02-Apr - 05-Apr-2026]
Phase 6: ⏳ PLANNED (0%)               [05-Apr onwards]

TARGET PoC DEMO: 05-Apr-2026 (8 days remaining)
```

---

## 8. SUCCESS CRITERIA FOR PoC

- ✅ Generate 10 security test cases from threat model
- ✅ Display test cases in UI with details
- ✅ Collect required variables (e.g., base_url)
- ✅ Execute at least ONE test case end-to-end (curl command)
- ✅ Capture execution output and display results
- ✅ Show PASS/FAIL status clearly
- ✅ Store results in database for persistence
- ✅ Explain architecture and workflow to stakeholders

---

**Last Updated**: 27-Mar-2026  
**Next Review**: 28-Mar-2026
