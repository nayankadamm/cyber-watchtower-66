# 🏗️ Cyber Watchtower - Application Architecture

**Version:** 2.0.0  
**Last Updated:** March 22, 2026  
**Status:** Active Development (Phase 9 — AI-Enhanced Threat Analysis)

---

## 📋 Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Component Details](#component-details)
4. [AI/LLM Pipeline Architecture](#aillm-pipeline-architecture)
5. [Data Flow](#data-flow)
6. [Database Schema](#database-schema)
7. [External Dependencies](#external-dependencies)
8. [Security Architecture](#security-architecture)
9. [Deployment Architecture](#deployment-architecture)
10. [Best Practices & Improvements](#best-practices--improvements)

---

## 1. System Overview

### What is Cyber Watchtower?

**Cyber Watchtower** is an AI-enhanced automated penetration testing, threat modeling, and vulnerability management platform. It helps security teams scan applications for vulnerabilities, perform AI-driven STRIDE threat analysis, and generate security test cases using industry-standard tools and LLM-powered pipelines.

### Core Purpose
- **Automate Security Scanning**: Run Nmap, SQLMap, Nikto, and other security tools automatically
- **AI-Powered Threat Modeling**: LLM-driven component-wise STRIDE analysis with LangGraph pipeline
- **Track Vulnerabilities**: Store and categorize security issues by severity (critical, high, medium, low, info)
- **Generate Reports**: Create detailed security assessment reports with structured views
- **AI Test Case Generation**: Automatically generate security test cases from threat models
- **RAG-Enhanced Analysis**: Retrieval-Augmented Generation using OWASP, MITRE ATT&CK, CWE, and NIST knowledge bases
- **Monitor Progress**: Track scan status in real-time with live updates

### Key Features
- ✅ **Multi-Tool Support**: Nmap (network scanning), SQLMap (SQL injection), Nikto (web vulnerabilities), ZAP
- ✅ **AI Threat Modeling**: Component-wise STRIDE analysis via LangGraph pipeline with 7-stage orchestration
- ✅ **Multi-LLM Backend Support**: Ollama, LM Studio, OpenAI, Anthropic, Google Gemini, Azure OpenAI, OpenRouter, HuggingFace, Copilot
- ✅ **RAG Service**: Qdrant vector DB with security knowledge base (OWASP Top 10, MITRE ATT&CK, CWE Top 25, NIST controls)
- ✅ **Reflexion Agents**: Self-correcting AI agents for threat modeling and test case generation
- ✅ **Configurable AI Settings**: UI-driven temperature, top-p, repeat penalty, max tokens, RAG parameters
- ✅ **Test Case Generation**: AI-generated security test cases from threat models with agent-based refinement
- ✅ **Structured Analysis Reports**: Component-wise results with risk matrices, STRIDE breakdowns, and mitigation roadmaps
- ✅ **Asynchronous Processing**: Scans and AI analyses run in background without blocking API
- ✅ **Real-time Updates**: Live progress tracking with WebSocket-ready architecture
- ✅ **User Management**: JWT-based authentication with secure password hashing
- ✅ **Containerized Scans**: Each scan runs in isolated Docker container for safety
- ✅ **Normalized Database**: Separate tables for vulnerabilities, threat analyses, and scanner-specific metrics
- ✅ **RESTful API**: Clean API design following REST principles
- ✅ **Modern Frontend**: React + TypeScript with shadcn/ui components
- ✅ **Export Support**: Markdown, PDF, SVG, DrawIO, OWASP Threat Dragon JSON

---

## 2. Architecture Diagram

### High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         USER INTERACTION LAYER                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    React Frontend (Port 5173)                   │   │
│  │                                                                  │   │
│  │  Pages: Dashboard, Scans, ThreatModeler, Reports,               │   │
│  │         TestCases, Settings, Login, Register                     │   │
│  │  AI Config: localStorage-backed LLM/RAG/Agent settings          │   │
│  │  Exports: Markdown, PDF, SVG, DrawIO, OWASP Threat Dragon      │   │
│  │  UI: shadcn/ui + Tailwind CSS  |  State: TanStack Query        │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              │ HTTP/REST + JWT Bearer Token             │
│                              ▼                                          │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                        APPLICATION LAYER                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              FastAPI Backend (Port 8000)                         │   │
│  │                                                                  │   │
│  │  /api/v1/auth/*              Authentication (JWT)                │   │
│  │  /api/v1/users/*             User management                     │   │
│  │  /api/v1/scans/*             Scan CRUD + execution               │   │
│  │  /api/v1/ai/*                AI Services (threat model, tests)   │   │
│  │  /api/v1/reports/*           Reports CRUD (threat + test case)   │   │
│  │  /api/v1/threat-analysis/*   Component-wise analysis pipeline    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│         │                    │                    │                      │
│  ┌──────┴──────┐      ┌─────┴──────┐     ┌──────┴──────┐              │
│  │  Security   │      │   Celery   │     │   Docker    │              │
│  │  Module     │      │   Tasks    │     │   Service   │              │
│  │ JWT/bcrypt  │      │ Async scans│     │ Containers  │              │
│  └─────────────┘      └────────────┘     └─────────────┘              │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                          AI / LLM LAYER                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────┐   ┌──────────────────┐   ┌──────────────────┐    │
│  │ LangGraph       │   │ RAG Service      │   │ Reflexion Agents │    │
│  │ Pipeline (7     │   │ (Qdrant)         │   │                  │    │
│  │ stages, STRIDE) │←──│ OWASP, MITRE,    │   │ ThreatModel,     │    │
│  │ per component   │   │ CWE, NIST        │   │ TestCase,        │    │
│  │                 │   │ + project history │   │ ScanParser       │    │
│  └────────┬────────┘   └──────────────────┘   └──────────────────┘    │
│           │                                                             │
│  ┌────────┴────────────────────────────────────────────────────────┐   │
│  │               Unified LLM Client (9 backends)                   │   │
│  │  Ollama | LM Studio | OpenAI | Anthropic | Gemini               │   │
│  │  Azure  | OpenRouter | HuggingFace | Copilot                    │   │
│  │  Configurable: temperature, max_tokens, top_p, repeat_penalty   │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                   TASK QUEUE & ORCHESTRATION                             │
├─────────────────────────────────────────────────────────────────────────┤
│  Celery Worker ──► Redis (Port 6379) ──► Task Queues                    │
│  Queues: scans, reports, notifications                                  │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                   CONTAINER ORCHESTRATION                                │
├─────────────────────────────────────────────────────────────────────────┤
│  Scanner Containers: Nmap, SQLMap, Nikto, ZAP                           │
│  Isolated execution, auto-remove, volume-mounted results                │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                      DATA PERSISTENCE LAYER                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  PostgreSQL (Port 5432)           │  Qdrant (Port 6333)                 │
│  ─────────────────────            │  ───────────────────                 │
│  users, scans, vulnerabilities    │  security_knowledge collection      │
│  nmap_results, sqlmap_results     │  (OWASP, MITRE, CWE, NIST)         │
│  threat_reports, tc_reports       │  project_history collection         │
│  threat_analyses                  │  (past analysis embeddings)         │
│  analyzed_components              │                                     │
│  analyzed_interfaces              │  Ollama (Port 11434)                │
│  analyzed_threats                 │  ──────────────────                  │
│  analyzed_controls                │  Local LLM model serving            │
│                                   │                                     │
│  ORM: SQLAlchemy 2.0              │  Embeddings: all-MiniLM-L6-v2      │
│  Migrations: Alembic              │  (384-dim, CPU-friendly)            │
└─────────────────────────────────────────────────────────────────────────┘
```

### Simplified Data Flow Diagrams

**Security Scanning:**
```
User → Frontend → API → [Auth] → Celery Task → Docker Container
                   ↓                    ↓              ↓
              PostgreSQL ← Parse ← JSON File ← Scanner Output
```

**AI Threat Analysis:**
```
User → ThreatModeler → API → LangGraph Pipeline → Ollama/LLM
            ↓                       ↓                  ↓
     Settings (localStorage)    Qdrant (RAG)     JSON response
            ↓                       ↓                  ↓
        Reports ← PostgreSQL ← Structured Results (DB tables)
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
- Mermaid + React Flow (diagram rendering)
- jsPDF + html2canvas (PDF export)
- react-markdown + remark-gfm (markdown rendering)

**Pages:**

| Route | Page | Purpose |
|-------|------|---------|
| `/` | Dashboard | Overview of scans, vulnerability summary, statistics |
| `/scans` | Scans | List, create, and view scan details |
| `/threat-model` | ThreatModeler | AI threat modeling (legacy, agent, and component-wise modes) |
| `/reports` | Reports | Manage threat model reports with structured view support |
| `/test-cases` | TestCases | AI-generated security test cases from threat models |
| `/settings` | Settings | User profile, AI/LLM config, RAG config, agent settings |
| `/login` | Login | Authentication |
| `/register` | Register | New user registration |
| `/component-analysis` | — | Redirects to `/threat-model` (merged) |

**Frontend Library Layer (`src/lib/`):**

| File | Purpose |
|------|---------|
| `api.ts` | Core API service: JWT helpers, `authAPI`, `scansAPI`, `usersAPI` wrappers |
| `ai-settings.ts` | localStorage-backed AI config: LLM, RAG, Agent settings with get/save/reset |
| `threat-analysis-api.ts` | Typed fetch wrappers for `/api/v1/threat-analysis/` (component-wise pipeline) |
| `threat-reports.ts` | CRUD wrappers for threat model reports and test case reports |
| `component-wise-utils.ts` | Shared utilities: `generateMarkdownFromAnalysis()`, risk/severity colour maps |
| `export-utils.ts` | Export to Markdown, PDF, SVG, DrawIO, OWASP Threat Dragon JSON |
| `mermaid-to-reactflow.ts` | Client-side Mermaid → React Flow node/edge parser |
| `queryClient.ts` | TanStack Query config (5min stale, 10min GC, 1 retry) |
| `utils.ts` | `cn()` classname merge helper |

**Component Structure (`src/components/`):**

```
components/
├── AIStats.tsx                       # AI service statistics
├── ActiveScans.tsx                   # Running scan cards
├── Header.tsx                        # Navigation bar
├── MermaidDiagram.tsx                # Mermaid diagram renderer
├── NavLink.tsx                       # Navigation link component
├── ProtectedRoute.tsx                # Auth-guarded route wrapper
├── ReactFlowDiagram.tsx              # React Flow diagram renderer
├── ScanInput.tsx                     # Scan creation form
├── VulnerabilityChart.tsx            # Recharts vulnerability chart
├── VulnerabilityDetails.tsx          # Vulnerability detail view
├── VulnerabilitySummary.tsx          # Summary statistics
├── threat-analysis/
│   ├── ComponentDrawer.tsx           # Per-component STRIDE detail dialog
│   └── ComponentWiseResults.tsx      # 5-tab structured results panel
└── ui/                               # 49 shadcn/ui primitives
    ├── accordion, alert, badge, button, card, checkbox, dialog, ...
    └── slider, switch, tabs, toast, tooltip, ...
```

**Key Features:**
- Responsive design (mobile, tablet, desktop)
- Dark mode support
- Real-time scan status updates (polling)
- Form validation with Zod
- Toast notifications for user feedback
- Protected routes (redirect to login if not authenticated)
- AI settings persist to localStorage across sessions
- Structured analysis views with tabbed results (Overview, Components, Threats, Interactions, Mitigations)

**AI Settings Architecture:**

The Settings page exposes configurable AI parameters stored in `localStorage`:

| Category | Parameters | Defaults |
|----------|-----------|----------|
| **LLM Config** | temperature (0–2), maxTokens (128–32768), topP (0–1), repeatPenalty (0–3) | 0.3, 4096, 0.9, 1.2 |
| **Agent Config** | agentMaxTokens (1000–32000), maxRetries (1–10) | 8000, 3 |
| **RAG Config** | enableRag (bool), topK (1–20), maxContextChars (500–10000) | true, 5, 3000 |

These settings are consumed by ThreatModeler and TestCases pages when making API calls.

**API Integration:**
- Centralized API service (`src/lib/api.ts`)
- JWT token stored in localStorage
- Automatic token inclusion in API requests
- Error handling with user-friendly messages
- Typed API wrappers for threat analysis pipeline

---

### 3.2 Backend API (FastAPI)

**Technology Stack:**
- FastAPI 0.104.1
- Python 3.11+
- Uvicorn (ASGI server)
- SQLAlchemy 2.0 (ORM)
- Alembic (migrations)
- Pydantic v2 (validation)
- LangGraph + LangChain Core (AI pipeline orchestration)
- Qdrant Client + Sentence Transformers (RAG)
- python-jose (JWT)
- passlib + bcrypt (password hashing)
- python-multipart (file uploads)

**Architecture Pattern:**
```
app/
├── main.py                     # FastAPI entry point + RAG warmup on startup
├── database.py                 # Database connection & session management
├── celery_app.py               # Celery configuration
├── models.py                   # User model (root)
├── models/                     # SQLAlchemy ORM models
│   ├── user.py
│   ├── scan.py
│   ├── vulnerability.py
│   ├── nmap_result.py
│   ├── sqlmap_result.py
│   ├── report.py               # ThreatReportModel, TCReportModel
│   └── threat_analysis.py      # ThreatAnalysis + normalized child tables
├── schemas/                    # Pydantic request/response models
│   ├── user.py
│   ├── scan.py
│   ├── token.py
│   ├── report.py               # Report schemas
│   └── threat_analysis.py      # 15+ schemas for component-wise analysis
├── api/v1/endpoints/           # API route handlers
│   ├── auth.py                 # Login, register
│   ├── users.py                # User management
│   ├── scans.py                # Scan CRUD operations
│   ├── ai_services.py          # AI threat model, test cases, agents, streaming
│   ├── reports.py              # Threat report + test case report CRUD
│   └── threat_analysis.py      # Component-wise analysis pipeline + RAG
├── core/                       # Core utilities
│   ├── security.py             # JWT, password hashing
│   └── config.py               # Settings management
├── services/                   # Business logic
│   ├── docker_service.py       # Docker container management
│   ├── ai_service.py           # AI service utilities
│   └── ai_job_manager.py       # JSON-file-backed async job tracker
├── tasks/                      # Celery background tasks
│   └── scan_tasks.py           # Async scan execution
└── ai_modules/                 # AI/LLM module suite (see §4)
    ├── core/
    ├── knowledge/
    ├── log_analyzer/
    ├── test_case_generator/
    └── threat_modeler/
```

**Complete API Endpoint Reference:**

| Method | Endpoint | Purpose | Auth |
|--------|----------|---------|------|
| **Authentication** ||||
| POST | `/api/v1/auth/register` | Create new user | No |
| POST | `/api/v1/auth/login` | Login, get JWT token | No |
| GET | `/api/v1/users/me` | Current user info | Yes |
| **Scans** ||||
| POST | `/api/v1/scans` | Create new scan | Yes |
| GET | `/api/v1/scans` | List all scans | Yes |
| GET | `/api/v1/scans/{id}` | Get scan details | Yes |
| PUT | `/api/v1/scans/{id}` | Update scan | Yes |
| DELETE | `/api/v1/scans/{id}` | Delete scan | Yes |
| **AI Services** ||||
| GET | `/api/v1/ai/health/{service_type}` | Check AI service health | Yes |
| GET | `/api/v1/ai/models/{service_type}` | List available models | Yes |
| POST | `/api/v1/ai/validate-architecture` | Validate architecture file | Yes |
| POST | `/api/v1/ai/fix-diagram` | Fix malformed diagram | Yes |
| POST | `/api/v1/ai/threat-model` | Synchronous threat model | Yes |
| POST | `/api/v1/ai/threat-model/async` | Async threat model (FormData) | Yes |
| POST | `/api/v1/ai/threat-model/stream` | SSE streaming threat model | Yes |
| POST | `/api/v1/ai/test-cases/async` | Async test case generation | Yes |
| POST | `/api/v1/ai/generate-test-cases` | Sync test case generation | Yes |
| POST | `/api/v1/ai/generate-test-cases/stream` | SSE streaming test cases | Yes |
| POST | `/api/v1/ai/agent/threat-model` | Reflexion agent threat model | Yes |
| POST | `/api/v1/ai/agent/test-cases` | Reflexion agent test cases | Yes |
| POST | `/api/v1/ai/agent/parse-scan` | Reflexion agent scan parser | Yes |
| POST | `/api/v1/ai/agent/test-cases/from-fixed-json` | Agent test cases from JSON | Yes |
| GET | `/api/v1/ai/jobs/{job_id}` | Poll async job status | Yes |
| GET | `/api/v1/ai/agent/jobs/{job_id}` | Poll agent job status | Yes |
| POST | `/api/v1/ai/analyze-logs` | AI log analysis | Yes |
| **Reports** ||||
| POST | `/api/v1/reports/threat-models` | Create threat report | Yes |
| GET | `/api/v1/reports/threat-models` | List threat reports | Yes |
| GET | `/api/v1/reports/threat-models/{id}` | Get threat report | Yes |
| PATCH | `/api/v1/reports/threat-models/{id}` | Update threat report | Yes |
| DELETE | `/api/v1/reports/threat-models/{id}` | Delete threat report | Yes |
| DELETE | `/api/v1/reports/threat-models` | Clear all threat reports | Yes |
| POST | `/api/v1/reports/test-cases` | Create test case report | Yes |
| GET | `/api/v1/reports/test-cases` | List test case reports | Yes |
| GET | `/api/v1/reports/test-cases/{id}` | Get test case report | Yes |
| **Threat Analysis (Component-Wise)** ||||
| POST | `/api/v1/threat-analysis/run` | Start component-wise analysis | Yes |
| POST | `/api/v1/threat-analysis/stream` | SSE streaming analysis | Yes |
| GET | `/api/v1/threat-analysis/` | List all analyses | Yes |
| GET | `/api/v1/threat-analysis/{id}` | Get full analysis report | Yes |
| GET | `/api/v1/threat-analysis/{id}/components` | List analyzed components | Yes |
| GET | `/api/v1/threat-analysis/{id}/components/{name}` | Component STRIDE detail | Yes |
| GET | `/api/v1/threat-analysis/{id}/interactions` | List interface interactions | Yes |
| GET | `/api/v1/threat-analysis/{id}/threats` | List identified threats | Yes |
| GET | `/api/v1/threat-analysis/{id}/mitigations` | List mitigations | Yes |
| DELETE | `/api/v1/threat-analysis/{id}` | Delete analysis | Yes |
| GET | `/api/v1/threat-analysis/rag/status` | RAG service status | Yes |
| POST | `/api/v1/threat-analysis/rag/bootstrap` | Re-ingest security KB | Yes |
| **System** ||||
| GET | `/` | Root health check | No |
| GET | `/health` | Health endpoint | No |
| GET | `/api/v1/info` | API info | No |
| GET | `/api/v1/test-db` | Database connectivity test | No |

**Middleware:**
- CORS: Allows requests from frontend origins (localhost:5173, 3000, 8080)
- Exception handling: Catches and formats errors
- RAG warmup: On startup, ingests security KB into Qdrant in background thread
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

---

### 3.4 Docker Service

**Purpose:**
Manage Docker containers for security scanners. Each scan runs in an isolated container to prevent interference and ensure security.

**Scanner Images:**

| Scanner | Image | Status | Purpose |
|---------|-------|--------|---------|
| Nmap | `nmap-scanner:latest` | ✅ Active | Port scanning, service detection |
| SQLMap | `sqlmap:latest` | ✅ Active | SQL injection testing |
| Nessus | `nessus-scanner:latest` | 🚧 Planned | Comprehensive vuln scanning |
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

---

### 3.5 Database (PostgreSQL)

See [§6 Database Schema](#database-schema) for full table definitions.

**Connection Details:**
- Host: localhost
- Port: 5432
- Database: `cyber_watchtower`
- User: `postgres`
- Connection Pool: 5 connections, max 10 overflow
- ORM: SQLAlchemy 2.0
- Migrations: Alembic (13 migrations)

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

---

### 3.7 Vector Database (Qdrant)

**Purpose:**
Store and retrieve security knowledge embeddings for RAG-enhanced threat analysis.

**Collections:**

| Collection | Purpose | Content |
|-----------|---------|---------|
| `security_knowledge` | Static security KB | OWASP Top 10, MITRE ATT&CK, CWE Top 25, NIST controls |
| `project_history` | Past analyses | Embeddings from completed threat analyses for cross-reference |

**Configuration:**
- Port: 6333 (REST), 6334 (gRPC)
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, CPU-friendly)
- Top-K retrieval: 5 (configurable via Settings UI)
- Max context chars: 3000 (configurable via Settings UI)
- Graceful degradation: Analysis continues without RAG if Qdrant is unavailable

---

### 3.8 LLM Server (Ollama)

**Purpose:**
Serve local LLM models for threat analysis, test case generation, and log analysis.

**Configuration:**
- Port: 11434
- Docker volume: `ollama_data` (persistent model storage)
- Default model: User-selectable via ThreatModeler UI

---

## 4. AI/LLM Pipeline Architecture

### 4.1 AI Modules Structure

```
ai_modules/
├── core/
│   ├── llm_client.py               # Unified multi-backend LLM client (714 lines)
│   ├── prompt_templates.py          # Parameterised prompts for LangGraph nodes (454 lines)
│   └── rag_service.py              # RAG service backed by Qdrant (496 lines)
├── knowledge/                       # Static security knowledge base
│   ├── owasp_top10.json
│   ├── mitre_attack_techniques.json
│   ├── cwe_top25.json
│   └── nist_controls.json
├── log_analyzer/
│   └── ai_log_analyser.py          # Log analysis using LLM (366 lines)
├── test_case_generator/
│   ├── gen_tc_from_threatmodel.py   # Direct test case generation (725 lines)
│   └── tc_agent.py                  # Reflexion agents for test cases (1179 lines)
└── threat_modeler/
    ├── models.py                    # Pydantic domain models (347 lines)
    ├── architecture_validator.py    # Architecture file validation (365 lines)
    ├── diagram_parser.py            # Diagram conversion (Visio, DrawIO, images) (525 lines)
    ├── threat_analysis_graph.py     # LangGraph 7-stage pipeline (1094 lines)
    ├── threat_analysis_runner.py    # High-level orchestrator/runner (481 lines)
    └── threat_modeler_universal.py  # Legacy universal threat modeler (2467 lines)
```

### 4.2 Unified LLM Client

**File:** `ai_modules/core/llm_client.py`

Provides a single `call_llm(prompt, config)` interface that dispatches to 9 different LLM backends:

| Backend | SDK | Notes |
|---------|-----|-------|
| `ollama` | HTTP requests | Local models, default backend |
| `lmstudio` | HTTP requests | Local LM Studio server |
| `openai` | `openai` SDK | GPT-3.5/4/4o |
| `anthropic` | `anthropic` SDK | Claude models |
| `gemini` | `google-generativeai` SDK | Google Gemini |
| `azure` | `openai` SDK | Azure OpenAI deployments |
| `openrouter` | HTTP requests | Multi-provider gateway |
| `huggingface` | HTTP requests | HuggingFace Inference API |
| `copilot` | HTTP requests | GitHub Copilot |

**LLMConfig** (Pydantic model):
```python
class LLMConfig(BaseModel):
    backend: str = "ollama"
    model: str = "llama3"
    temperature: float = 0.3     # Configurable via Settings UI
    max_tokens: int = 4096       # Configurable via Settings UI
    top_p: float = 0.9           # Configurable via Settings UI
    repeat_penalty: float = 1.2  # Configurable via Settings UI
    json_mode: bool = False
```

Features:
- Guarded SDK imports (only loads what's needed)
- Retries with exponential backoff
- JSON-mode support for structured output
- Thread-safe execution

### 4.3 LangGraph Threat Analysis Pipeline

**File:** `ai_modules/threat_modeler/threat_analysis_graph.py`

A 7-stage orchestrated pipeline using LangGraph for component-wise STRIDE threat analysis:

```
           ┌──────────────────────┐
           │  Architecture Text   │
           └──────────┬───────────┘
                      ▼
        ┌─────────────────────────────┐
   1.   │    parse_architecture       │  LLM extracts components & interfaces
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   2.   │    retrieve_rag_context     │  Qdrant retrieves security KB entries
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   3.   │    analyze_components       │  Independent LLM call per component
        │    (parallel per component) │  STRIDE analysis, assets, surfaces
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   4.   │    analyze_interactions     │  LLM call per interface/data flow
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   5.   │    identify_design_flaws    │  Systemic architectural weaknesses
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   6.   │    generate_mitigations     │  Prioritised remediation roadmap
        └─────────────┬───────────────┘
                      ▼
        ┌─────────────────────────────┐
   7.   │    aggregate_report         │  Assemble ThreatAnalysisReport
        └─────────────┬───────────────┘
                      ▼
           ┌──────────────────────┐
           │  Structured Report   │
           │  (persisted to DB)   │
           └──────────────────────┘
```

**Domain Models** (`ai_modules/threat_modeler/models.py`):

| Model | Purpose |
|-------|---------|
| `ComponentType` | 15 component types (web_server, database, api_gateway, etc.) |
| `StrideCategory` | STRIDE categories (Spoofing, Tampering, etc.) |
| `RiskLevel` | Critical, High, Medium, Low, Info |
| `ArchitectureComponent` | Parsed component with type, technology, trust zone |
| `ComponentInterface` | Connection between components (protocol, encryption) |
| `Threat` | Individual threat with STRIDE category, CWE, MITRE mapping |
| `DesignFlaw` | Architectural weakness with severity |
| `Mitigation` | Remediation action with priority and effort |
| `ThreatAnalysisReport` | Aggregate report containing all results |

**Prompt Templates** (`ai_modules/core/prompt_templates.py`):

Each LangGraph node uses a parameterised prompt template that:
- Includes RAG context injection slots
- Specifies JSON output schema
- References STRIDE, MITRE ATT&CK, CWE, NIST frameworks
- Templates: `PARSE_ARCHITECTURE_PROMPT`, `ANALYZE_COMPONENT_PROMPT`, `ANALYZE_INTERACTION_PROMPT`, `IDENTIFY_DESIGN_FLAWS_PROMPT`, `GENERATE_MITIGATIONS_PROMPT`

### 4.4 RAG Service

**File:** `ai_modules/core/rag_service.py`

Retrieval-Augmented Generation service backed by Qdrant vector database:

- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions)
- **Security KB ingestion:** On startup, ingests OWASP Top 10, MITRE ATT&CK techniques, CWE Top 25, NIST controls into `security_knowledge` collection
- **Project history:** Completed analyses are indexed into `project_history` collection for cross-referencing past findings
- **Graceful degradation:** If Qdrant is unavailable, analysis proceeds without RAG context

### 4.5 Reflexion Agents

**File:** `ai_modules/test_case_generator/tc_agent.py`

Three independent self-correcting agents:

| Agent | Purpose | Flow |
|-------|---------|------|
| `ThreatModelAgent` | Generate + validate threat models | Generate → Validate → Repair loop |
| `TestCaseAgent` | Generate + validate test cases | Generate → Validate → Repair loop |
| `ScanResultParserAgent` | Parse scan output to structured JSON | Parse → Validate → Repair loop |

Each agent follows the Reflexion pattern:
1. **Generate** initial output via LLM
2. **Validate** against schema/criteria
3. **Repair** if validation fails (up to `maxRetries` attempts)

### 4.6 Threat Analysis Runner

**File:** `ai_modules/threat_modeler/threat_analysis_runner.py`

High-level orchestrator that:
1. Bootstraps RAG service if not ready
2. Creates/updates async job via `AIJobManager`
3. Invokes LangGraph pipeline with user's architecture text
4. Persists structured results to normalized DB tables
5. Indexes completed analysis in Qdrant `project_history`
6. Supports both sync `run()` and async `stream()` with SSE progress events

### 4.7 Settings → API Parameter Flow

```
┌──────────────────┐   localStorage    ┌──────────────────────┐
│ Settings Page    │ ──────────────►   │ ai-settings.ts       │
│                  │                   │ getLLMConfig()        │
│ temperature: 0.3 │                   │ getRAGConfig()        │
│ topP: 0.9        │                   │ getAgentConfig()      │
│ repeatPenalty: 1.2│                   └──────────┬───────────┘
│ maxTokens: 4096  │                              │
│ ragEnabled: true │                              ▼
│ topK: 5          │               ┌──────────────────────────┐
│ maxRetries: 3    │               │ ThreatModeler / TestCases│
└──────────────────┘               │ (reads config at call)   │
                                   └──────────┬───────────────┘
                                              │ API request body
                                              ▼
                                   ┌──────────────────────────┐
                                   │ Backend endpoint         │
                                   │ _make_llm_config()       │
                                   │ passes overrides to      │
                                   │ LLMConfig(               │
                                   │   temperature=req.temp,  │
                                   │   top_p=req.top_p, ...   │
                                   │ )                        │
                                   └──────────────────────────┘
```

---

## 5. Data Flow

### 5.1 User Registration Flow

```
User → Frontend (Register form)
         ↓
    POST /api/v1/auth/register
         ↓
    Validate email format → Check if email exists
         ↓
    Hash password with bcrypt → Create user record
         ↓
    Return user object (no password)
```

### 5.2 User Login Flow

```
User → Frontend (Login form)
         ↓
    POST /api/v1/auth/login
         ↓
    Find user by email → Verify password (bcrypt)
         ↓
    Generate JWT token (30min expiry)
         ↓
    Frontend stores token in localStorage → Redirect to dashboard
```

### 5.3 Scan Creation Flow (Async)

```
User → Frontend (Scan form: target URL, scan type)
         ↓
    POST /api/v1/scans  [JWT auth]
         ↓
    Create scan record (status=PENDING)
         ↓
    Publish Celery task: execute_scan_task.delay(scan_id)
         ↓
    Return scan object immediately (201 Created)
         ↓
    Frontend polls GET /api/v1/scans/{id} every 5 seconds

MEANWHILE (Celery Worker):
    Pick up task → Update status to RUNNING
         ↓
    Run Docker container with scanner image
         ↓
    Container writes {scan_id}_results.json
         ↓
    Worker parses results:
      - scan metrics → nmap_results / sqlmap_results table
      - vulnerabilities → vulnerabilities table
         ↓
    Update status to COMPLETED → Clean up container
```

### 5.4 Component-Wise Threat Analysis Flow

```
User → ThreatModeler (paste architecture, select "Component-Wise")
         ↓
    Read AI settings from localStorage (temperature, top_p, etc.)
         ↓
    POST /api/v1/threat-analysis/run
    {architecture_text, model, backend, domain, compliance,
     temperature, max_tokens, top_p, repeat_penalty, enable_rag}
         ↓
    Backend creates async job → Returns job_id (202 Accepted)
         ↓
    Frontend polls GET /api/v1/ai/jobs/{job_id}

MEANWHILE (Backend thread):
    1. Bootstrap RAG (if not ready)
    2. parse_architecture → LLM extracts components + interfaces
    3. retrieve_rag_context → Qdrant retrieves OWASP/MITRE/CWE/NIST
    4. analyze_components → LLM per component (STRIDE, assets, surfaces)
    5. analyze_interactions → LLM per interface (data flow threats)
    6. identify_design_flaws → systemic architectural weaknesses
    7. generate_mitigations → prioritised remediation roadmap
    8. aggregate_report → final ThreatAnalysisReport
         ↓
    Persist to DB tables:
      threat_analyses, analyzed_components,
      analyzed_interfaces, analyzed_threats, analyzed_controls
         ↓
    Index in Qdrant project_history
         ↓
    Update job status to completed

Frontend:
    Detect job completed → Fetch structured results
         ↓
    Display in ComponentWiseResults (5-tab view)
         ↓
    User saves as report → Creates ThreatReport with analysis_id
```

### 5.5 Test Case Generation Flow

```
User → TestCases page (select threat model report as input)
         ↓
    Read AI settings from localStorage
         ↓
    POST /api/v1/ai/test-cases/async  (legacy)
    or POST /api/v1/ai/agent/test-cases  (agent with reflexion)
    {threat_model content, model, temperature, max_tokens}
         ↓
    Backend creates async job → Returns job_id
         ↓
    Frontend polls job status
         ↓
    Backend generates test cases from threat model
         ↓
    Returns structured test cases (JSON)
         ↓
    Frontend displays and allows saving as TCReport
```

### 5.6 Report Management Flow

```
ThreatModeler/TestCases → Save results as report
         ↓
    POST /api/v1/reports/threat-models  or  /test-cases
    {content, analysis_id (for component-wise), metadata}
         ↓
    Reports page → List all saved reports
         ↓
    For component_wise reports:
      - "View Structured Analysis" button appears
      - If report has analysis_id → directly fetches structured data
      - If report lacks analysis_id → shows picker of available analyses
      - Opens StructuredViewDialog with ComponentWiseResults
         ↓
    Also supports: "View as Markdown" toggle, export options
```

---

## 6. Database Schema

### Entity Relationship Diagram (ERD)

```
┌─────────────────┐
│     users       │
├─────────────────┤
│ PK  id          │
│     email       │
│     hashed_pwd  │
│     is_active   │
│     created_at  │
└────────┬────────┘
         │ 1:N
    ┌────┴────┬──────────────────────┐
    ▼         ▼                      ▼
┌────────┐  ┌───────────────┐  ┌──────────────────┐
│ scans  │  │threat_reports │  │threat_analyses   │
├────────┤  ├───────────────┤  ├──────────────────┤
│PK id   │  │PK id          │  │PK id (UUID)      │
│FK user │  │FK user_id     │  │FK user_id        │
│target  │  │filename       │  │architecture_text │
│type    │  │framework      │  │domain, compliance│
│status  │  │analysis_mode  │  │model, backend    │
│progress│  │domain         │  │rag_enabled       │
│        │  │content (md)   │  │total_components  │
│        │  │analysis_id    │  │total_threats     │
│        │  │job_id, status │  │total_design_flaws│
│        │  │error          │  │report_json       │
└───┬────┘  └───────────────┘  │status, errors    │
    │                          │job_id            │
    │ 1:N        1:1 ──────────┤                  │
    ▼                          └────────┬─────────┘
┌──────────────┐                        │ 1:N
│vulnerabilities│               ┌───────┼──────────┬────────────┐
├──────────────┤               ▼        ▼          ▼            ▼
│PK id         │  ┌────────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐
│FK scan_id    │  │analyzed_       │ │analyzed_ │ │analyzed_ │ │analyzed_ │
│FK user_id    │  │components      │ │interfaces│ │threats   │ │controls  │
│severity      │  ├────────────────┤ ├──────────┤ ├──────────┤ ├──────────┤
│title         │  │PK id           │ │PK id     │ │PK id     │ │PK id     │
│description   │  │FK analysis_id  │ │FK anal_id│ │FK anal_id│ │FK anal_id│
│port, service │  │name, type      │ │source    │ │threat_id │ │control_id│
│product, ver  │  │description     │ │target    │ │title     │ │title     │
│cve_id        │  │technology      │ │protocol  │ │stride    │ │type      │
│recommend     │  │trust_zone      │ │encrypted │ │risk_level│ │status    │
└──────────────┘  │data_classif    │ │boundary  │ │affected  │ │addresses │
                  │threat_count    │ │threats   │ │cwe_id    │ │          │
    1:1           │flaw_count      │ └──────────┘ │mitre_id  │ └──────────┘
    ▼             │control_count   │              └──────────┘
┌──────────────┐  └────────────────┘
│nmap_results  │
├──────────────┤  ┌───────────────┐
│PK id         │  │ tc_reports    │
│FK scan_id(UQ)│  ├───────────────┤
│total_ports   │  │PK id          │
│open_ports    │  │FK user_id     │
│closed_ports  │  │source_label   │
│filtered      │  │model, service │
│host_status   │  │total_tests    │
│os_detection  │  │by_risk (JSON) │
└──────────────┘  │coverage       │
                  │test_cases     │
┌──────────────┐  │content (md)   │
│sqlmap_results│  │job_id, status │
├──────────────┤  └───────────────┘
│PK id         │
│FK scan_id(UQ)│
│db_type       │
│db_version    │
│injection_type│
│vuln_params   │
│payloads      │
└──────────────┘
```

### Table Definitions

#### threat_analyses
```sql
id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4()
user_id             INTEGER REFERENCES users(id)
architecture_text   TEXT NOT NULL
domain              VARCHAR
compliance          VARCHAR
model               VARCHAR
backend             VARCHAR
rag_enabled         BOOLEAN DEFAULT TRUE
total_components    INTEGER DEFAULT 0
total_threats       INTEGER DEFAULT 0
total_design_flaws  INTEGER DEFAULT 0
report_json         JSON
status              VARCHAR(20) -- running, completed, partial, failed
errors              JSON
created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
job_id              VARCHAR

INDEX: user_id, status
```

#### analyzed_components
```sql
id                  SERIAL PRIMARY KEY
analysis_id         UUID REFERENCES threat_analyses(id) ON DELETE CASCADE
name                VARCHAR NOT NULL
comp_type           VARCHAR
description         TEXT
technology          VARCHAR
trust_zone          VARCHAR
data_classification VARCHAR
threat_count        INTEGER DEFAULT 0
flaw_count          INTEGER DEFAULT 0
control_count       INTEGER DEFAULT 0

INDEX: analysis_id
```

#### analyzed_interfaces
```sql
id                      SERIAL PRIMARY KEY
analysis_id             UUID REFERENCES threat_analyses(id) ON DELETE CASCADE
source_component        VARCHAR NOT NULL
target_component        VARCHAR NOT NULL
protocol                VARCHAR
encryption              BOOLEAN DEFAULT FALSE
trust_boundary_crossed  BOOLEAN DEFAULT FALSE
threat_count            INTEGER DEFAULT 0

INDEX: analysis_id
```

#### analyzed_threats
```sql
id                  SERIAL PRIMARY KEY
analysis_id         UUID REFERENCES threat_analyses(id) ON DELETE CASCADE
threat_id           VARCHAR
title               VARCHAR NOT NULL
stride_category     VARCHAR(50)     -- Spoofing, Tampering, etc.
risk_level          VARCHAR(50)     -- Critical, High, Medium, Low, Info
affected_components JSON
cwe_id              VARCHAR
mitre_technique_id  VARCHAR

INDEX: analysis_id, stride_category, risk_level
```

#### analyzed_controls
```sql
id                  SERIAL PRIMARY KEY
analysis_id         UUID REFERENCES threat_analyses(id) ON DELETE CASCADE
control_id          VARCHAR
title               VARCHAR NOT NULL
control_type        VARCHAR
implementation_status VARCHAR
addresses_threats   JSON

INDEX: analysis_id
```

#### threat_reports
```sql
id                  SERIAL PRIMARY KEY
user_id             INTEGER REFERENCES users(id)
filename            VARCHAR
framework           VARCHAR
framework_label     VARCHAR
analysis_mode       VARCHAR         -- "component_wise" or "legacy"
domain              VARCHAR
compliance          VARCHAR
model               VARCHAR
service             VARCHAR
timestamp           VARCHAR
content             TEXT            -- Markdown content
job_id              VARCHAR
status              VARCHAR
error               TEXT
source_architecture TEXT
analysis_id         VARCHAR         -- Links to threat_analyses.id (nullable)
created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()

INDEX: user_id, analysis_id
```

#### tc_reports
```sql
id                  SERIAL PRIMARY KEY
user_id             INTEGER REFERENCES users(id)
source_label        VARCHAR
model               VARCHAR
service             VARCHAR
timestamp           VARCHAR
total_tests         INTEGER
by_risk             JSON
coverage            TEXT
test_cases          JSON
summary             TEXT
meta                JSON
content             TEXT
job_id              VARCHAR
status              VARCHAR
error               TEXT
raw_output          TEXT
created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()

INDEX: user_id
```

#### users
```sql
id              SERIAL PRIMARY KEY
email           VARCHAR UNIQUE NOT NULL
hashed_password VARCHAR NOT NULL
is_active       BOOLEAN DEFAULT TRUE
created_at      TIMESTAMP WITH TIME ZONE DEFAULT NOW()
```

#### scans
```sql
id            SERIAL PRIMARY KEY
user_id       INTEGER REFERENCES users(id) ON DELETE CASCADE
target_url    VARCHAR NOT NULL
scan_type     VARCHAR(20) NOT NULL  -- nmap, sqlmap, zap, nikto, nessus, full
status        VARCHAR(20) NOT NULL  -- pending, running, completed, failed
progress      INTEGER DEFAULT 0
container_id  VARCHAR
result        JSON
created_at    TIMESTAMP WITH TIME ZONE DEFAULT NOW()
started_at    TIMESTAMP WITH TIME ZONE
completed_at  TIMESTAMP WITH TIME ZONE

INDEX: user_id, status
```

#### vulnerabilities (One scan → Many)
```sql
id              SERIAL PRIMARY KEY
scan_id         INTEGER REFERENCES scans(id) ON DELETE CASCADE
user_id         INTEGER REFERENCES users(id) ON DELETE CASCADE
severity        VARCHAR(20) NOT NULL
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

#### nmap_results (One scan → One)
```sql
id                  SERIAL PRIMARY KEY
scan_id             INTEGER UNIQUE REFERENCES scans(id) ON DELETE CASCADE
total_ports_scanned INTEGER
open_ports          INTEGER
closed_ports        INTEGER
filtered_ports      INTEGER
host_status         VARCHAR(20)
os_detection        VARCHAR(500)
created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
```

#### sqlmap_results (One scan → One)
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
```

### Migration History (Alembic)

| # | Migration | Purpose |
|---|-----------|---------|
| 1 | `000_create_users_table` | Initial users table |
| 2 | `d2b469276391_create_scans_table` | Scans table |
| 3 | `9f791bd4b571_add_container_id_and_result` | Container tracking |
| 4 | `76746df905f2_remove_result_column` | Remove old result column |
| 5 | `d25ab17ed946_add_vulnerabilities_and_scanner_results` | Normalized vuln tables |
| 6 | `a3950a0caff1_add_sqlmap_results_table` | SQLMap results |
| 7 | `4c38cda03a1c_add_threat_reports_and_tc_reports` | Report tables |
| 8 | `b0000000_merge_migrations` | Merge heads |
| 9 | `c0000001_add_threat_analysis_tables` | Threat analysis + child tables |
| 10 | `d0000000_merge_threat_reports_and_analysis_heads` | Merge heads |
| 11 | `e0000001_add_missing_columns_to_analyzed_components` | Component columns |
| 12 | `e0000002_fix_varchar_length_stride_category_and_risk_level` | Fix column widths |
| 13 | `e0000003_add_analysis_id_to_threat_reports` | Link reports → analyses |

### Key Design Decisions

1. **Normalized Threat Analysis** — Structured DB tables for components, interfaces, threats, and controls instead of monolithic JSON. Enables querying: "Show all HIGH risk threats across analyses."

2. **UUID for Analysis IDs** — `threat_analyses.id` uses UUID to avoid collision and enable cross-referencing from reports via `analysis_id` foreign key.

3. **Dual Storage** — Component-wise results stored both as normalized tables AND as `report_json` (full JSON backup in threat_analyses). Reports store markdown in `content` with `analysis_id` linking to structured data.

4. **Cascade Deletes** — Delete user → cascades to scans, vulnerabilities, reports. Delete analysis → cascades to components, interfaces, threats, controls.

---

## 7. External Dependencies

### 7.1 Infrastructure Services

| Service | Version | Purpose | Port | Status |
|---------|---------|---------|------|--------|
| PostgreSQL | 16-alpine | Primary relational database | 5432 | ✅ Running |
| Redis | 7-alpine | Celery broker & cache | 6379 | ✅ Running |
| Ollama | latest | Local LLM model serving | 11434 | ✅ Running |
| Qdrant | latest | Vector database for RAG | 6333, 6334 | ✅ Running |
| Docker Engine | Latest | Scanner container orchestration | Unix socket | ✅ Running |

### 7.2 Python Dependencies (Backend)

**Core:**
- `fastapi==0.104.1` - Web framework
- `uvicorn[standard]==0.24.0` - ASGI server
- `sqlalchemy==2.0.23` - ORM
- `alembic==1.13.0` - Database migrations
- `pydantic` + `pydantic-settings` - Data validation & config

**Authentication:**
- `python-jose[cryptography]==3.3.0` - JWT encoding/decoding
- `passlib[bcrypt]==1.7.4` - Password hashing
- `python-multipart==0.0.6` - Form data parsing
- `email-validator==2.3.0` - Email validation
- `bcrypt==3.2.2` - Bcrypt backend

**Database & Infrastructure:**
- `psycopg2-binary==2.9.9` - PostgreSQL driver
- `celery==5.3.4` - Distributed task queue
- `redis==5.0.1` - Redis client
- `flower==2.0.1` - Celery monitoring (optional)
- `docker==7.1.0` - Docker Python SDK

**AI / LLM:**
- `langgraph>=0.2.0` - Pipeline orchestration
- `langchain-core>=0.3.0` - LangChain abstractions
- `qdrant-client>=1.12.0` - Qdrant vector DB client
- `sentence-transformers>=3.0.0` - Embedding models
- `openai>=1.30.0` - OpenAI / Azure OpenAI SDK
- `anthropic>=0.40.0` - Anthropic Claude SDK
- `google-generativeai>=0.8.0` - Google Gemini SDK
- `requests>=2.31.0` - HTTP client for Ollama/LMStudio

**Document Processing:**
- `python-pptx>=0.6.21` - PowerPoint parsing
- `python-docx>=0.8.11` - Word document parsing
- `reportlab>=4.0.0` - PDF generation
- `markdown>=3.5.0` - Markdown processing
- `vsdx>=0.5.10` - Visio file parsing
- `pillow>=10.0.0` - Image processing

### 7.3 JavaScript Dependencies (Frontend)

**Core:**
- `react`, `react-dom` - UI library
- `typescript` - Type safety
- `vite`, `@vitejs/plugin-react-swc` - Build tooling

**Routing & State:**
- `react-router-dom` - Client-side routing
- `@tanstack/react-query` - Data fetching & caching

**UI Components:**
- `@radix-ui/*` - Accessible component primitives (shadcn/ui)
- `lucide-react` - Icon library
- `tailwindcss`, `tailwind-merge`, `class-variance-authority` - Styling

**Diagrams & Visualization:**
- `mermaid` - Diagram rendering
- `@xyflow/react` (React Flow) - Interactive node graphs
- `recharts` - Charts

**Markdown & Export:**
- `react-markdown`, `remark-gfm` - Markdown rendering
- `jspdf`, `html2canvas` - PDF export

**Forms & Validation:**
- `react-hook-form`, `zod`, `@hookform/resolvers` - Form management

**Utilities:**
- `date-fns` - Date manipulation
- `clsx` - Conditional classes

---

## 8. Security Architecture

### 8.1 Authentication & Authorization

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
6. Backend validates token on protected routes
```

**Security Features:**
- ✅ **Token Expiration:** 30-minute lifetime (configurable)
- ✅ **Signed Tokens:** HMAC-SHA256 prevents tampering
- ❌ **Refresh Tokens:** Not implemented (future)
- ❌ **Token Revocation:** Not implemented (future)

### 8.2 Password Security

- Algorithm: bcrypt with salt (12 rounds)
- Salt: Automatically generated per password
- Rainbow table resistant

### 8.3 API Security

- ✅ **Pydantic Schemas:** All API inputs validated with type checking
- ✅ **SQLAlchemy ORM:** Parameterized queries (SQL injection protection)
- ✅ **React Escaping:** Automatic HTML escaping (XSS protection)
- ✅ **CORS Whitelist:** localhost:5173, localhost:3000, localhost:8080
- ⚠️ **JWT in Header:** Not vulnerable to CSRF (no cookies)

### 8.4 Container Security

- ✅ **Separate Containers:** Each scan in isolated container
- ✅ **Auto-Remove:** Containers deleted after scan
- ✅ **Volume Restrictions:** Only /tmp/scan_output mounted
- ❌ **Read-Only Root:** Not implemented (future)
- ❌ **Resource Limits:** CPU/memory limits (future)

### 8.5 AI Security Considerations

- ✅ **Input Validation:** Architecture text validated before LLM processing
- ✅ **Parameter Bounds:** temperature (0–2), top_p (0–1), max_tokens (128–32768), repeat_penalty (0–3) validated on both frontend and backend
- ✅ **Local LLM Option:** Ollama runs locally, no data sent externally
- ⚠️ **Prompt Injection:** Architecture text passed directly to LLM — sanitization recommended
- ⚠️ **RAG Content Trust:** Static KB is curated, but project_history ingests user-generated content

### 8.6 Data Protection

- ✅ **Passwords:** Hashed with bcrypt (never stored plain text)
- ✅ **JWT Secret:** Stored in .env file (not in code)
- ✅ **User Isolation:** Users can only see their own data
- ✅ **Cascade Deletes:** Deleting user removes all their data
- ⚠️ **AI Config in localStorage:** Settings readable by browser extensions

---

## 9. Deployment Architecture

### 9.1 Current Development Setup (Docker Compose)

```
┌─────────────────────────────────────────────────────────┐
│              Developer Machine (Local)                   │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Frontend (Vite Dev Server)     http://localhost:5173    │
│  Backend (Uvicorn in Docker)    http://localhost:8000    │
│  Celery Worker (Docker)         Background tasks         │
│                                                          │
│  PostgreSQL (Docker)            Port 5432               │
│  Redis (Docker)                 Port 6379               │
│  Ollama (Docker)                Port 11434              │
│  Qdrant (Docker)                Port 6333, 6334         │
│                                                          │
│  Volumes: postgres_data, redis_data,                    │
│           ollama_data, qdrant_data                       │
└─────────────────────────────────────────────────────────┘
```

**Docker Compose Services:**

| Service | Build/Image | Network | Purpose |
|---------|-------------|---------|---------|
| `backend` | `./Dockerfile` | host | FastAPI + Uvicorn |
| `celery_worker` | `./Dockerfile` | host | Celery background worker |
| `ollama` | `ollama/ollama:latest` | host | LLM model server |
| `qdrant` | `qdrant/qdrant:latest` | host | Vector database |
| `postgres` | `postgres:16-alpine` | host | Relational database |
| `redis` | `redis:7-alpine` | host | Message broker |

### 9.2 Recommended Production Architecture

```
CDN (CloudFlare)
       │ HTTPS
       ▼
Load Balancer (Nginx / ALB)
       │
  ┌────┴─────────────────────┐
  ▼                          ▼
Frontend (S3 + CDN)    Backend API (3+ instances)
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        Celery Workers   PostgreSQL      Redis
        (auto-scaling)   (RDS/managed)   (managed)
              │                              │
       ┌──────┴──────┐                 ┌─────┴─────┐
       ▼             ▼                 ▼           ▼
   Ollama/GPU    Qdrant             Scanner    Docker
   LLM Server   (managed)         Registry   Containers
```

---

## 10. Best Practices & Improvements

### 10.1 Current Issues & Technical Debt

**Security:**
- [ ] HTTPS/TLS in production
- [ ] Token refresh mechanism
- [ ] Rate limiting
- [ ] Prompt injection sanitization for LLM inputs

**Performance:**
- [ ] WebSocket for real-time updates (replace polling)
- [ ] API pagination for large result sets
- [ ] Redis caching layer for frequently accessed data
- [ ] RAG config (topK, maxContextChars) not yet wired to backend (frontend-only)

**Reliability:**
- [ ] Retry logic for failed scans with exponential backoff
- [ ] Health check endpoints for all services
- [ ] Graceful shutdown handling

**Testing:**
- [ ] Unit tests (pytest for backend, Vitest for frontend)
- [ ] Integration tests for AI pipeline
- [ ] E2E tests (Playwright)
- [ ] CI/CD pipeline (GitHub Actions)

### 10.2 Recommended Improvements

**High Priority:**
1. HTTPS/TLS + HSTS
2. Rate limiting (slowapi)
3. Token refresh + revocation
4. Wire RAG topK/maxContextChars to backend
5. WebSocket for scan/analysis progress

**Medium Priority:**
1. Prompt injection defenses
2. Database query optimization + profiling
3. Container resource limits + image scanning
4. Caching layer (Redis)

**Low Priority:**
1. Multi-tenancy (organizations, RBAC)
2. Scheduled/recurring scans
3. Advanced analytics dashboards
4. Microservice decomposition

---

## 11. Summary

### System Strengths
✅ **Modern Tech Stack** — FastAPI, React, TypeScript, LangGraph, Qdrant  
✅ **AI-Enhanced Threat Analysis** — Component-wise STRIDE with RAG context  
✅ **Multi-LLM Support** — 9 backends with unified client interface  
✅ **Configurable AI Settings** — UI-driven LLM/RAG/Agent parameters  
✅ **Async Architecture** — Non-blocking scans and AI analyses  
✅ **Container Isolation** — Safe execution of security tools  
✅ **Normalized Database** — Structured threat analysis results  
✅ **Comprehensive Export** — Markdown, PDF, SVG, DrawIO, OWASP Threat Dragon  
✅ **Type Safety** — Pydantic + TypeScript catch errors early  
✅ **RESTful API** — Clean, predictable 50+ endpoints  

### Areas for Improvement
⚠️ **Security Hardening** — HTTPS, rate limiting, prompt injection defense  
⚠️ **Real-time Updates** — WebSocket instead of polling  
⚠️ **Testing** — Automated test coverage needed  
⚠️ **RAG Backend Wiring** — topK/maxContextChars UI config not yet sent to backend  
⚠️ **Production Readiness** — CI/CD, secrets management, monitoring  

---

## Glossary

- **API**: Application Programming Interface
- **bcrypt**: Password hashing algorithm
- **Celery**: Distributed task queue for background jobs
- **CORS**: Cross-Origin Resource Sharing
- **CWE**: Common Weakness Enumeration
- **Docker**: Containerization platform for isolated execution
- **FastAPI**: Modern Python web framework
- **JWT**: JSON Web Token for secure authentication
- **LangGraph**: Framework for orchestrating multi-step LLM pipelines
- **LLM**: Large Language Model (AI text generation)
- **MITRE ATT&CK**: Adversarial tactics, techniques & common knowledge framework
- **NIST**: National Institute of Standards and Technology
- **Ollama**: Local LLM model server
- **ORM**: Object-Relational Mapping (SQLAlchemy)
- **OWASP**: Open Web Application Security Project
- **PostgreSQL**: Relational database for persistent storage
- **Pydantic**: Data validation library for Python
- **Qdrant**: Vector database for similarity search
- **RAG**: Retrieval-Augmented Generation (enhancing LLM with relevant context)
- **Redis**: In-memory data store used as message broker
- **Reflexion Agent**: Self-correcting AI agent (generate → validate → repair)
- **shadcn/ui**: React component library built on Radix primitives
- **STRIDE**: Threat taxonomy (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege)
- **Tailwind CSS**: Utility-first CSS framework
- **TanStack Query**: Data fetching library for React
- **Uvicorn**: ASGI server that runs FastAPI
- **Vite**: Frontend build tool

---

**End of Architecture Document**

*For questions or updates, please create an issue in the repository.*
