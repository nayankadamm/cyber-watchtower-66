# Cyber Watchtower

Automated penetration testing and vulnerability management platform.

## Overview

Cyber Watchtower is a comprehensive security scanning platform that automates vulnerability detection and management. The system integrates multiple security tools including Nmap and SQLMap to perform thorough security assessments.

## Project Structure

```
cyber-watchtower-66/
├── frontend/          # React + TypeScript UI
└── backend/           # FastAPI + Celery + PostgreSQL
```

## Prerequisites

**Backend:**
- Python 3.11+
- Docker Desktop
- PostgreSQL (via Docker)
- Redis (via Docker)

**Frontend:**
- Node.js 18+
- npm or bun

## Quick Start

### Backend Setup

1. **Start Docker Services**
   ```bash
   # PostgreSQL
   docker run -d --name cyber-watchtower-postgres \
     -e POSTGRES_USER=postgres \
     -e POSTGRES_PASSWORD=postgres \
     -e POSTGRES_DB=cyber_watchtower \
     -p 5432:5432 \
     postgres:16-alpine

   # Redis
   docker run -d --name cyber-watchtower-redis \
     -p 6379:6379 \
     redis:7-alpine
   ```

2. **Setup Python Environment**
   ```bash
   cd backend
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

4. **Initialize Database**
   ```bash
   alembic upgrade head
   ```

5. **Start Services** (3 terminals)
   ```bash
   # Terminal 1: API Server
   uvicorn app.main:app --reload --port 8000

   # Terminal 2: Celery Worker
   celery -A app.celery_app worker --loglevel=info -Q scans

   # Terminal 3: Flower (optional)
   celery -A app.celery_app flower --port=5555
   ```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Access the application at http://localhost:5173

## Features

- **Automated Scanning**: Nmap and SQLMap integration
- **Real-time Monitoring**: Live scan progress tracking
- **Vulnerability Management**: Severity-based categorization
- **Docker Integration**: Isolated scan execution
- **Modern UI**: React + TypeScript + shadcn/ui

## API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Technologies

**Frontend:**
- React 18 + TypeScript
- Vite
- TailwindCSS + shadcn/ui
- TanStack Query
- React Router

**Backend:**
- FastAPI
- SQLAlchemy + PostgreSQL
- Celery + Redis
- Docker SDK
- Alembic (migrations)

## Documentation

- [Backend Setup Guide](./backend/SETUP.md) - Detailed backend installation
- [Architecture](./ARCHITECTURE.md) - System design and architecture
- [Project Progress](./PROJECT_PROGRESS.md) - Development status

## Troubleshooting

**Port conflicts:**
```bash
# Check what's using a port
sudo lsof -i :8000
sudo lsof -i :5432
```

**Docker issues:**
```bash
# Restart containers
docker restart cyber-watchtower-postgres cyber-watchtower-redis

# View logs
docker logs cyber-watchtower-postgres
```

**Database issues:**
```bash
# Reset database
alembic downgrade base
alembic upgrade head
```

For detailed troubleshooting, see [backend/SETUP.md](./backend/SETUP.md).
