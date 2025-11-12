# 🏗️ Backend Setup Guide - Cyber Watchtower

**Complete reference for backend architecture, tech stack, and implementation strategy**

---

## 📚 Table of Contents
1. [Tech Stack Overview](#tech-stack-overview)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Setup Order & Phases](#setup-order--phases)
5. [Database Design](#database-design)
6. [Workflow Design](#workflow-design)
7. [API Endpoints](#api-endpoints)
8. [Security Considerations](#security-considerations)
9. [Environment Variables](#environment-variables)
10. [Development Workflow](#development-workflow)

---

## 🎯 Tech Stack Overview

### **Programming Languages**
- **Python** - Backend (FastAPI/Flask), Tool orchestration, CVSS scoring
- **JavaScript/TypeScript** - Frontend (React - already implemented)
- **Shell/Bash** - CLI tools inside Docker containers
- **YAML** - Docker Compose, Kubernetes manifests

### **Backend Technologies**
- **FastAPI** - REST API framework (async, auto-docs)
- **Celery** - Distributed task queue for async scans
- **Redis** - Celery broker + caching
- **PostgreSQL** - Primary database for structured data
- **MongoDB** (Optional) - Flexible JSON storage for raw tool outputs
- **Docker** - Containerization for tools and services
- **Docker Compose** - Multi-container orchestration

### **Frontend Technologies** (Already Implemented)
- **React.js + TypeScript** - Dashboard
- **Chart.js / D3.js** - Vulnerability visualization
- **TailwindCSS** - UI styling
- **shadcn/ui** - Component library

### **Security & Penetration Testing Tools**
1. **sqlmap** - SQL Injection testing
2. **nmap** - Port scanning and network discovery
3. **w3af** - Web application vulnerabilities
4. **OWASP ZAP** - Dynamic application security testing
5. **Metasploit Framework** - Exploitation and penetration testing
6. **Gobuster / Dirb** - Directory enumeration
7. **Subfinder / Amass** - Subdomain enumeration
8. **sslyze / testssl.sh** - SSL/TLS analysis
9. **nosqlmap** - NoSQL injection testing
10. **Hydra / Medusa** - Password brute force

### **Supporting Tools**
- **CVSS Python library** - Vulnerability severity scoring
- **CWE database** - Mapping vulnerabilities to Common Weakness Enumeration
- **Prometheus + Grafana** - System metrics monitoring
- **ELK Stack** (Elasticsearch, Logstash, Kibana) - Log aggregation

### **Authentication & Security**
- **JWT (JSON Web Tokens)** - API authentication
- **OAuth2** - Authorization framework
- **python-jose / PyJWT** - Token handling
- **bcrypt / argon2** - Password hashing

### **Testing & Quality**
- **Pytest** - Python unit and integration testing
- **pytest-asyncio** - Async test support
- **Jest + React Testing Library** - Frontend testing

### **DevOps & CI/CD**
- **GitHub Actions / GitLab CI** - Continuous integration/deployment
- **Docker Registry** - Container image storage
- **Kubernetes + Helm** - Production orchestration (Phase 2)
- **Trivy** - Container vulnerability scanning
- **Bandit** - Python security linting

### **Monitoring & Observability**
- **Prometheus** - Metrics collection
- **Grafana** - Metrics visualization
- **ELK Stack / Loki** - Log aggregation
- **Sentry** - Error tracking
- **Flower** - Celery monitoring UI

---

## 📁 Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                      # FastAPI application entry point
│   ├── config.py                    # Environment variables & settings (Pydantic)
│   ├── database.py                  # Database connection & session management
│   │
│   ├── api/                         # API layer
│   │   ├── __init__.py
│   │   ├── deps.py                  # Common dependencies (auth, db session)
│   │   └── v1/                      # API version 1
│   │       ├── __init__.py
│   │       ├── router.py            # Main router combining all endpoints
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── auth.py          # Authentication (register, login, refresh)
│   │           ├── users.py         # User management
│   │           ├── scans.py         # Scan creation, listing, deletion
│   │           ├── vulnerabilities.py  # Vulnerability management
│   │           ├── reports.py       # Report generation and download
│   │           └── health.py        # Health check endpoints
│   │
│   ├── models/                      # SQLAlchemy ORM models
│   │   ├── __init__.py
│   │   ├── base.py                  # Base model class
│   │   ├── user.py                  # User model
│   │   ├── scan.py                  # Scan model
│   │   ├── vulnerability.py         # Vulnerability model
│   │   ├── report.py                # Report model
│   │   └── scan_tool.py             # Scan-Tool relationship (many-to-many)
│   │
│   ├── schemas/                     # Pydantic schemas (Request/Response)
│   │   ├── __init__.py
│   │   ├── user.py                  # User schemas (Create, Update, Response)
│   │   ├── scan.py                  # Scan schemas
│   │   ├── vulnerability.py         # Vulnerability schemas
│   │   ├── report.py                # Report schemas
│   │   └── token.py                 # JWT token schemas
│   │
│   ├── services/                    # Business logic layer
│   │   ├── __init__.py
│   │   ├── auth_service.py          # Authentication logic
│   │   ├── scan_service.py          # Scan orchestration
│   │   ├── vulnerability_service.py # Vulnerability processing
│   │   ├── report_service.py        # Report generation logic
│   │   └── notification_service.py  # Email/webhook notifications
│   │
│   ├── tasks/                       # Celery asynchronous tasks
│   │   ├── __init__.py
│   │   ├── celery_app.py            # Celery configuration and initialization
│   │   ├── scan_tasks.py            # Tool execution tasks
│   │   ├── processing_tasks.py      # Result parsing and processing
│   │   ├── report_tasks.py          # Async report generation
│   │   └── notification_tasks.py    # Async notifications
│   │
│   ├── tools/                       # Security tool wrappers
│   │   ├── __init__.py
│   │   ├── base_tool.py             # Abstract base class for all tools
│   │   ├── docker_manager.py        # Docker container management
│   │   ├── sqlmap_wrapper.py        # SQLMap integration
│   │   ├── nmap_wrapper.py          # Nmap integration
│   │   ├── zap_wrapper.py           # OWASP ZAP integration
│   │   ├── metasploit_wrapper.py    # Metasploit integration
│   │   ├── w3af_wrapper.py          # w3af integration
│   │   ├── gobuster_wrapper.py      # Gobuster integration
│   │   └── parsers/                 # Output parsers
│   │       ├── __init__.py
│   │       ├── base_parser.py
│   │       ├── nmap_parser.py
│   │       ├── sqlmap_parser.py
│   │       └── zap_parser.py
│   │
│   ├── core/                        # Core utilities and shared code
│   │   ├── __init__.py
│   │   ├── security.py              # Password hashing, JWT operations
│   │   ├── dependencies.py          # FastAPI dependencies (auth, pagination)
│   │   ├── exceptions.py            # Custom exception classes
│   │   ├── middleware.py            # CORS, logging, rate limiting
│   │   └── config.py                # Application configuration
│   │
│   └── utils/                       # Helper functions
│       ├── __init__.py
│       ├── cvss_calculator.py       # CVSS score calculation
│       ├── cwe_mapper.py            # CWE mapping utilities
│       ├── logger.py                # Custom logging configuration
│       ├── validators.py            # Input validation functions
│       └── formatters.py            # Output formatting utilities
│
├── docker/                          # Dockerfiles for security tools
│   ├── Dockerfile.sqlmap
│   ├── Dockerfile.nmap
│   ├── Dockerfile.zap
│   ├── Dockerfile.metasploit
│   ├── Dockerfile.w3af
│   └── Dockerfile.gobuster
│
├── alembic/                         # Database migrations
│   ├── versions/                    # Migration scripts
│   ├── env.py                       # Alembic environment config
│   ├── script.py.mako               # Migration template
│   └── alembic.ini                  # Alembic configuration
│
├── tests/                           # Test suite
│   ├── __init__.py
│   ├── conftest.py                  # Pytest fixtures and configuration
│   ├── test_api/
│   │   ├── __init__.py
│   │   ├── test_auth.py
│   │   ├── test_scans.py
│   │   └── test_vulnerabilities.py
│   ├── test_services/
│   │   ├── __init__.py
│   │   ├── test_scan_service.py
│   │   └── test_auth_service.py
│   ├── test_tasks/
│   │   ├── __init__.py
│   │   └── test_scan_tasks.py
│   └── test_tools/
│       ├── __init__.py
│       └── test_nmap_wrapper.py
│
├── scripts/                         # Utility scripts
│   ├── init_db.py                   # Initialize database
│   ├── create_admin.py              # Create admin user
│   └── seed_data.py                 # Seed test data
│
├── monitoring/                      # Monitoring configuration
│   ├── prometheus.yml
│   └── grafana/
│       └── dashboards/
│
├── requirements/                    # Python dependencies
│   ├── base.txt                     # Core dependencies
│   ├── dev.txt                      # Development dependencies
│   └── prod.txt                     # Production dependencies
│
├── .env.example                     # Environment variables template
├── .gitignore
├── docker-compose.yml               # Local development setup
├── docker-compose.prod.yml          # Production setup
├── Dockerfile                       # Main backend Dockerfile
├── pytest.ini                       # Pytest configuration
├── pyproject.toml                   # Python project metadata
├── requirements.txt                 # Main requirements file
├── README.md                        # Backend documentation
└── SETUP_GUIDE.md                   # This file
```

---

## 🔧 Core Components

### **1. FastAPI Application (main.py)**
- Application entry point
- CORS middleware configuration
- API router registration
- Exception handlers
- Startup/shutdown events
- OpenAPI documentation configuration

### **2. Database Layer**
- **SQLAlchemy ORM** - Object-relational mapping
- **Async session management** - Connection pooling
- **Alembic migrations** - Database version control
- **Models** - User, Scan, Vulnerability, Report, ScanTool

### **3. Authentication System**
- **JWT tokens** - Access and refresh tokens
- **OAuth2 password flow** - Standard authentication
- **Password hashing** - bcrypt or argon2
- **Role-based access control (RBAC)** - Admin, Analyst, Viewer
- **Token refresh mechanism** - Secure token rotation

### **4. Task Queue (Celery)**
- **Redis broker** - Message queueing
- **Worker processes** - Parallel task execution
- **Task routing** - Different queues for different priorities
- **Flower monitoring** - Web-based monitoring UI
- **Celery Beat** - Scheduled tasks

### **5. Tool Integration**
- **Base wrapper class** - Abstract interface for all tools
- **Docker execution** - Isolated container per scan
- **Output parsing** - Structured data extraction
- **Error handling** - Graceful failure management
- **Result normalization** - Common vulnerability format

### **6. API Layer**
- **RESTful endpoints** - Standard HTTP methods
- **Request validation** - Pydantic schemas
- **Response serialization** - Consistent format
- **Pagination** - Limit/offset for lists
- **Filtering & sorting** - Query parameters

### **7. WebSocket Support**
- **Real-time updates** - Scan progress notifications
- **Connection management** - Handle disconnects
- **Broadcasting** - Multiple client support
- **Authentication** - JWT token validation

---

## 🚀 Setup Order & Phases

### **Phase 1: Foundation (Week 1-2)**

**Step 1.1: Environment Setup**
- Install Python 3.11+
- Install Docker & Docker Compose
- Install PostgreSQL client
- Setup virtual environment
- Install base dependencies

**Step 1.2: Project Initialization**
- Create directory structure
- Initialize Git repository
- Setup `.gitignore`
- Create `requirements.txt`
- Configure `pyproject.toml`

**Step 1.3: FastAPI Application**
- Create `main.py` with basic app
- Setup CORS middleware
- Add health check endpoint (`/health`)
- Configure logging
- Test with `uvicorn`

**Step 1.4: Database Setup**
- Start PostgreSQL in Docker
- Install SQLAlchemy + Alembic
- Create base model class
- Initialize Alembic
- Create first migration

**Step 1.5: Authentication**
- Create User model
- Implement password hashing
- Create JWT token functions
- Build auth endpoints (register, login)
- Test authentication flow

---

### **Phase 2: Core Features (Week 3-4)**

**Step 2.1: Redis & Celery**
- Start Redis in Docker
- Configure Celery app
- Create basic task
- Start Celery worker
- Test task execution

**Step 2.2: Scan Management**
- Create Scan model
- Create Vulnerability model
- Build scan endpoints (CRUD)
- Implement scan service layer
- Add validation logic

**Step 2.3: First Tool Integration (Nmap)**
- Create base tool wrapper class
- Implement Nmap wrapper
- Create Nmap Dockerfile
- Create Nmap parsing logic
- Create Celery task for Nmap scan

**Step 2.4: End-to-End Flow**
- Connect API → Celery → Tool → Parser → Database
- Test complete scan workflow
- Add error handling
- Implement progress tracking
- Test with real Nmap execution

---

### **Phase 3: Tool Integration (Week 5-6)**

**Step 3.1: SQLMap Integration**
- Create SQLMap wrapper
- Create SQLMap Dockerfile
- Implement SQLMap parser
- Create SQLMap Celery task
- Test SQL injection detection

**Step 3.2: OWASP ZAP Integration**
- Create ZAP wrapper
- Create ZAP Dockerfile
- Implement ZAP parser (XML/JSON)
- Create ZAP Celery task
- Test web vulnerability scanning

**Step 3.3: Additional Tools**
- Metasploit wrapper (if needed)
- w3af wrapper
- Gobuster wrapper
- Create unified result format
- Test all tools

**Step 3.4: Result Processing**
- CVSS score calculation
- CWE mapping
- Severity classification
- Deduplication logic
- False positive filtering

---

### **Phase 4: Advanced Features (Week 7-8)**

**Step 4.1: WebSocket Support**
- Setup FastAPI WebSocket endpoint
- Implement connection manager
- Add JWT authentication for WS
- Broadcast scan updates
- Test real-time notifications

**Step 4.2: Report Generation**
- Create Report model
- Implement PDF generation (ReportLab)
- Create HTML report template
- Add JSON export
- Create report download endpoint

**Step 4.3: Notification System**
- Email notifications (SMTP)
- Webhook support
- Slack integration (optional)
- Create notification templates
- Test notification delivery

**Step 4.4: Comprehensive Testing**
- Write unit tests (80%+ coverage)
- Write integration tests
- Write E2E tests
- Load testing with Locust
- Security testing

---

### **Phase 5: Production Ready (Week 9-10)**

**Step 5.1: Monitoring**
- Setup Prometheus metrics
- Create Grafana dashboards
- Configure Sentry for errors
- Setup log aggregation (ELK/Loki)
- Add health check endpoints

**Step 5.2: Performance Optimization**
- Database query optimization
- Add caching layer (Redis)
- Connection pooling tuning
- Celery worker optimization
- Load balancing setup

**Step 5.3: Security Hardening**
- Rate limiting
- Input validation enhancement
- Secrets management (Vault)
- Security headers
- HTTPS configuration

**Step 5.4: Documentation**
- API documentation (OpenAPI)
- Architecture diagrams
- Deployment guide
- Troubleshooting guide
- User manual

**Step 5.5: Deployment**
- Create production Dockerfile
- Setup Docker Compose for prod
- Configure CI/CD pipeline
- Deploy to staging
- Deploy to production

---

## 📊 Database Design

### **1. Users Table**
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    role VARCHAR(50) NOT NULL DEFAULT 'viewer', -- admin, analyst, viewer
    is_active BOOLEAN DEFAULT true,
    is_verified BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### **2. Scans Table**
```sql
CREATE TABLE scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_url VARCHAR(500) NOT NULL,
    scan_type VARCHAR(50) NOT NULL, -- full, quick, custom
    status VARCHAR(50) NOT NULL DEFAULT 'pending', -- pending, running, completed, failed, cancelled
    progress_percentage INTEGER DEFAULT 0,
    configuration JSONB, -- Scan parameters and settings
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
);
```

### **3. Vulnerabilities Table**
```sql
CREATE TABLE vulnerabilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    severity VARCHAR(50) NOT NULL, -- critical, high, medium, low, info
    cvss_score DECIMAL(3,1), -- 0.0 to 10.0
    cvss_vector VARCHAR(100),
    cwe_id VARCHAR(20), -- CWE-79, CWE-89, etc.
    affected_url TEXT,
    affected_parameter VARCHAR(255),
    evidence JSONB, -- Request/response, proof of concept
    tool_name VARCHAR(50), -- sqlmap, nmap, zap, etc.
    status VARCHAR(50) DEFAULT 'open', -- open, verified, false_positive, fixed, accepted
    remediation_advice TEXT,
    references JSONB, -- Array of reference URLs
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_scan_id (scan_id),
    INDEX idx_severity (severity),
    INDEX idx_status (status),
    INDEX idx_cwe_id (cwe_id)
);
```

### **4. Reports Table**
```sql
CREATE TABLE reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    report_type VARCHAR(50) NOT NULL, -- pdf, html, json, csv
    file_path VARCHAR(500),
    file_size INTEGER, -- in bytes
    executive_summary TEXT,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP, -- Auto-delete after X days
    
    INDEX idx_scan_id (scan_id),
    INDEX idx_user_id (user_id)
);
```

### **5. Scan_Tools Table (Many-to-Many)**
```sql
CREATE TABLE scan_tools (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    tool_name VARCHAR(50) NOT NULL, -- sqlmap, nmap, zap, etc.
    tool_version VARCHAR(50),
    tool_status VARCHAR(50) DEFAULT 'pending', -- pending, running, completed, failed
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    raw_output TEXT, -- Raw tool output
    parsed_output JSONB, -- Structured parsed results
    error_message TEXT,
    
    INDEX idx_scan_id (scan_id),
    INDEX idx_tool_name (tool_name)
);
```

### **6. Audit_Logs Table (Optional)**
```sql
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    action VARCHAR(100) NOT NULL, -- login, scan_created, vulnerability_updated
    resource_type VARCHAR(50), -- scan, vulnerability, user
    resource_id UUID,
    ip_address INET,
    user_agent TEXT,
    details JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_action (action),
    INDEX idx_created_at (created_at)
);
```

---

## 🔄 Workflow Design

### **Scan Execution Workflow**

```
┌─────────────┐
│   Frontend  │
│   (React)   │
└──────┬──────┘
       │ HTTP POST /api/v1/scans/
       ▼
┌─────────────────────────────────────────────┐
│         FastAPI Backend                      │
│  1. Validate input (target URL, scan type)  │
│  2. Check user permissions                   │
│  3. Create scan record in database          │
│  4. Queue Celery task                       │
│  5. Return scan_id to frontend              │
└──────┬──────────────────────────────────────┘
       │ Celery task queued
       ▼
┌─────────────────────────────────────────────┐
│         Celery Worker                        │
│  1. Pick up scan task from Redis queue      │
│  2. Update scan status to 'running'         │
│  3. Start Docker container for tool         │
│  4. Execute security tool (nmap/sqlmap/zap) │
│  5. Monitor execution progress              │
│  6. Collect tool output                     │
└──────┬──────────────────────────────────────┘
       │ Tool execution complete
       ▼
┌─────────────────────────────────────────────┐
│         Result Processing                    │
│  1. Parse tool output (XML/JSON/Text)       │
│  2. Extract vulnerabilities                  │
│  3. Calculate CVSS scores                    │
│  4. Map to CWE categories                    │
│  5. Deduplicate findings                     │
│  6. Store in database                        │
└──────┬──────────────────────────────────────┘
       │ Results stored
       ▼
┌─────────────────────────────────────────────┐
│         Post-Processing                      │
│  1. Update scan status to 'completed'       │
│  2. Send notification (email/webhook)       │
│  3. Trigger report generation (optional)    │
│  4. Cleanup temporary files                  │
│  5. Broadcast update via WebSocket          │
└──────┬──────────────────────────────────────┘
       │ Notification sent
       ▼
┌─────────────┐
│   Frontend  │
│   Updates   │
│  Dashboard  │
└─────────────┘
```

### **Celery Task Types**

**1. Scan Execution Tasks (High Priority)**
```python
@celery.task(name="scan.execute_nmap")
def execute_nmap_scan(scan_id: str, target: str, params: dict)

@celery.task(name="scan.execute_sqlmap")
def execute_sqlmap_scan(scan_id: str, target: str, params: dict)

@celery.task(name="scan.execute_zap")
def execute_zap_scan(scan_id: str, target: str, params: dict)
```

**2. Processing Tasks (Medium Priority)**
```python
@celery.task(name="process.parse_results")
def parse_scan_results(scan_id: str, tool_name: str, raw_output: str)

@celery.task(name="process.calculate_cvss")
def calculate_cvss_scores(vulnerability_ids: list)

@celery.task(name="process.deduplicate")
def deduplicate_vulnerabilities(scan_id: str)
```

**3. Report Generation Tasks (Low Priority)**
```python
@celery.task(name="report.generate_pdf")
def generate_pdf_report(scan_id: str, format: str)

@celery.task(name="report.generate_html")
def generate_html_report(scan_id: str)
```

**4. Scheduled Tasks (Celery Beat)**
```python
@celery.task(name="maintenance.cleanup_old_scans")
def cleanup_old_scans()  # Daily

@celery.task(name="maintenance.cleanup_temp_files")
def cleanup_temp_files()  # Hourly

@celery.task(name="notifications.weekly_digest")
def send_weekly_digest()  # Weekly
```

---

## 📡 API Endpoints

### **Authentication Endpoints**
```
POST   /api/v1/auth/register          # Register new user
POST   /api/v1/auth/login             # Login (returns JWT tokens)
POST   /api/v1/auth/refresh           # Refresh access token
POST   /api/v1/auth/logout            # Logout (invalidate token)
POST   /api/v1/auth/forgot-password   # Request password reset
POST   /api/v1/auth/reset-password    # Reset password with token
```

### **User Endpoints**
```
GET    /api/v1/users/me               # Get current user profile
PATCH  /api/v1/users/me               # Update current user profile
GET    /api/v1/users/                 # List all users (admin only)
GET    /api/v1/users/{id}             # Get user by ID (admin only)
PATCH  /api/v1/users/{id}             # Update user (admin only)
DELETE /api/v1/users/{id}             # Delete user (admin only)
```

### **Scan Endpoints**
```
POST   /api/v1/scans/                 # Create new scan
GET    /api/v1/scans/                 # List all scans (paginated, filtered)
GET    /api/v1/scans/{id}             # Get scan details
PATCH  /api/v1/scans/{id}             # Update scan metadata
DELETE /api/v1/scans/{id}             # Delete scan
POST   /api/v1/scans/{id}/stop        # Stop running scan
POST   /api/v1/scans/{id}/retry       # Retry failed scan
GET    /api/v1/scans/{id}/progress    # Get real-time progress
GET    /api/v1/scans/{id}/logs        # Get scan execution logs
```

### **Vulnerability Endpoints**
```
GET    /api/v1/vulnerabilities/              # List all vulnerabilities
GET    /api/v1/vulnerabilities/{id}          # Get vulnerability details
PATCH  /api/v1/vulnerabilities/{id}          # Update vulnerability
PATCH  /api/v1/vulnerabilities/{id}/status   # Update status (open/fixed/false_positive)
DELETE /api/v1/vulnerabilities/{id}          # Delete vulnerability
GET    /api/v1/scans/{scan_id}/vulnerabilities  # Get vulnerabilities by scan
GET    /api/v1/vulnerabilities/stats         # Get vulnerability statistics
```

### **Report Endpoints**
```
POST   /api/v1/reports/generate       # Generate report (async)
GET    /api/v1/reports/               # List all reports
GET    /api/v1/reports/{id}           # Get report metadata
GET    /api/v1/reports/{id}/download  # Download report file
DELETE /api/v1/reports/{id}           # Delete report
GET    /api/v1/scans/{scan_id}/reports  # Get reports by scan
```

### **Tool Endpoints**
```
GET    /api/v1/tools/                 # List available tools
GET    /api/v1/tools/{name}           # Get tool information
GET    /api/v1/tools/{name}/status    # Check tool availability
POST   /api/v1/tools/{name}/test      # Test tool execution
```

### **Statistics & Dashboard Endpoints**
```
GET    /api/v1/dashboard/stats        # Overall statistics
GET    /api/v1/dashboard/recent       # Recent scans and vulnerabilities
GET    /api/v1/dashboard/trends       # Vulnerability trends over time
GET    /api/v1/dashboard/severity-breakdown  # Severity distribution
```

### **WebSocket Endpoints**
```
WS     /ws/scans/{scan_id}            # Real-time scan progress updates
WS     /ws/notifications              # Real-time notifications
```

### **Health & System Endpoints**
```
GET    /health                        # Basic health check
GET    /api/v1/health/detailed        # Detailed health (DB, Redis, Celery)
GET    /api/v1/metrics                # Prometheus metrics endpoint
GET    /docs                          # OpenAPI documentation (Swagger UI)
GET    /redoc                         # Alternative API documentation
```

---

## 🔐 Security Considerations

### **1. Input Validation**
- **Target URL validation**
  - Must be valid URL format
  - Must use HTTP/HTTPS protocol
  - Whitelist allowed domains (optional)
  - Block internal IP ranges (127.0.0.1, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16)
  - Rate limit scan submissions per user

- **Scan parameter validation**
  - Sanitize all inputs
  - Validate scan type against allowed values
  - Limit scan depth and duration
  - Validate file uploads (if any)

### **2. Authentication & Authorization**
- **JWT Token Security**
  - Short access token expiry (15-30 minutes)
  - Longer refresh token expiry (7-30 days)
  - Store refresh tokens securely (database with expiry)
  - Token rotation on refresh
  - Invalidate tokens on logout

- **Role-Based Access Control (RBAC)**
  ```
  Admin:    Full access (create/read/update/delete all resources)
  Analyst:  Create scans, view all results, generate reports
  Viewer:   Read-only access to assigned scans
  ```

- **Password Security**
  - Minimum 8 characters
  - Require uppercase, lowercase, number, special character
  - Use bcrypt or argon2 for hashing
  - Implement password reset flow with time-limited tokens
  - Rate limit login attempts

### **3. Tool Isolation**
- **Docker Containerization**
  - Each scan runs in isolated container
  - No network access between containers
  - Read-only filesystem where possible
  - Resource limits (CPU, memory, disk)
  - Automatic timeout and cleanup

- **Network Segmentation**
  - Separate Docker networks for different services
  - Tool containers can't access backend directly
  - Use Docker volumes for data exchange
  - Firewall rules to restrict outbound connections

### **4. Data Protection**
- **Encryption at Rest**
  - Encrypt database backups
  - Encrypt sensitive fields (API keys, credentials)
  - Use secure key management (HashiCorp Vault, AWS KMS)

- **Encryption in Transit**
  - Enforce HTTPS for all API endpoints
  - TLS 1.3 for database connections
  - Secure WebSocket connections (WSS)

- **Sensitive Data Handling**
  - Never log passwords or tokens
  - Redact sensitive data in logs
  - Implement data retention policies
  - GDPR compliance (right to be forgotten)

### **5. Rate Limiting**
```python
# Per-user rate limits
Login attempts:    5 per 15 minutes
API requests:      100 per minute
Scan submissions:  10 per hour
Report generation: 20 per day
```

### **6. Security Headers**
```python
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'
```

### **7. Audit Logging**
- Log all authentication attempts (success/failure)
- Log all scan submissions and results
- Log all administrative actions
- Log all data access (who accessed what, when)
- Store logs securely with integrity protection

### **8. Ethical & Legal Considerations**
- **Terms of Service**
  - Users must confirm they own the target or have authorization
  - Clear usage policy and liability disclaimer
  - Age verification (18+ for security tools)

- **Scope Validation**
  - Verify ownership before scanning
  - Implement domain verification (DNS TXT record, file upload)
  - Allow-list mechanism for authorized targets
  - Reject scans to government, military, or critical infrastructure

- **Abuse Prevention**
  - Monitor for malicious usage patterns
  - Ban users who violate terms
  - Report illegal activities to authorities
  - Implement CAPTCHA for public endpoints

---

## ⚙️ Environment Variables

### **.env.example Template**
```ini
# ==============================================
# APPLICATION SETTINGS
# ==============================================
PROJECT_NAME=Cyber Watchtower API
VERSION=1.0.0
ENVIRONMENT=development  # development, staging, production
DEBUG=true
API_V1_STR=/api/v1

# ==============================================
# SERVER SETTINGS
# ==============================================
HOST=0.0.0.0
PORT=8000
WORKERS=4  # Number of Uvicorn workers

# ==============================================
# DATABASE SETTINGS
# ==============================================
DATABASE_URL=postgresql+asyncpg://cyberwatcher:secure_password@postgres:5432/cyberwatchtower
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10
DATABASE_ECHO=false  # Set to true for SQL query logging

# ==============================================
# REDIS SETTINGS
# ==============================================
REDIS_URL=redis://redis:6379/0
REDIS_PASSWORD=
REDIS_DB=0
REDIS_MAX_CONNECTIONS=50

# ==============================================
# CELERY SETTINGS
# ==============================================
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0
CELERY_TASK_TRACK_STARTED=true
CELERY_TASK_TIME_LIMIT=3600  # 1 hour max per task
CELERY_WORKER_PREFETCH_MULTIPLIER=1
CELERY_WORKER_MAX_TASKS_PER_CHILD=1000

# ==============================================
# JWT/SECURITY SETTINGS
# ==============================================
SECRET_KEY=your-super-secret-key-change-this-in-production-use-openssl-rand-hex-32
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# ==============================================
# CORS SETTINGS
# ==============================================
BACKEND_CORS_ORIGINS=["http://localhost:8080","http://localhost:3000","http://localhost:5173"]

# ==============================================
# SECURITY TOOLS PATHS (Inside containers)
# ==============================================
SQLMAP_PATH=/usr/share/sqlmap/sqlmap.py
NMAP_PATH=/usr/bin/nmap
ZAP_PATH=/zap/zap.sh
ZAP_API_KEY=
METASPLOIT_PATH=/opt/metasploit-framework/msfconsole
W3AF_PATH=/w3af/w3af_console
GOBUSTER_PATH=/usr/bin/gobuster

# ==============================================
# DOCKER SETTINGS
# ==============================================
DOCKER_HOST=unix:///var/run/docker.sock
DOCKER_NETWORK=cyberwatchtower_network
SCAN_TIMEOUT=3600  # 1 hour
CONTAINER_CPU_LIMIT=2.0  # 2 CPUs
CONTAINER_MEMORY_LIMIT=4g  # 4GB RAM

# ==============================================
# FILE STORAGE
# ==============================================
UPLOAD_DIR=/app/uploads
REPORTS_DIR=/app/reports
TEMP_DIR=/app/temp
MAX_UPLOAD_SIZE=10485760  # 10MB in bytes

# ==============================================
# EMAIL/SMTP SETTINGS
# ==============================================
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=noreply@cyberwatchtower.com
SMTP_TLS=true

# ==============================================
# MONITORING & LOGGING
# ==============================================
SENTRY_DSN=https://your-sentry-dsn@sentry.io/project-id
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_FORMAT=json  # json or text
ENABLE_METRICS=true

# ==============================================
# RATE LIMITING
# ==============================================
RATE_LIMIT_ENABLED=true
RATE_LIMIT_PER_MINUTE=100
SCAN_RATE_LIMIT_PER_HOUR=10

# ==============================================
# EXTERNAL APIS (Optional)
# ==============================================
SHODAN_API_KEY=
VIRUSTOTAL_API_KEY=
HAVEIBEENPWNED_API_KEY=

# ==============================================
# FEATURE FLAGS
# ==============================================
ENABLE_WEBSOCKETS=true
ENABLE_EMAIL_NOTIFICATIONS=true
ENABLE_WEBHOOK_NOTIFICATIONS=false
ENABLE_SCHEDULED_SCANS=false
ENABLE_CVSS_CALCULATION=true

# ==============================================
# CLEANUP & MAINTENANCE
# ==============================================
AUTO_DELETE_OLD_SCANS_DAYS=90
AUTO_DELETE_OLD_REPORTS_DAYS=30
CLEANUP_TEMP_FILES_HOURS=24
```

---

## 🛠️ Development Workflow

### **Initial Setup Checklist**
- [ ] Python 3.11+ installed
- [ ] Docker & Docker Compose installed
- [ ] PostgreSQL client installed (psql)
- [ ] Redis CLI installed (redis-cli)
- [ ] Git configured
- [ ] IDE setup (VSCode with Python extensions)
- [ ] Virtual environment created

### **Daily Development Workflow**

**1. Start Development Environment**
```bash
# Start all services
docker-compose up -d

# Check service health
docker-compose ps

# View logs
docker-compose logs -f backend
```

**2. Development Cycle**
```bash
# Activate virtual environment
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install/update dependencies
pip install -r requirements/dev.txt

# Run database migrations
alembic upgrade head

# Start FastAPI dev server (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# In another terminal, start Celery worker
celery -A app.tasks.celery_app worker --loglevel=info

# In another terminal, start Flower (Celery monitoring)
celery -A app.tasks.celery_app flower
```

**3. Testing Workflow**
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_api/test_scans.py

# Run specific test function
pytest tests/test_api/test_scans.py::test_create_scan

# Run tests in parallel
pytest -n auto
```

**4. Code Quality Checks**
```bash
# Format code with Black
black app/

# Sort imports
isort app/

# Lint with Flake8
flake8 app/

# Type checking with MyPy
mypy app/

# Security check with Bandit
bandit -r app/
```

**5. Database Operations**
```bash
# Create new migration
alembic revision --autogenerate -m "Add new column to users table"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1

# View migration history
alembic history

# Access database
psql postgresql://user:pass@localhost:5432/cyberwatchtower
```

**6. Docker Operations**
```bash
# Rebuild specific service
docker-compose build backend

# View service logs
docker-compose logs -f celery-worker

# Execute command in container
docker-compose exec backend python scripts/create_admin.py

# Clean up
docker-compose down -v  # Remove volumes too
```

### **Git Workflow**
```bash
# Create feature branch
git checkout -b feature/add-zap-integration

# Regular commits
git add .
git commit -m "feat: Add OWASP ZAP integration"

# Push to remote
git push origin feature/add-zap-integration

# Create pull request on GitHub

# After merge, cleanup
git checkout main
git pull origin main
git branch -d feature/add-zap-integration
```

### **Development Timeline (10 Weeks)**

**Week 1: Foundation**
- Setup project structure
- FastAPI basic app
- Database + Alembic
- Authentication system

**Week 2: Core Infrastructure**
- Redis + Celery setup
- First tool (Nmap) integration
- Basic API endpoints
- Unit tests setup

**Week 3: Scan Management**
- Scan CRUD operations
- Vulnerability models
- WebSocket support
- Integration tests

**Week 4: Tool Integration**
- SQLMap wrapper
- OWASP ZAP wrapper
- Result parsing
- CVSS calculation

**Week 5: Advanced Features**
- Report generation
- Email notifications
- Scheduled tasks
- More tools (w3af, Gobuster)

**Week 6: Frontend Integration**
- Connect React frontend to API
- Real-time updates
- Dashboard visualizations
- End-to-end testing

**Week 7: Testing & QA**
- Comprehensive test suite
- Load testing
- Security testing
- Bug fixes

**Week 8: Monitoring & Ops**
- Prometheus + Grafana
- ELK Stack / Loki
- Sentry integration
- Performance optimization

**Week 9: Documentation**
- API documentation
- User guide
- Deployment guide
- Video tutorials

**Week 10: Deployment**
- Production Dockerfile
- CI/CD pipeline
- Staging deployment
- Production deployment

---

## 📚 Learning Resources

### **FastAPI**
- Official Docs: https://fastapi.tiangolo.com/
- Tutorial: https://fastapi.tiangolo.com/tutorial/
- Advanced Guide: https://fastapi.tiangolo.com/advanced/

### **SQLAlchemy**
- Docs: https://docs.sqlalchemy.org/
- Async Tutorial: https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html

### **Celery**
- Docs: https://docs.celeryq.dev/
- Best Practices: https://celery.dev/docs/userguide/tasks.html

### **Docker**
- Get Started: https://docs.docker.com/get-started/
- Best Practices: https://docs.docker.com/develop/dev-best-practices/

### **Security Tools**
- Nmap: https://nmap.org/book/man.html
- SQLMap: https://github.com/sqlmapproject/sqlmap/wiki
- OWASP ZAP: https://www.zaproxy.org/docs/

---

## 🎯 Success Metrics

### **Development Metrics**
- [ ] 80%+ test coverage
- [ ] All API endpoints documented
- [ ] Sub-200ms API response time (95th percentile)
- [ ] Zero critical security vulnerabilities
- [ ] 99.9% uptime

### **Functional Metrics**
- [ ] Support 5+ security tools
- [ ] Process 100+ concurrent scans
- [ ] Generate reports in <30 seconds
- [ ] Real-time progress updates with <1s latency
- [ ] Accurate CVSS scoring

---

## 🚨 Common Issues & Troubleshooting

### **Issue: Database connection fails**
```bash
# Check if PostgreSQL is running
docker-compose ps postgres

# Check connection
psql postgresql://user:pass@localhost:5432/cyberwatchtower

# View logs
docker-compose logs postgres
```

### **Issue: Celery tasks not executing**
```bash
# Check Redis connection
redis-cli ping

# Check Celery worker status
celery -A app.tasks.celery_app inspect active

# Check Flower dashboard
# http://localhost:5555
```

### **Issue: Docker container fails to start**
```bash
# Check container logs
docker-compose logs [service-name]

# Check if port is already in use
lsof -i :8000

# Rebuild container
docker-compose build --no-cache [service-name]
```

---

## 📞 Support & Contact

For questions, issues, or contributions:
- **GitHub Issues**: [Link to repo issues]
- **Documentation**: [Link to docs]
- **Email**: support@cyberwatchtower.com

---

**Last Updated:** November 12, 2025
**Version:** 1.0.0
**Author:** Cyber Watchtower Development Team
