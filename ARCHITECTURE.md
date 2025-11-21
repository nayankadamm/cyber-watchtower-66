# 🏗️ Cyber Watchtower - Application Architecture

**Version:** 1.0.0  
**Last Updated:** November 19, 2025  
**Status:** Active Development (Phase 8.5)

---

## 📋 Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Component Details](#component-details)
4. [Data Flow](#data-flow)
5. [Database Schema](#database-schema)
6. [External Dependencies](#external-dependencies)
7. [Security Architecture](#security-architecture)
8. [Deployment Architecture](#deployment-architecture)
9. [Best Practices & Improvements](#best-practices--improvements)

---

## 1. System Overview

### What is Cyber Watchtower?

**Cyber Watchtower** is an automated penetration testing and vulnerability management platform. It helps security teams scan websites and applications for security vulnerabilities using industry-standard tools.

### Core Purpose
- **Automate Security Scanning**: Run Nmap, SQLMap, Nikto, and other security tools automatically
- **Track Vulnerabilities**: Store and categorize security issues by severity (critical, high, medium, low, info)
- **Generate Reports**: Create detailed security assessment reports
- **Monitor Progress**: Track scan status in real-time with live updates

### Key Features
- ✅ **Multi-Tool Support**: Nmap (network scanning), SQLMap (SQL injection), Nikto (web vulnerabilities), ZAP
- ✅ **Asynchronous Processing**: Scans run in background without blocking API
- ✅ **Real-time Updates**: Live progress tracking with WebSocket-ready architecture
- ✅ **User Management**: JWT-based authentication with secure password hashing
- ✅ **Containerized Scans**: Each scan runs in isolated Docker container for safety
- ✅ **Normalized Database**: Separate tables for vulnerabilities and scanner-specific metrics
- ✅ **RESTful API**: Clean API design following REST principles
- ✅ **Modern Frontend**: React + TypeScript with shadcn/ui components

---

## 2. Architecture Diagram

### High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         USER INTERACTION LAYER                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │                    React Frontend (Port 5173)                    │  │
│  │                                                                   │  │
│  │  • Pages: Dashboard, Scans, Reports, Settings                    │  │
│  │  • Auth: Login, Register                                         │  │
│  │  • UI: shadcn/ui components + Tailwind CSS                       │  │
│  │  • State: TanStack Query (React Query)                           │  │
│  │  • Routing: React Router v6                                      │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                              │                                          │
│                              │ HTTP/HTTPS (REST API)                    │
│                              │ JWT Bearer Token                         │
│                              ▼                                          │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                        APPLICATION LAYER                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │              FastAPI Backend (Port 8000)                         │  │
│  │                                                                   │  │
│  │  API Endpoints:                                                  │  │
│  │  ┌───────────────────────────────────────────────────────────┐  │  │
│  │  │ /api/v1/auth/register        (POST)                       │  │  │
│  │  │ /api/v1/auth/login           (POST)                       │  │  │
│  │  │ /api/v1/users/me             (GET)                        │  │  │
│  │  │ /api/v1/scans                (GET, POST)                  │  │  │
│  │  │ /api/v1/scans/{id}           (GET, DELETE)                │  │  │
│  │  └───────────────────────────────────────────────────────────┘  │  │
│  │                                                                   │  │
│  │  Core Modules:                                                   │  │
│  │  • Authentication (JWT + bcrypt)                                 │  │
│  │  • Scan Management (CRUD operations)                             │  │
│  │  • User Management                                               │  │
│  │  • API Validation (Pydantic schemas)                             │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                              │                                          │
│                              │                                          │
│         ┌────────────────────┼────────────────────┐                    │
│         │                    │                    │                    │
│         ▼                    ▼                    ▼                    │
│  ┌─────────────┐      ┌─────────────┐     ┌─────────────┐            │
│  │  Security   │      │   Celery    │     │   Docker    │            │
│  │   Module    │      │   Tasks     │     │   Service   │            │
│  │             │      │             │     │             │            │
│  │ • JWT Auth  │      │ • Async     │     │ • Container │            │
│  │ • Password  │      │   Scans     │     │   Management│            │
│  │   Hashing   │      │ • Progress  │     │ • Volume    │            │
│  │ • Token     │      │   Tracking  │     │   Mounting  │            │
│  │   Verify    │      │ • Result    │     │ • Scanner   │            │
│  │             │      │   Parsing   │     │   Images    │            │
│  └─────────────┘      └─────────────┘     └─────────────┘            │
│                              │                    │                    │
└──────────────────────────────┼────────────────────┼────────────────────┘
                               │                    │
                               ▼                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      TASK QUEUE & ORCHESTRATION                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │              Celery Worker (Background Service)                  │  │
│  │                                                                   │  │
│  │  Task Queues:                                                    │  │
│  │  • scans       → Security scan execution                         │  │
│  │  • reports     → Report generation (future)                      │  │
│  │  • notifications → Email/Slack alerts (future)                   │  │
│  │                                                                   │  │
│  │  Workflow:                                                       │  │
│  │  1. Receive scan task from Redis queue                           │  │
│  │  2. Update scan status: PENDING → RUNNING                        │  │
│  │  3. Launch Docker container with scanner                         │  │
│  │  4. Monitor progress (poll results file)                         │  │
│  │  5. Parse JSON results                                           │  │
│  │  6. Save to normalized database tables                           │  │
│  │  7. Update scan status: RUNNING → COMPLETED                      │  │
│  │  8. Clean up container                                           │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                              │                                          │
│                              │ Message Broker                           │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │              Redis (Port 6379)                                   │  │
│  │                                                                   │  │
│  │  • Task Queue (Celery broker)                                    │  │
│  │  • Result Backend (task status)                                  │  │
│  │  • Session Storage (future)                                      │  │
│  │  • Cache Layer (future)                                          │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                      CONTAINER ORCHESTRATION                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │                    Docker Containers                             │  │
│  │                                                                   │  │
│  │  Scanner Images:                                                 │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │  │
│  │  │    Nmap      │  │   SQLMap     │  │    Nikto     │          │  │
│  │  │   Scanner    │  │   Scanner    │  │   Scanner    │          │  │
│  │  │              │  │              │  │              │          │  │
│  │  │ • Port Scan  │  │ • SQL Inject │  │ • Web Vuln   │          │  │
│  │  │ • Service    │  │ • DB Test    │  │ • Config     │          │  │
│  │  │   Detection  │  │ • Exploit    │  │   Check      │          │  │
│  │  │ • OS Detect  │  │   Test       │  │              │          │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘          │  │
│  │                                                                   │  │
│  │  Container Features:                                             │  │
│  │  • Isolated execution environment                                │  │
│  │  • Auto-remove after completion                                  │  │
│  │  • Volume mount: /tmp/scan_output/{scan_id}/                     │  │
│  │  • Named: scan_{scan_id}                                         │  │
│  │  • Result files: {scan_id}_results.json                          │  │
│  │  • Progress files: {scan_id}_progress.json                       │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                         DATA PERSISTENCE LAYER                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │         PostgreSQL Database (Port 5432)                          │  │
│  │                                                                   │  │
│  │  Tables:                                                         │  │
│  │  ┌──────────────────────────────────────────────────────────┐   │  │
│  │  │ users                                                     │   │  │
│  │  │ • id, email, hashed_password, created_at                 │   │  │
│  │  └──────────────────────────────────────────────────────────┘   │  │
│  │                          │                                       │  │
│  │                          │ One-to-Many                           │  │
│  │                          ▼                                       │  │
│  │  ┌──────────────────────────────────────────────────────────┐   │  │
│  │  │ scans                                                     │   │  │
│  │  │ • id, user_id, target_url, scan_type                     │   │  │
│  │  │ • status, progress, container_id                         │   │  │
│  │  │ • result (JSON - backup), created_at, started_at         │   │  │
│  │  │ • completed_at                                           │   │  │
│  │  └──────────────────────────────────────────────────────────┘   │  │
│  │                          │                                       │  │
│  │         ┌────────────────┼────────────────┐                     │  │
│  │         │                │                │                     │  │
│  │         │ One-to-Many    │ One-to-One    │ One-to-One          │  │
│  │         ▼                ▼                ▼                     │  │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐           │  │
│  │  │vulnerabilities│ │nmap_results  │ │sqlmap_results│           │  │
│  │  │              │ │              │ │              │           │  │
│  │  │• scan_id     │ │• scan_id     │ │• scan_id     │           │  │
│  │  │• user_id     │ │• total_ports │ │• db_type     │           │  │
│  │  │• severity    │ │• open_ports  │ │• db_version  │           │  │
│  │  │• title       │ │• closed      │ │• injection   │           │  │
│  │  │• description │ │• filtered    │ │• parameters  │           │  │
│  │  │• port        │ │• host_status │ │• payloads    │           │  │
│  │  │• service     │ │• os_detection│ │              │           │  │
│  │  │• product     │ │              │ │              │           │  │
│  │  │• version     │ │              │ │              │           │  │
│  │  │• cve_id      │ │              │ │              │           │  │
│  │  │• recommend   │ │              │ │              │           │  │
│  │  └──────────────┘ └──────────────┘ └──────────────┘           │  │
│  │                                                                   │  │
│  │  Migration Tool: Alembic                                         │  │
│  │  ORM: SQLAlchemy 2.0                                             │  │
│  │  Connection Pool: 5 connections, max overflow 10                 │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### Simplified Data Flow Diagram

```
User → Frontend → API → [Auth Check] → Celery Task → Docker Container
                   ↓                         ↓              ↓
              PostgreSQL ← Parse Results ← JSON File ← Scanner Output
                   ↓
              [vulnerabilities table]
              [nmap_results table]
              [sqlmap_results table]
```

---

## 3. Component Details

### 3.1 Frontend (React + TypeScript)

**Technology Stack:**
- React 18.3.1
- TypeScript 5.x
- Vite 5.4.19 (build tool)
- TanStack Query v5 (data fetching)
- React Router v6 (routing)
- shadcn/ui (component library)
- Tailwind CSS (styling)
- Lucide React (icons)

**Pages:**
- **Dashboard** (`/`): Overview of scans, vulnerability summary, statistics
- **Scans** (`/scans`): List all scans, create new scans, view scan details
- **Reports** (`/reports`): Generate and download security reports
- **Settings** (`/settings`): User preferences, API keys
- **Login** (`/login`): User authentication
- **Register** (`/register`): New user registration

**Key Features:**
- Responsive design (mobile, tablet, desktop)
- Dark mode support
- Real-time scan status updates (polling)
- Form validation with Zod
- Toast notifications for user feedback
- Protected routes (redirect to login if not authenticated)

**API Integration:**
- Centralized API service (`src/lib/api.ts`)
- JWT token stored in localStorage
- Automatic token inclusion in API requests
- Error handling with user-friendly messages

---

### 3.2 Backend API (FastAPI)

**Technology Stack:**
- FastAPI 0.104.1
- Python 3.11+
- Uvicorn (ASGI server)
- SQLAlchemy 2.0 (ORM)
- Alembic (migrations)
- Pydantic v2 (validation)
- python-jose (JWT)
- passlib + bcrypt (password hashing)
- python-multipart (file uploads)

**Architecture Pattern:**
```
app/
├── main.py              # FastAPI application entry point
├── database.py          # Database connection & session management
├── models/              # SQLAlchemy ORM models
│   ├── user.py
│   ├── scan.py
│   ├── vulnerability.py
│   ├── nmap_result.py
│   └── sqlmap_result.py
├── schemas/             # Pydantic request/response models
│   ├── user.py
│   ├── scan.py
│   └── token.py
├── api/v1/endpoints/    # API route handlers
│   ├── auth.py          # Login, register
│   ├── users.py         # User management
│   └── scans.py         # Scan CRUD operations
├── core/                # Core utilities
│   ├── security.py      # JWT, password hashing
│   └── config.py        # Settings management
├── services/            # Business logic
│   └── docker_service.py # Docker container management
├── tasks/               # Celery background tasks
│   └── scan_tasks.py    # Async scan execution
└── celery_app.py        # Celery configuration
```

**Key Endpoints:**

| Method | Endpoint | Purpose | Auth Required |
|--------|----------|---------|---------------|
| POST | `/api/v1/auth/register` | Create new user | No |
| POST | `/api/v1/auth/login` | Login and get JWT token | No |
| GET | `/api/v1/users/me` | Get current user info | Yes |
| POST | `/api/v1/scans` | Create new scan | Yes |
| GET | `/api/v1/scans` | List all scans | Yes |
| GET | `/api/v1/scans/{id}` | Get scan details | Yes |
| DELETE | `/api/v1/scans/{id}` | Delete scan | Yes |

**Middleware:**
- CORS: Allows requests from frontend (localhost:5173)
- Exception handling: Catches and formats errors
- Request logging (future)
- Rate limiting (future)

---

### 3.3 Background Task Queue (Celery)

**Purpose:**
Run security scans asynchronously without blocking the API. When a user creates a scan, the API responds immediately with status "pending" while Celery handles the actual scan execution in the background.

**Configuration:**
- **Broker:** Redis (stores task messages)
- **Backend:** Redis (stores task results)
- **Worker:** Single process with 3 queues
- **Queues:**
  - `scans` - Security scan execution
  - `reports` - Report generation (future)
  - `notifications` - Email/Slack alerts (future)

**Task Execution Flow:**
```
1. API receives scan request
2. API creates scan record (status=PENDING)
3. API publishes task to Celery: execute_scan_task.delay(scan_id)
4. API returns response immediately (status=PENDING)
5. Celery worker picks up task from Redis queue
6. Worker updates scan status to RUNNING
7. Worker calls docker_service.run_scan()
8. Docker container starts and runs scanner
9. Worker polls for results file (/tmp/scan_output/{scan_id}/)
10. Worker reads JSON results
11. Worker parses results and saves to database:
    - Creates NmapResult record (scan metrics)
    - Creates Vulnerability records (findings)
12. Worker updates scan status to COMPLETED
13. Worker cleans up temporary files
```

**Error Handling:**
- Task failure → scan status = FAILED
- Timeout (5 minutes) → scan status = FAILED
- Database errors → rollback transaction
- Container errors → logged with details

**Monitoring:**
- Celery Flower (web UI) - Optional
- Logs: Worker outputs to console
- Task states: PENDING, STARTED, SUCCESS, FAILURE, RETRY

---

### 3.4 Docker Service

**Purpose:**
Manage Docker containers for security scanners. Each scan runs in an isolated container to prevent interference and ensure security.

**Scanner Images:**

| Scanner | Image | Status | Purpose |
|---------|-------|--------|---------|
| Nmap | `nmap-scanner:latest` | ✅ Active | Port scanning, service detection |
| SQLMap | `sqlmap:latest` | 🚧 Planned | SQL injection testing |
| Nikto | `nikto:latest` | 🚧 Planned | Web server vulnerabilities |
| ZAP | `zap:latest` | 🚧 Planned | Web application security |

**Container Configuration:**
- **Name:** `scan_{scan_id}` (e.g., scan_123)
- **Detach:** True (runs in background)
- **Remove:** True (auto-delete after completion)
- **Volumes:** Mount `/tmp/scan_output/{scan_id}/` to `/output` in container
- **Environment:**
  - `SCAN_ID` - Unique scan identifier
  - `TARGET_URL` - URL to scan
  - `SCAN_TYPE` - Scanner type (nmap, sqlmap, etc.)

**Output Files:**
- `{scan_id}_results.json` - Final scan results
- `{scan_id}_progress.json` - Real-time progress updates
- `{scan_id}_errors.log` - Error messages (if any)

**Safety Features:**
- Network isolation (no host network access)
- Read-only root filesystem (future)
- Resource limits: CPU, memory (future)
- Timeout: 10 minutes max per scan

---

### 3.5 Database (PostgreSQL)

**Connection Details:**
- Host: localhost
- Port: 5432
- Database: `cyber_watchtower`
- User: `postgres`
- Connection Pool: 5 connections, max 10 overflow

**Schema Design (Phase 8.5 - Normalized):**

#### users
```sql
id              SERIAL PRIMARY KEY
email           VARCHAR UNIQUE NOT NULL
hashed_password VARCHAR NOT NULL
created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
```

#### scans
```sql
id            SERIAL PRIMARY KEY
user_id       INTEGER REFERENCES users(id) ON DELETE CASCADE
target_url    VARCHAR NOT NULL
scan_type     VARCHAR(20) NOT NULL  -- nmap, sqlmap, zap, nikto, full
status        VARCHAR(20) NOT NULL  -- pending, running, completed, failed
progress      INTEGER DEFAULT 0      -- 0-100
container_id  VARCHAR
result        JSON                   -- Backup, will be removed in Phase 9
created_at    TIMESTAMP WITH TIME ZONE DEFAULT NOW()
started_at    TIMESTAMP WITH TIME ZONE
completed_at  TIMESTAMP WITH TIME ZONE

INDEX: user_id, status
```

#### vulnerabilities (One scan → Many vulnerabilities)
```sql
id              SERIAL PRIMARY KEY
scan_id         INTEGER REFERENCES scans(id) ON DELETE CASCADE
user_id         INTEGER REFERENCES users(id) ON DELETE CASCADE
severity        VARCHAR(20) NOT NULL  -- critical, high, medium, low, info
title           VARCHAR(500) NOT NULL
description     TEXT NOT NULL
recommendation  TEXT
port            INTEGER
service         VARCHAR(100)
product         VARCHAR(200)
version         VARCHAR(100)
cve_id          VARCHAR(50)
created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()

INDEX: scan_id, user_id, severity, port, service, cve_id
```

#### nmap_results (One scan → One nmap_result)
```sql
id                  SERIAL PRIMARY KEY
scan_id             INTEGER UNIQUE REFERENCES scans(id) ON DELETE CASCADE
total_ports_scanned INTEGER
open_ports          INTEGER
closed_ports        INTEGER
filtered_ports      INTEGER
host_status         VARCHAR(20)  -- up, down, unknown
os_detection        VARCHAR(500)
created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()

UNIQUE INDEX: scan_id
```

#### sqlmap_results (One scan → One sqlmap_result)
```sql
id                    SERIAL PRIMARY KEY
scan_id               INTEGER UNIQUE REFERENCES scans(id) ON DELETE CASCADE
database_type         VARCHAR(50)
database_version      VARCHAR(100)
injection_type        VARCHAR(100)
vulnerable_parameters JSON
payloads_tested       INTEGER
vulnerabilities_found INTEGER
created_at            TIMESTAMP WITH TIME ZONE DEFAULT NOW()

UNIQUE INDEX: scan_id
```

**Relationships:**
- User → Scans (1:N) - Cascade delete
- Scan → Vulnerabilities (1:N) - Cascade delete
- Scan → NmapResult (1:1) - Cascade delete
- Scan → SQLMapResult (1:1) - Cascade delete

**Migration Tool:** Alembic
- Version control for database schema
- Automatic migration generation
- Rollback support

---

### 3.6 Message Broker (Redis)

**Purpose:**
- Celery task queue broker
- Task result backend
- Future: Session storage, caching

**Configuration:**
- Port: 6379
- Database: 0
- Persistence: RDB snapshots
- Memory policy: allkeys-lru

**Data Stored:**
- Task messages (Celery tasks)
- Task results (scan status, errors)
- Task metadata (execution time, retries)

---

## 4. Data Flow

### 4.1 User Registration Flow

```
User → Frontend (Register form)
         ↓
    POST /api/v1/auth/register
         ↓
    Validate email format
         ↓
    Check if email exists
         ↓
    Hash password with bcrypt
         ↓
    Create user record in PostgreSQL
         ↓
    Return user object (no password)
         ↓
    Frontend shows success message
```

### 4.2 User Login Flow

```
User → Frontend (Login form)
         ↓
    POST /api/v1/auth/login
         ↓
    Find user by email
         ↓
    Verify password (bcrypt.verify)
         ↓
    Generate JWT token (30min expiry)
         ↓
    Return token
         ↓
    Frontend stores token in localStorage
         ↓
    Frontend redirects to dashboard
```

### 4.3 Scan Creation Flow (Async)

```
User → Frontend (Scan form: target URL, scan type)
         ↓
    POST /api/v1/scans
         ↓
    Extract JWT from Authorization header
         ↓
    Verify token and get user_id
         ↓
    Validate target URL format
         ↓
    Create scan record (status=PENDING)
         ↓
    Publish Celery task: execute_scan_task.delay(scan_id)
         ↓
    Return scan object immediately (201 Created)
         ↓
    Frontend shows "Scan started" message
         ↓
    Frontend polls GET /api/v1/scans/{id} every 5 seconds

MEANWHILE (Celery Worker):
    Pick up task from Redis queue
         ↓
    Update scan status to RUNNING
         ↓
    Create output directory: /tmp/scan_output/{scan_id}/
         ↓
    Get scanner Docker image (nmap-scanner:latest)
         ↓
    Run Docker container with:
      - Target URL
      - Volume mount
      - Environment variables
         ↓
    Container executes Nmap scan
         ↓
    Container writes results to {scan_id}_results.json
         ↓
    Worker polls for results file (max 5 minutes)
         ↓
    Worker reads JSON results
         ↓
    Worker parses results:
      - Extract scan metrics → nmap_results table
      - Extract vulnerabilities → vulnerabilities table
      - Keep JSON copy → scans.result (backup)
         ↓
    Worker updates scan status to COMPLETED
         ↓
    Worker cleans up container
         ↓
    Frontend detects status change in next poll
         ↓
    Frontend shows scan results
```

### 4.4 Scan Results Retrieval Flow

```
User → Frontend (Click "View Results")
         ↓
    GET /api/v1/scans/{id}
         ↓
    Verify JWT token
         ↓
    Check scan ownership (scan.user_id == token.user_id)
         ↓
    Fetch scan from database
         ↓
    Eager load relationships:
      - vulnerabilities (with filters)
      - nmap_result
      - sqlmap_result
         ↓
    Return scan with nested data:
      {
        "id": 123,
        "status": "completed",
        "target_url": "http://example.com",
        "vulnerabilities": [
          {
            "severity": "high",
            "title": "Open SSH Port",
            "port": 22,
            ...
          }
        ],
        "nmap_result": {
          "total_ports_scanned": 100,
          "open_ports": 3,
          ...
        }
      }
         ↓
    Frontend displays results in UI
```

---

## 5. Database Schema

### Entity Relationship Diagram (ERD)

```
┌─────────────────┐
│     users       │
├─────────────────┤
│ PK  id          │
│     email       │◄───────────────┐
│     hashed_pwd  │                │
│     created_at  │                │
└─────────────────┘                │
                                   │
                                   │ 1:N
                                   │
┌─────────────────┐                │
│     scans       │                │
├─────────────────┤                │
│ PK  id          │                │
│ FK  user_id     │────────────────┘
│     target_url  │
│     scan_type   │
│     status      │
│     progress    │
│     container_id│
│     result      │──┐ (JSON backup)
│     created_at  │  │
│     started_at  │  │
│     completed_at│  │
└─────────────────┘  │
        │            │
        │ 1:N        │
        ▼            │
┌─────────────────┐  │
│vulnerabilities  │  │
├─────────────────┤  │
│ PK  id          │  │
│ FK  scan_id     │──┘
│ FK  user_id     │
│     severity    │
│     title       │
│     description │
│     port        │
│     service     │
│     product     │
│     version     │
│     cve_id      │
│     recommend   │
│     created_at  │
└─────────────────┘

        │ 1:1
        ▼
┌─────────────────┐
│  nmap_results   │
├─────────────────┤
│ PK  id          │
│ FK  scan_id     │ (UNIQUE)
│     total_ports │
│     open_ports  │
│     closed_ports│
│     filtered    │
│     host_status │
│     os_detection│
│     created_at  │
└─────────────────┘

        │ 1:1
        ▼
┌─────────────────┐
│ sqlmap_results  │
├─────────────────┤
│ PK  id          │
│ FK  scan_id     │ (UNIQUE)
│     db_type     │
│     db_version  │
│     injection   │
│     vuln_params │ (JSON)
│     payloads    │
│     created_at  │
└─────────────────┘
```

### Key Design Decisions

1. **Normalized Structure (Phase 8.5)**
   - Separate vulnerability records instead of JSON blob
   - Easier to query: "Show all high severity vulnerabilities"
   - Better indexing and performance
   - Supports aggregations: COUNT, GROUP BY severity

2. **Cascade Deletes**
   - Delete user → Delete all their scans → Delete all vulnerabilities
   - Maintains referential integrity
   - Prevents orphaned records

3. **JSON Backup Column**
   - Keep `scans.result` temporarily during migration
   - Safety net if parsing fails
   - Will be removed in Phase 9

4. **Separate Scanner Result Tables**
   - Each scanner has unique metrics (Nmap vs SQLMap vs Nikto)
   - One-to-one relationship with scan
   - Future: Add nikto_results, zap_results

5. **Indexes**
   - Primary keys: Auto-indexed
   - Foreign keys: Indexed for JOIN performance
   - Severity: Indexed for filtering
   - Port, Service: Indexed for vulnerability search
   - CVE ID: Indexed for cross-referencing

---

## 6. External Dependencies

### 6.1 Infrastructure Services

| Service | Version | Purpose | Port | Status |
|---------|---------|---------|------|--------|
| PostgreSQL | 16-alpine | Primary database | 5432 | ✅ Running |
| Redis | 7-alpine | Message broker & cache | 6379 | ✅ Running |
| Docker Engine | Latest | Container orchestration | Unix socket | ✅ Running |

### 6.2 Python Dependencies (Backend)

**Core:**
- `fastapi==0.104.1` - Web framework
- `uvicorn[standard]==0.24.0` - ASGI server
- `sqlalchemy==2.0.23` - ORM
- `alembic==1.12.1` - Database migrations
- `pydantic==2.5.0` - Data validation
- `pydantic-settings==2.1.0` - Config management

**Authentication:**
- `python-jose[cryptography]==3.3.0` - JWT encoding/decoding
- `passlib[bcrypt]==1.7.4` - Password hashing
- `python-multipart==0.0.6` - Form data parsing

**Database:**
- `psycopg2-binary==2.9.9` - PostgreSQL driver
- `asyncpg==0.29.0` - Async PostgreSQL (future)

**Background Tasks:**
- `celery==5.3.4` - Distributed task queue
- `redis==5.0.1` - Redis client
- `flower==2.0.1` - Celery monitoring UI (optional)

**Docker:**
- `docker==7.1.0` - Docker Python SDK

**Utilities:**
- `python-dotenv==1.0.0` - Environment variable loading
- `email-validator==2.1.0` - Email validation

### 6.3 JavaScript Dependencies (Frontend)

**Core:**
- `react@18.3.1` - UI library
- `react-dom@18.3.1` - React DOM renderer
- `typescript@5.x` - Type safety
- `vite@5.4.19` - Build tool

**Routing & State:**
- `react-router-dom@6.x` - Client-side routing
- `@tanstack/react-query@5.x` - Data fetching & caching

**UI Components:**
- `@radix-ui/*` - Accessible component primitives
- `lucide-react` - Icon library
- `tailwindcss@3.x` - Utility-first CSS
- `tailwind-merge` - Class merging
- `class-variance-authority` - Component variants

**Forms & Validation:**
- `react-hook-form@7.x` - Form state management
- `zod@3.x` - Schema validation
- `@hookform/resolvers` - Form validation integration

**Charts & Visualization:**
- `recharts@2.x` - Chart library

**Utilities:**
- `date-fns@3.x` - Date manipulation
- `clsx` - Conditional classes

### 6.4 Security Scanner Images

| Scanner | Image | Base | Size | Purpose |
|---------|-------|------|------|---------|
| Nmap | `nmap-scanner:latest` | Alpine Linux | ~50MB | Network scanning |
| SQLMap | `sqlmap:latest` | Python Alpine | ~100MB | SQL injection |
| Nikto | `nikto:latest` | Perl Alpine | ~80MB | Web vulnerabilities |
| ZAP | `zap:latest` | Java OpenJDK | ~500MB | Web app security |

### 6.5 Development Tools

- **VS Code** - IDE with Python + TypeScript extensions
- **Postman** - API testing
- **Git** - Version control
- **Docker Desktop** - Container management
- **pgAdmin** / **DBeaver** - Database GUI (optional)
- **Redis Insight** - Redis GUI (optional)

---

## 7. Security Architecture

### 7.1 Authentication & Authorization

**JWT-Based Authentication:**
```
1. User logs in with email + password
2. Backend verifies credentials
3. Backend generates JWT token:
   - Payload: {"sub": "user@example.com", "exp": timestamp}
   - Signed with SECRET_KEY using HS256
   - Expires in 30 minutes
4. Frontend stores token in localStorage
5. Frontend includes token in every API request:
   - Header: "Authorization: Bearer <token>"
6. Backend validates token on protected routes:
   - Decode JWT
   - Verify signature
   - Check expiration
   - Extract user email
   - Load user from database
```

**Security Features:**
- ✅ **Token Expiration:** 30-minute lifetime (configurable)
- ✅ **Signed Tokens:** HMAC-SHA256 prevents tampering
- ✅ **HTTPOnly Cookies:** Not implemented yet (future improvement)
- ❌ **Refresh Tokens:** Not implemented (Phase 10)
- ❌ **Token Revocation:** Not implemented (Phase 10)

### 7.2 Password Security

**Bcrypt Hashing:**
- Algorithm: bcrypt with salt
- Work factor: 12 rounds (default)
- Salt: Automatically generated per password
- Rainbow table resistant

**Password Policy:**
- ❌ **Not enforced yet** (Phase 10)
- Recommended: Minimum 8 characters, mix of upper/lower/digits/symbols

### 7.3 API Security

**Input Validation:**
- ✅ **Pydantic Schemas:** All API inputs validated
- ✅ **Type Checking:** TypeScript on frontend, Pydantic on backend
- ✅ **URL Validation:** Target URLs must start with http:// or https://
- ✅ **Email Validation:** RFC 5322 compliant

**SQL Injection Protection:**
- ✅ **SQLAlchemy ORM:** Parameterized queries
- ✅ **No Raw SQL:** All queries through ORM
- ✅ **Input Sanitization:** Automatic escaping

**Cross-Site Scripting (XSS):**
- ✅ **React Escaping:** Automatic HTML escaping
- ✅ **Content Security Policy:** Future improvement

**Cross-Site Request Forgery (CSRF):**
- ⚠️ **JWT in Header:** Not vulnerable to CSRF (no cookies)
- ❌ **CSRF Tokens:** Not needed with JWT bearer

**CORS (Cross-Origin Resource Sharing):**
- ✅ **Whitelist:** Only localhost:5173, localhost:3000, localhost:8080
- ✅ **Credentials:** Allowed for auth cookies (future)
- ❌ **Production:** Update origins for production domain

### 7.4 Container Security

**Docker Isolation:**
- ✅ **Separate Containers:** Each scan in isolated container
- ✅ **No Host Network:** Containers can't access host network
- ✅ **Auto-Remove:** Containers deleted after scan
- ✅ **Volume Restrictions:** Only /tmp/scan_output mounted
- ❌ **Read-Only Root:** Not implemented (Phase 11)
- ❌ **Resource Limits:** CPU/memory limits (Phase 11)
- ❌ **User Namespacing:** Not implemented (Phase 11)

**Scanner Images:**
- ⚠️ **Third-Party Images:** Review and trust sources
- ⚠️ **Version Pinning:** Pin to specific versions
- ❌ **Vulnerability Scanning:** Scan images with Trivy (Phase 11)

### 7.5 Data Protection

**Sensitive Data:**
- ✅ **Passwords:** Hashed with bcrypt (never stored plain text)
- ✅ **JWT Secret:** Stored in .env file (not in code)
- ⚠️ **Database Password:** In .env file (use secrets manager in production)
- ❌ **Encryption at Rest:** PostgreSQL not encrypted (Phase 12)
- ❌ **Encryption in Transit:** HTTPS not configured (Phase 12)

**Access Control:**
- ✅ **User Isolation:** Users can only see their own scans
- ✅ **Ownership Check:** Backend verifies scan.user_id == token.user_id
- ✅ **Cascade Deletes:** Deleting user removes all their data

### 7.6 Logging & Monitoring

**Current State:**
- ✅ **API Logs:** FastAPI default logging
- ✅ **Celery Logs:** Worker outputs to console
- ✅ **Docker Logs:** Container logs captured
- ❌ **Audit Logs:** Who did what when (Phase 13)
- ❌ **Security Alerts:** Failed login attempts (Phase 13)
- ❌ **Centralized Logging:** ELK stack or Loki (Phase 13)

### 7.7 Security Checklist

**Implemented:**
- [x] JWT authentication
- [x] Password hashing (bcrypt)
- [x] Input validation (Pydantic)
- [x] SQL injection protection (ORM)
- [x] XSS protection (React escaping)
- [x] CORS configuration
- [x] Container isolation
- [x] User data isolation

**Pending:**
- [ ] HTTPS/TLS (Phase 12)
- [ ] Refresh tokens (Phase 10)
- [ ] Token revocation (Phase 10)
- [ ] Password strength enforcement (Phase 10)
- [ ] Rate limiting (Phase 10)
- [ ] Account lockout after failed logins (Phase 10)
- [ ] Two-factor authentication (Phase 14)
- [ ] Container resource limits (Phase 11)
- [ ] Read-only container filesystem (Phase 11)
- [ ] Image vulnerability scanning (Phase 11)
- [ ] Encryption at rest (Phase 12)
- [ ] Audit logging (Phase 13)
- [ ] Security headers (CSP, HSTS, etc.) (Phase 12)
- [ ] Dependency vulnerability scanning (Snyk, Dependabot)

---

## 8. Deployment Architecture

### 8.1 Current Development Setup

```
┌─────────────────────────────────────────┐
│         Developer Machine (Local)        │
├─────────────────────────────────────────┤
│                                         │
│  Frontend (Vite Dev Server)             │
│  • http://localhost:5173                │
│  • Hot reload enabled                   │
│                                         │
│  Backend (Uvicorn)                      │
│  • http://localhost:8000                │
│  • --reload flag                        │
│                                         │
│  Celery Worker                          │
│  • 3 queues: scans, reports, notifs     │
│  • Auto-reload on code changes          │
│                                         │
│  PostgreSQL (Docker)                    │
│  • Port 5432 exposed                    │
│  • Volume: postgres_data                │
│                                         │
│  Redis (Docker)                         │
│  • Port 6379 exposed                    │
│  • Volume: redis_data                   │
│                                         │
└─────────────────────────────────────────┘
```

### 8.2 Recommended Production Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CDN (CloudFlare)                         │
│                    Static Assets Cached                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTPS
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Load Balancer (Nginx / AWS ALB)               │
│                 • TLS Termination                               │
│                 • Rate Limiting                                 │
│                 • Header Security                               │
└─────────────────────────────────────────────────────────────────┘
                              │
                ┌─────────────┴─────────────┐
                │                           │
                ▼                           ▼
┌───────────────────────────┐   ┌───────────────────────────┐
│   Frontend (S3 + CloudFront   │   Backend API Servers      │
│   or Static Host)         │   │   (Docker/Kubernetes)     │
│                           │   │                           │
│   • React build files     │   │   • FastAPI (3+ instances)│
│   • index.html            │   │   • Uvicorn workers       │
│   • assets/               │   │   • Horizontal scaling    │
└───────────────────────────┘   └───────────────────────────┘
                                              │
                                              │
                ┌─────────────────────────────┼──────────────┐
                │                             │              │
                ▼                             ▼              ▼
┌───────────────────────┐   ┌──────────────────────────┐   ┌──────────────┐
│  Celery Workers       │   │  PostgreSQL              │   │  Redis       │
│  (Docker/K8s)         │   │  (AWS RDS / Managed)     │   │  (Managed)   │
│                       │   │                          │   │              │
│  • Auto-scaling       │   │  • Multi-AZ              │   │  • Cluster   │
│  • Multiple queues    │   │  • Automated backups     │   │  • Replicas  │
│  • Health checks      │   │  • Read replicas         │   │  • Persist   │
└───────────────────────┘   └──────────────────────────┘   └──────────────┘
                │
                │
                ▼
┌───────────────────────────────────────────────────────────────┐
│               Docker Registry (ECR / Docker Hub)              │
│               Scanner Images: nmap, sqlmap, nikto, zap        │
└───────────────────────────────────────────────────────────────┘
```

### 8.3 Deployment Steps (Future)

**Phase 1: Containerization**
1. Create Dockerfile for FastAPI backend
2. Create Dockerfile for Celery worker
3. Build frontend static assets (npm run build)
4. Push images to registry

**Phase 2: Database Migration**
1. Provision managed PostgreSQL (AWS RDS, DigitalOcean)
2. Run Alembic migrations
3. Set up automated backups
4. Configure connection pooling

**Phase 3: Application Deployment**
1. Deploy backend containers (Kubernetes or Docker Swarm)
2. Deploy Celery workers with auto-scaling
3. Set up environment variables (secrets manager)
4. Configure health checks and monitoring

**Phase 4: Frontend Deployment**
1. Build React app: `npm run build`
2. Upload to S3 or static host
3. Configure CloudFront CDN
4. Set up custom domain with HTTPS

**Phase 5: Monitoring & Observability**
1. Set up logging aggregation (ELK, Loki)
2. Configure application monitoring (Prometheus, Grafana)
3. Set up alerts (PagerDuty, Slack)
4. Enable error tracking (Sentry)

---

## 9. Best Practices & Improvements

### 9.1 Current Issues & Technical Debt

**Security:**
- [ ] **No HTTPS in production** - Use Let's Encrypt or AWS Certificate Manager
- [ ] **JWT secret in .env** - Move to secrets manager (AWS Secrets Manager, Vault)
- [ ] **No token revocation** - Implement blacklist or use short-lived tokens + refresh
- [ ] **No rate limiting** - Add rate limiting to prevent abuse
- [ ] **No input sanitization for scan results** - Validate scanner output before parsing

**Performance:**
- [ ] **No database connection pooling tuning** - Monitor and adjust pool size
- [ ] **No query optimization** - Add database query profiling
- [ ] **No caching layer** - Add Redis cache for frequently accessed data
- [ ] **Frontend polling** - Replace with WebSocket for real-time updates
- [ ] **No API pagination** - Add pagination to scan list endpoint

**Reliability:**
- [ ] **No retry logic for failed scans** - Add exponential backoff retries
- [ ] **No circuit breaker for Docker service** - Prevent cascade failures
- [ ] **No health checks** - Add liveness/readiness probes
- [ ] **No graceful shutdown** - Handle SIGTERM properly
- [ ] **No database backups** - Set up automated backups

**Scalability:**
- [ ] **Single Celery worker** - Run multiple workers for high load
- [ ] **No horizontal scaling** - Stateless API enables easy scaling
- [ ] **No CDN for frontend** - Serve static assets from CDN
- [ ] **No database read replicas** - Offload read queries to replicas

**Monitoring:**
- [ ] **No APM (Application Performance Monitoring)** - Add Datadog, New Relic
- [ ] **No log aggregation** - Set up centralized logging
- [ ] **No error tracking** - Integrate Sentry or Rollbar
- [ ] **No metrics dashboard** - Create Grafana dashboard

### 9.2 Recommended Improvements (Priority Order)

**High Priority (Phase 10):**
1. **HTTPS/TLS Everywhere**
   - Use Let's Encrypt for free SSL certificates
   - Force HTTPS redirect
   - Add HSTS header

2. **Rate Limiting**
   - Limit API requests per user: 100 req/hour
   - Prevent brute force login attempts
   - Use slowapi or redis-based rate limiting

3. **Token Refresh Mechanism**
   - Short-lived access tokens (15 min)
   - Long-lived refresh tokens (7 days)
   - Refresh endpoint: /api/v1/auth/refresh

4. **Input Validation Enhancement**
   - Validate target URLs are publicly accessible
   - Prevent scanning internal IPs (SSRF protection)
   - Sanitize scanner output before parsing

5. **Error Handling**
   - Catch all exceptions
   - Return user-friendly error messages
   - Log detailed errors server-side
   - Add error tracking (Sentry)

**Medium Priority (Phase 11):**
1. **WebSocket for Real-Time Updates**
   - Replace polling with WebSocket
   - Push scan progress updates
   - Notify user when scan completes

2. **Database Optimization**
   - Add query profiling
   - Optimize slow queries
   - Add missing indexes
   - Implement connection pooling tuning

3. **Caching Layer**
   - Cache user profile: 1 hour
   - Cache scan list: 5 minutes
   - Cache vulnerability statistics: 10 minutes
   - Use Redis with cache invalidation

4. **Background Job Retry**
   - Retry failed scans up to 3 times
   - Exponential backoff: 1min, 5min, 15min
   - Send notification after final failure

5. **Container Security Hardening**
   - Read-only root filesystem
   - Drop all capabilities
   - Run as non-root user
   - Set memory/CPU limits
   - Scan images for vulnerabilities (Trivy)

**Low Priority (Phase 12+):**
1. **API Versioning**
   - Support multiple API versions
   - Deprecation warnings
   - Migration guides

2. **Advanced Analytics**
   - Vulnerability trends over time
   - Most common vulnerabilities
   - Scan success rate metrics
   - Average scan duration

3. **Scheduled Scans**
   - Cron-like scheduling
   - Recurring scans: daily, weekly, monthly
   - Email notifications on completion

4. **Report Generation**
   - PDF export with charts
   - CSV export for vulnerabilities
   - Compliance reports (OWASP Top 10, etc.)

5. **Multi-Tenancy**
   - Organizations with multiple users
   - Role-based access control (RBAC)
   - Shared scans within team

6. **API Documentation**
   - Interactive Swagger UI (already exists)
   - Detailed endpoint descriptions
   - Code examples in multiple languages
   - SDKs for Python, JavaScript, etc.

### 9.3 Code Quality Improvements

**Backend:**
- [ ] Add unit tests (pytest)
- [ ] Add integration tests
- [ ] Add API tests (pytest + FastAPI TestClient)
- [ ] Set up CI/CD pipeline (GitHub Actions)
- [ ] Add code coverage (pytest-cov)
- [ ] Add linting (flake8, black)
- [ ] Add type checking (mypy)
- [ ] Add pre-commit hooks

**Frontend:**
- [ ] Add unit tests (Vitest)
- [ ] Add component tests (Testing Library)
- [ ] Add E2E tests (Playwright)
- [ ] Add TypeScript strict mode
- [ ] Add ESLint + Prettier
- [ ] Add bundle size monitoring
- [ ] Add accessibility testing (axe-core)

### 9.4 Documentation Improvements

- [ ] API documentation with examples
- [ ] User guide for each scanner type
- [ ] Deployment guide for production
- [ ] Troubleshooting guide
- [ ] Contributing guidelines
- [ ] Security policy (SECURITY.md)
- [ ] Changelog (CHANGELOG.md)

### 9.5 Architecture Improvements

**Microservices (Future):**
```
Currently: Monolithic backend
Future: Separate services for:
  - Auth Service (JWT, user management)
  - Scan Service (scan CRUD, orchestration)
  - Scanner Workers (nmap, sqlmap, nikto)
  - Report Service (PDF, CSV generation)
  - Notification Service (email, Slack)
  - API Gateway (rate limiting, routing)
```

**Event-Driven Architecture:**
```
Replace Celery tasks with event-driven:
  - Scan created → ScanCreatedEvent
  - Scan started → ScanStartedEvent
  - Scan completed → ScanCompletedEvent
  - Vulnerability found → VulnerabilityFoundEvent

Use message bus: Kafka, RabbitMQ, or AWS SNS/SQS
Benefits:
  - Better decoupling
  - Easier to add new consumers
  - Event replay for debugging
  - Audit trail built-in
```

---

## 10. Summary

### System Strengths
✅ **Modern Tech Stack** - FastAPI, React, TypeScript, Celery  
✅ **Async Architecture** - Non-blocking scan execution  
✅ **Container Isolation** - Safe execution of security tools  
✅ **Normalized Database** - Easy querying and reporting  
✅ **Type Safety** - Pydantic + TypeScript catch errors early  
✅ **RESTful API** - Clean, predictable endpoints  
✅ **Scalable Design** - Stateless API, horizontal scaling ready  

### Areas for Improvement
⚠️ **Security Hardening** - HTTPS, rate limiting, token refresh  
⚠️ **Monitoring & Observability** - Logging, metrics, alerting  
⚠️ **Testing** - Unit tests, integration tests, E2E tests  
⚠️ **Performance** - Caching, query optimization, WebSocket  
⚠️ **Production Readiness** - CI/CD, deployment automation, secrets management  

### Next Steps (Immediate)
1. Complete Phase 8.5 - Test normalized database with real scans
2. Add vulnerability API endpoints (GET /scans/{id}/vulnerabilities)
3. Update frontend to display vulnerabilities from new tables
4. Add basic error handling and logging
5. Write first set of unit tests

---

## Glossary

- **API**: Application Programming Interface - how frontend talks to backend
- **JWT**: JSON Web Token - secure way to authenticate users
- **ORM**: Object-Relational Mapping - SQLAlchemy converts Python to SQL
- **CORS**: Cross-Origin Resource Sharing - allows frontend on different port
- **Celery**: Distributed task queue for background jobs
- **Redis**: In-memory data store used as message broker
- **Docker**: Containerization platform for isolated execution
- **PostgreSQL**: Relational database for persistent storage
- **Pydantic**: Data validation library for Python
- **Alembic**: Database migration tool
- **FastAPI**: Modern Python web framework
- **Uvicorn**: ASGI server that runs FastAPI
- **ASGI**: Asynchronous Server Gateway Interface
- **bcrypt**: Password hashing algorithm
- **shadcn/ui**: React component library
- **Tailwind CSS**: Utility-first CSS framework
- **Vite**: Frontend build tool
- **TanStack Query**: Data fetching library for React

---

**End of Architecture Document**

*For questions or updates, please create an issue in the repository.*
