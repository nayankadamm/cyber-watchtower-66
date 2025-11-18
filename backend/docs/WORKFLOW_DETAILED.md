?# 🔄 Detailed Application Workflow - Cyber Watchtower

**Complete flow from scan submission to result display**

---

## 📋 Table of Contents
1. [High-Level Overview](#high-level-overview)
2. [Step-by-Step Flow](#step-by-step-flow)
3. [SQLMap Example (Complete)](#sqlmap-example-complete)
4. [Data Flow Diagram](#data-flow-diagram)
5. [Docker Container Lifecycle](#docker-container-lifecycle)
6. [Result Storage Strategy](#result-storage-strategy)
7. [Real-Time Updates](#real-time-updates)
8. [Error Handling](#error-handling)

---

## 🎯 High-Level Overview

```
User submits URL → Backend validates → Creates scan in DB → 
Queues Celery task → Celery worker picks up → Launches Docker container → 
Tool runs inside container → Captures output → Parses results → 
Stores in database → Saves raw files → Updates frontend → 
Sends notification → Cleanup container
```

---

## 📊 Step-by-Step Flow

### **Phase 1: Scan Submission (Frontend → Backend)**

```
┌─────────────────────────────────────────────────────────────┐
│ USER ACTION                                                  │
│ User enters: https://example.com/login?id=1                 │
│ Selects: SQLMap                                             │
│ Clicks: "Start Scan"                                        │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ FRONTEND (React)                                             │
│ POST /api/v1/scans/                                         │
│ {                                                           │
│   "target_url": "https://example.com/login?id=1",          │
│   "scan_type": "full",                                     │
│   "tool": "sqlmap",                                        │
│   "options": {                                             │
│     "level": 3,                                            │
│     "risk": 2,                                             │
│     "threads": 5                                           │
│   }                                                         │
│ }                                                           │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ BACKEND API (FastAPI)                                        │
│ Endpoint: POST /api/v1/scans/                              │
│                                                             │
│ 1. Authenticate user (JWT token validation)                │
│ 2. Validate input:                                         │
│    ✓ URL format valid                                      │
│    ✓ Not internal IP (127.0.0.1, 192.168.x.x)            │
│    ✓ User has permission                                   │
│    ✓ Not rate limited                                      │
│ 3. Create scan record in PostgreSQL:                       │
│    {                                                        │
│      id: "uuid-123",                                       │
│      user_id: "user-456",                                  │
│      target_url: "https://example.com/login?id=1",        │
│      scan_type: "full",                                    │
│      status: "pending",                                    │
│      progress: 0,                                          │
│      created_at: "2025-11-12T10:30:00Z"                   │
│    }                                                        │
│ 4. Queue Celery task                                       │
│ 5. Return response to frontend:                            │
│    {                                                        │
│      "scan_id": "uuid-123",                               │
│      "status": "pending",                                  │
│      "message": "Scan queued successfully"                 │
│    }                                                        │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 2: Task Queue (Backend → Celery)**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY TASK QUEUE (Redis)                                   │
│                                                             │
│ Task added to Redis queue:                                  │
│ {                                                           │
│   "task_id": "celery-task-789",                           │
│   "task_name": "scan.execute_sqlmap",                     │
│   "args": ["uuid-123"],                                    │
│   "kwargs": {                                              │
│     "target_url": "https://example.com/login?id=1",       │
│     "options": {"level": 3, "risk": 2, "threads": 5}     │
│   },                                                        │
│   "priority": "high",                                      │
│   "eta": null                                              │
│ }                                                           │
│                                                             │
│ Queue: [Task-789, Task-790, Task-791...]                   │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER                                               │
│                                                             │
│ Worker picks up task from queue:                            │
│ [INFO] Received task: scan.execute_sqlmap[uuid-123]       │
│                                                             │
│ 1. Update database:                                        │
│    UPDATE scans SET status='running', started_at=NOW()     │
│    WHERE id='uuid-123'                                     │
│                                                             │
│ 2. Broadcast WebSocket message:                            │
│    ws://frontend → {                                        │
│      "scan_id": "uuid-123",                               │
│      "status": "running",                                  │
│      "progress": 5                                         │
│    }                                                        │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 3: Docker Container Launch**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Docker Operations                           │
│                                                             │
│ 1. Prepare container environment:                           │
│    - Create unique container name: "sqlmap_uuid-123"       │
│    - Setup shared volume: /app/scans/uuid-123             │
│    - Configure network: cyberwatchtower_network            │
│                                                             │
│ 2. Build Docker run command:                               │
│    docker run -d \                                         │
│      --name sqlmap_uuid-123 \                             │
│      --network cyberwatchtower_network \                   │
│      --cpus="2.0" \                                        │
│      --memory="2g" \                                       │
│      -v /app/scans/uuid-123:/output \                     │
│      -e TARGET_URL="https://example.com/login?id=1" \     │
│      -e SCAN_ID="uuid-123" \                              │
│      sqlmap-tool:latest \                                  │
│      python sqlmap.py \                                    │
│        -u "https://example.com/login?id=1" \              │
│        --level=3 \                                         │
│        --risk=2 \                                          │
│        --threads=5 \                                       │
│        --batch \                                           │
│        --output-dir=/output \                              │
│        -o /output/sqlmap_results.json                      │
│                                                             │
│ 3. Start container:                                        │
│    container_id = docker_client.start("sqlmap_uuid-123")  │
│                                                             │
│ 4. Store container info in database:                       │
│    INSERT INTO scan_tools (                                │
│      scan_id, tool_name, container_id, status             │
│    ) VALUES (                                              │
│      'uuid-123', 'sqlmap', 'abc123xyz', 'running'        │
│    )                                                        │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ DOCKER CONTAINER (sqlmap_uuid-123)                         │
│                                                             │
│ Container starts with:                                      │
│ - Base Image: python:3.11-slim                             │
│ - SQLMap installed: /usr/share/sqlmap/                    │
│ - Working directory: /app                                  │
│ - Output volume mounted: /output                           │
│                                                             │
│ Executing: sqlmap.py -u "..." --level=3 --risk=2          │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 4: Tool Execution Inside Container**

```
┌─────────────────────────────────────────────────────────────┐
│ INSIDE DOCKER CONTAINER                                     │
│ Container: sqlmap_uuid-123                                  │
│                                                             │
│ [10:31:05] [INFO] testing connection to target URL         │
│ [10:31:06] [INFO] testing if URL is stable                │
│ [10:31:10] [INFO] target URL content is stable            │
│ [10:31:10] [INFO] testing if GET parameter 'id' is dynamic │
│ [10:31:11] [INFO] GET parameter 'id' appears to be dynamic │
│ [10:31:12] [INFO] heuristic (basic) test shows that       │
│            GET parameter 'id' might be injectable (XSS)    │
│ [10:31:15] [INFO] testing for SQL injection on GET 'id'   │
│ [10:31:20] [INFO] GET parameter 'id' is vulnerable!       │
│ [10:31:20] [INFO] GET parameter 'id' is SQLi injectable   │
│                                                             │
│ Progress: ████████████░░░░░░░░ 65%                        │
│                                                             │
│ Writing results to: /output/sqlmap_results.json            │
│ Writing logs to: /output/sqlmap.log                        │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 5: Progress Monitoring**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Monitoring Loop                            │
│                                                             │
│ while container.is_running():                              │
│     # Read container logs                                  │
│     logs = container.logs(tail=100)                        │
│                                                             │
│     # Parse progress from logs                             │
│     progress = extract_progress(logs)  # Returns 0-100     │
│                                                             │
│     # Update database                                      │
│     UPDATE scans                                           │
│     SET progress = progress                                │
│     WHERE id = 'uuid-123'                                  │
│                                                             │
│     # Send WebSocket update                                │
│     websocket.broadcast({                                  │
│         "scan_id": "uuid-123",                            │
│         "status": "running",                               │
│         "progress": progress,                              │
│         "current_step": "Testing SQL injection on GET 'id'"│
│     })                                                     │
│                                                             │
│     # Wait before next check                              │
│     sleep(2)                                               │
│                                                             │
│ # Container finished                                       │
│ exit_code = container.exit_code                            │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 6: Result Extraction**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Extract Results                            │
│                                                             │
│ 1. Container stopped, check exit code:                     │
│    exit_code = 0  ✓ (Success)                             │
│                                                             │
│ 2. Read files from shared volume:                          │
│    /app/scans/uuid-123/                                    │
│    ├── sqlmap_results.json    (Structured output)         │
│    ├── sqlmap.log              (Full logs)                │
│    └── sqlmap_raw.txt          (Raw output)               │
│                                                             │
│ 3. Load JSON results:                                      │
│    {                                                        │
│      "target": {                                           │
│        "url": "https://example.com/login?id=1",           │
│        "method": "GET",                                    │
│        "parameters": ["id"]                                │
│      },                                                     │
│      "vulnerabilities": [                                  │
│        {                                                    │
│          "parameter": "id",                                │
│          "type": "SQL Injection",                          │
│          "technique": "Boolean-based blind",               │
│          "payload": "id=1' AND '1'='1",                   │
│          "dbms": "MySQL >= 5.0",                          │
│          "severity": "High",                               │
│          "evidence": {                                     │
│            "request": "GET /login?id=1' AND ...",         │
│            "response": "HTTP 200 OK ...",                  │
│            "time_difference": "2.5s"                       │
│          }                                                  │
│        },                                                   │
│        {                                                    │
│          "parameter": "id",                                │
│          "type": "SQL Injection",                          │
│          "technique": "Time-based blind",                  │
│          "payload": "id=1' AND SLEEP(5)--",               │
│          "dbms": "MySQL",                                  │
│          "severity": "High"                                │
│        }                                                    │
│      ],                                                     │
│      "summary": {                                          │
│        "total_injections": 2,                              │
│        "injectable_parameters": ["id"],                    │
│        "databases_found": ["application_db"],              │
│        "tables_enumerated": 0                              │
│      }                                                      │
│    }                                                        │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 7: Result Parsing & Storage**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Parse & Store Results                      │
│                                                             │
│ 1. Parse vulnerabilities from JSON:                         │
│    for vuln in results['vulnerabilities']:                 │
│        parsed_vuln = {                                      │
│            'scan_id': 'uuid-123',                          │
│            'title': f"SQL Injection in parameter {vuln.parameter}",│
│            'description': format_description(vuln),         │
│            'severity': map_severity(vuln.severity),        │
│            'cvss_score': calculate_cvss(vuln),             │
│            'cwe_id': 'CWE-89',  # SQL Injection             │
│            'affected_url': results['target']['url'],       │
│            'affected_parameter': vuln['parameter'],        │
│            'evidence': vuln['evidence'],                   │
│            'tool_name': 'sqlmap',                          │
│            'status': 'open',                                │
│            'remediation_advice': get_remediation('CWE-89') │
│        }                                                    │
│                                                             │
│ 2. Store in PostgreSQL:                                    │
│    INSERT INTO vulnerabilities (                            │
│        scan_id, title, description, severity,              │
│        cvss_score, cwe_id, affected_url,                   │
│        affected_parameter, evidence, tool_name,            │
│        status, remediation_advice, created_at              │
│    ) VALUES (...)                                          │
│                                                             │
│    Result: 2 vulnerabilities inserted                      │
│    - vuln-id-001: SQL Injection (Boolean-based)           │
│    - vuln-id-002: SQL Injection (Time-based)              │
│                                                             │
│ 3. Store raw output files:                                 │
│    - Copy to permanent storage: /app/storage/scans/        │
│    - Structure:                                            │
│      /app/storage/                                         │
│      └── scans/                                            │
│          └── 2025/                                         │
│              └── 11/                                       │
│                  └── 12/                                   │
│                      └── uuid-123/                         │
│                          ├── sqlmap_results.json           │
│                          ├── sqlmap.log                    │
│                          └── sqlmap_raw.txt                │
│                                                             │
│ 4. Update scan_tools table:                                │
│    UPDATE scan_tools                                       │
│    SET status='completed',                                 │
│        completed_at=NOW(),                                 │
│        raw_output=<log_content>,                           │
│        parsed_output=<json_results>                        │
│    WHERE scan_id='uuid-123' AND tool_name='sqlmap'       │
│                                                             │
│ 5. Update scan status:                                     │
│    UPDATE scans                                            │
│    SET status='completed',                                 │
│        progress=100,                                       │
│        completed_at=NOW()                                  │
│    WHERE id='uuid-123'                                     │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 8: Frontend Update & Notification**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Notifications                              │
│                                                             │
│ 1. Send WebSocket update to frontend:                      │
│    websocket.send_to_user(user_id, {                       │
│        "type": "scan_completed",                           │
│        "scan_id": "uuid-123",                              │
│        "status": "completed",                               │
│        "progress": 100,                                     │
│        "vulnerabilities_found": 2,                         │
│        "severity_breakdown": {                             │
│            "critical": 0,                                  │
│            "high": 2,                                      │
│            "medium": 0,                                    │
│            "low": 0                                        │
│        }                                                    │
│    })                                                       │
│                                                             │
│ 2. Send email notification (async):                        │
│    celery.send_task('notifications.send_email', [          │
│        user_email,                                         │
│        "Scan Completed - 2 Vulnerabilities Found",        │
│        email_template                                      │
│    ])                                                       │
│                                                             │
│ 3. Trigger report generation (optional):                   │
│    celery.send_task('reports.generate_pdf', [              │
│        'uuid-123',                                         │
│        'comprehensive'                                     │
│    ])                                                       │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ FRONTEND (React) - Real-time Update                        │
│                                                             │
│ WebSocket receives message:                                 │
│ {                                                           │
│     "type": "scan_completed",                              │
│     "scan_id": "uuid-123",                                 │
│     "vulnerabilities_found": 2                             │
│ }                                                           │
│                                                             │
│ React component updates:                                    │
│ 1. Update progress bar to 100%                             │
│ 2. Change status badge to "Completed" (green)             │
│ 3. Show notification: "Scan completed! 2 vulnerabilities" │
│ 4. Fetch full scan details:                                │
│    GET /api/v1/scans/uuid-123                             │
│ 5. Fetch vulnerabilities:                                  │
│    GET /api/v1/scans/uuid-123/vulnerabilities             │
│ 6. Update dashboard charts                                 │
│ 7. Enable "View Report" button                             │
└─────────────────────────────────────────────────────────────┘
```

---

### **Phase 9: Container Cleanup**

```
┌─────────────────────────────────────────────────────────────┐
│ CELERY WORKER - Cleanup                                     │
│                                                             │
│ 1. Stop container:                                          │
│    docker stop sqlmap_uuid-123                             │
│                                                             │
│ 2. Remove container:                                        │
│    docker rm sqlmap_uuid-123                               │
│                                                             │
│ 3. Clean temp files (keep results):                        │
│    rm -rf /tmp/scan_uuid-123/*                             │
│                                                             │
│ 4. Update cleanup logs:                                    │
│    [INFO] Container sqlmap_uuid-123 removed                │
│    [INFO] Temporary files cleaned                          │
│    [INFO] Results preserved in /app/storage/               │
│                                                             │
│ 5. Release resources:                                       │
│    - Free allocated memory                                 │
│    - Close file handles                                    │
│    - Update resource metrics                               │
│                                                             │
│ Task completed successfully! ✓                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 🎬 SQLMap Example (Complete Flow)

### **Complete Timeline**

```
Time     | Action                                    | Component
---------|-------------------------------------------|-------------
10:30:00 | User submits URL                         | Frontend
10:30:01 | API validates and creates scan           | FastAPI
10:30:01 | Task queued in Redis                     | Celery
10:30:02 | Worker picks up task                     | Celery Worker
10:30:03 | Docker container launched                | Docker
10:30:05 | SQLMap starts scanning                   | Container
10:30:10 | Progress: 10% - Testing connection       | Container
10:32:00 | Progress: 35% - Testing parameters       | Container
10:35:00 | Progress: 65% - SQL injection found      | Container
10:38:00 | Progress: 90% - Enumeration complete     | Container
10:40:00 | Progress: 100% - Scan finished           | Container
10:40:01 | Results extracted from container         | Celery Worker
10:40:02 | Results parsed and stored in DB          | Celery Worker
10:40:03 | Raw files moved to storage               | Celery Worker
10:40:04 | WebSocket notification sent              | Celery Worker
10:40:05 | Container cleaned up                     | Celery Worker
10:40:06 | Frontend updated with results            | Frontend
10:40:07 | Email notification sent                  | Email Service
```

---

## 📂 Data Flow Diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                         DATA STORAGE                              │
└──────────────────────────────────────────────────────────────────┘

1. DATABASE (PostgreSQL):
   ┌─────────────────────────────────────────────────────┐
   │ scans table                                          │
   │ ┌─────────────────────────────────────────────────┐ │
   │ │ id: uuid-123                                    │ │
   │ │ user_id: user-456                               │ │
   │ │ target_url: https://example.com/login?id=1      │ │
   │ │ status: completed                                │ │
   │ │ progress: 100                                    │ │
   │ │ started_at: 2025-11-12 10:30:03                │ │
   │ │ completed_at: 2025-11-12 10:40:00              │ │
   │ └─────────────────────────────────────────────────┘ │
   └─────────────────────────────────────────────────────┘

   ┌─────────────────────────────────────────────────────┐
   │ vulnerabilities table                                │
   │ ┌─────────────────────────────────────────────────┐ │
   │ │ id: vuln-001                                    │ │
   │ │ scan_id: uuid-123                               │ │
   │ │ title: SQL Injection in parameter 'id'          │ │
   │ │ severity: high                                   │ │
   │ │ cvss_score: 8.5                                 │ │
   │ │ cwe_id: CWE-89                                  │ │
   │ │ affected_url: https://example.com/login?id=1    │ │
   │ │ affected_parameter: id                          │ │
   │ │ tool_name: sqlmap                               │ │
   │ │ status: open                                     │ │
   │ │ evidence: {...}                                  │ │
   │ └─────────────────────────────────────────────────┘ │
   │                                                      │
   │ ┌─────────────────────────────────────────────────┐ │
   │ │ id: vuln-002                                    │ │
   │ │ scan_id: uuid-123                               │ │
   │ │ title: SQL Injection (Time-based)               │ │
   │ │ severity: high                                   │ │
   │ │ ... (similar structure)                          │ │
   │ └─────────────────────────────────────────────────┘ │
   └─────────────────────────────────────────────────────┘

   ┌─────────────────────────────────────────────────────┐
   │ scan_tools table                                     │
   │ ┌─────────────────────────────────────────────────┐ │
   │ │ scan_id: uuid-123                               │ │
   │ │ tool_name: sqlmap                               │ │
   │ │ container_id: abc123xyz                         │ │
   │ │ status: completed                                │ │
   │ │ raw_output: <full log text>                     │ │
   │ │ parsed_output: {...json...}                     │ │
   │ └─────────────────────────────────────────────────┘ │
   └─────────────────────────────────────────────────────┘

2. FILE STORAGE (Disk):
   /app/storage/scans/2025/11/12/uuid-123/
   ├── sqlmap_results.json      (Parsed structured data)
   ├── sqlmap.log                (Full execution logs)
   ├── sqlmap_raw.txt            (Raw tool output)
   └── metadata.json             (Scan metadata)

3. REDIS (Cache & Queue):
   - Celery task queue
   - Real-time progress cache
   - User session cache
   - Rate limiting counters
```

---

## 🐳 Docker Container Lifecycle

### **Container States**

```
┌─────────────┐
│   CREATED   │ ← Container created but not started
└──────┬──────┘
       │ docker start
       ▼
┌─────────────┐
│   RUNNING   │ ← SQLMap actively scanning
└──────┬──────┘
       │ scan completes
       ▼
┌─────────────┐
│   EXITED    │ ← Container stopped, results available
└──────┬──────┘
       │ docker rm
       ▼
┌─────────────┐
│   REMOVED   │ ← Container deleted, files preserved
└─────────────┘
```

### **Container Configuration**

```dockerfile
# Dockerfile.sqlmap
FROM python:3.11-slim

# Install SQLMap
RUN apt-get update && \
    apt-get install -y git && \
    git clone --depth 1 https://github.com/sqlmapproject/sqlmap.git /opt/sqlmap

# Create output directory
RUN mkdir -p /output

# Set working directory
WORKDIR /opt/sqlmap

# Default command (overridden at runtime)
CMD ["python", "sqlmap.py", "--help"]
```

### **Runtime Container Setup**

```python
# In Celery worker
import docker

client = docker.from_env()

# Container configuration
container_config = {
    'name': f'sqlmap_{scan_id}',
    'image': 'sqlmap-tool:latest',
    'command': [
        'python', 'sqlmap.py',
        '-u', target_url,
        '--level', '3',
        '--risk', '2',
        '--batch',
        '--output-dir', '/output',
        '-o', '/output/results.json'
    ],
    'volumes': {
        f'/app/scans/{scan_id}': {'bind': '/output', 'mode': 'rw'}
    },
    'network': 'cyberwatchtower_network',
    'detach': True,
    'mem_limit': '2g',
    'cpu_period': 100000,
    'cpu_quota': 200000,  # 2 CPUs
    'environment': {
        'SCAN_ID': scan_id,
        'TARGET_URL': target_url
    }
}

# Start container
container = client.containers.run(**container_config)

# Monitor container
for log in container.logs(stream=True):
    process_log_line(log)
    update_progress(scan_id, extract_progress(log))

# Wait for completion
exit_code = container.wait()

# Extract results
if exit_code['StatusCode'] == 0:
    extract_and_parse_results(scan_id)
else:
    handle_scan_failure(scan_id, container.logs())

# Cleanup
container.stop()
container.remove()
```

---

## 💾 Result Storage Strategy

### **Three-Tier Storage**

```
┌──────────────────────────────────────────────────────────┐
│ TIER 1: DATABASE (PostgreSQL)                            │
│ - Structured vulnerability data                          │
│ - Quick queries and filtering                            │
│ - Relationships between entities                         │
│ - Indexed for fast search                                │
│ Storage: ~1KB per vulnerability                          │
└──────────────────────────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────┐
│ TIER 2: FILE STORAGE (Local/S3/MinIO)                   │
│ - Raw tool outputs (JSON, XML, text)                    │
│ - Full execution logs                                    │
│ - Evidence files (screenshots, packets)                  │
│ - Long-term archival                                     │
│ Storage: ~100KB - 10MB per scan                         │
└──────────────────────────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────┐
│ TIER 3: CACHE (Redis)                                    │
│ - Recent scan results (hot cache)                        │
│ - Progress updates                                        │
│ - Quick access for dashboard                             │
│ - TTL: 1 hour                                            │
│ Storage: ~10KB per cached scan                           │
└──────────────────────────────────────────────────────────┘
```

### **Storage Organization**

```
/app/storage/
├── scans/                          # Scan results
│   └── {year}/                     # 2025
│       └── {month}/                # 11
│           └── {day}/              # 12
│               └── {scan_id}/      # uuid-123
│                   ├── sqlmap_results.json
│                   ├── sqlmap.log
│                   ├── sqlmap_raw.txt
│                   ├── metadata.json
│                   └── evidence/
│                       ├── request_1.txt
│                       └── response_1.txt
│
├── reports/                        # Generated reports
│   └── {year}/
│       └── {month}/
│           └── {report_id}.pdf
│
└── temp/                          # Temporary files
    └── {scan_id}/                 # Auto-cleanup after 24h
        └── ...
```

---

## 🔄 Real-Time Updates

### **WebSocket Flow**

```
┌──────────────┐                    ┌──────────────┐
│   Frontend   │◄───WebSocket──────►│   Backend    │
│   (React)    │                    │   (FastAPI)  │
└──────────────┘                    └──────┬───────┘
                                            │
                                            │
                                    ┌───────▼───────┐
                                    │ Celery Worker │
                                    └───────────────┘

Timeline of WebSocket messages:

1. Connection:
   Frontend → Backend: { "action": "subscribe", "scan_id": "uuid-123" }
   Backend → Frontend: { "status": "subscribed", "scan_id": "uuid-123" }

2. Progress Updates (every 2 seconds):
   Worker → Backend → Frontend:
   {
     "type": "progress",
     "scan_id": "uuid-123",
     "progress": 15,
     "status": "running",
     "current_step": "Testing connection to target"
   }

3. Milestone Updates:
   {
     "type": "milestone",
     "scan_id": "uuid-123",
     "message": "SQL Injection vulnerability found in parameter 'id'"
   }

4. Completion:
   {
     "type": "scan_completed",
     "scan_id": "uuid-123",
     "status": "completed",
     "vulnerabilities_found": 2,
     "severity_breakdown": {...}
   }

5. Error (if any):
   {
     "type": "error",
     "scan_id": "uuid-123",
     "error": "Container crashed",
     "message": "Scan failed due to network timeout"
   }
```

### **Frontend Component Example**

```typescript
// React component using WebSocket
const ScanProgress = ({ scanId }) => {
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState('pending');
  const ws = useRef(null);

  useEffect(() => {
    // Connect to WebSocket
    ws.current = new WebSocket(`ws://backend:8000/ws/scans/${scanId}`);
    
    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'progress') {
        setProgress(data.progress);
        setStatus(data.status);
      } else if (data.type === 'scan_completed') {
        setProgress(100);
        setStatus('completed');
        // Fetch full results
        fetchScanResults(scanId);
      }
    };

    return () => ws.current.close();
  }, [scanId]);

  return (
    <div>
      <ProgressBar value={progress} />
      <StatusBadge status={status} />
    </div>
  );
};
```

---

## ⚠️ Error Handling

### **Error Scenarios**

```
┌──────────────────────────────────────────────────────────────┐
│ Error Scenario 1: Container Failed to Start                  │
├──────────────────────────────────────────────────────────────┤
│ Detection: Docker API returns error                          │
│ Action:                                                       │
│   1. Log error details                                       │
│   2. Update scan status to 'failed'                          │
│   3. Send notification to user                               │
│   4. Retry up to 3 times (exponential backoff)              │
│   5. If all retries fail, mark as permanently failed         │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Error Scenario 2: Tool Execution Timeout                     │
├──────────────────────────────────────────────────────────────┤
│ Detection: Container running > 1 hour                        │
│ Action:                                                       │
│   1. Send warning at 50 minutes                              │
│   2. Force stop container at 60 minutes                      │
│   3. Extract partial results if available                    │
│   4. Update scan status to 'timeout'                         │
│   5. Save whatever results were obtained                     │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Error Scenario 3: Invalid Target URL                         │
├──────────────────────────────────────────────────────────────┤
│ Detection: Tool returns "target unreachable"                 │
│ Action:                                                       │
│   1. Stop scan immediately                                   │
│   2. Update status to 'failed'                               │
│   3. Store error message                                     │
│   4. Notify user with specific error                         │
│   5. No retry (user needs to fix URL)                        │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Error Scenario 4: Result Parsing Failed                      │
├──────────────────────────────────────────────────────────────┤
│ Detection: JSON parse error on tool output                   │
│ Action:                                                       │
│   1. Log parsing error                                       │
│   2. Store raw output as-is                                  │
│   3. Mark scan as 'completed_with_errors'                    │
│   4. Notify admin for investigation                          │
│   5. Allow manual review of raw output                       │
└──────────────────────────────────────────────────────────────┘
```

### **Error Response Format**

```json
{
  "error": {
    "code": "SCAN_FAILED",
    "message": "Container failed to start",
    "details": {
      "scan_id": "uuid-123",
      "tool": "sqlmap",
      "reason": "Docker image not found",
      "timestamp": "2025-11-12T10:30:00Z"
    },
    "retry_possible": true,
    "support_id": "error-789"
  }
}
```

---

## 🎯 Summary

### **Key Points**

1. **User submits URL** → Backend validates and queues task
2. **Celery worker** → Picks up task and launches Docker container
3. **Tool runs** → SQLMap scans target inside isolated container
4. **Real-time progress** → WebSocket updates sent to frontend every 2 seconds
5. **Results extracted** → JSON parsed from container output
6. **Storage** → Database (structured) + Files (raw) + Cache (hot data)
7. **Frontend updates** → Dashboard shows vulnerabilities in real-time
8. **Cleanup** → Container removed, temp files deleted, results preserved

### **Benefits of This Architecture**

✅ **Isolation** - Each scan in separate container (security)
✅ **Scalability** - Multiple scans run in parallel
✅ **Reliability** - Failures don't affect other scans
✅ **Monitoring** - Real-time progress and logging
✅ **Storage** - Multi-tier for optimal performance
✅ **Recovery** - Retry mechanism and error handling
✅ **Cleanup** - Automatic resource management

---

**Last Updated:** November 12, 2025
**Version:** 1.0.0
