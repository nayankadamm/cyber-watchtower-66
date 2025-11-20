# 🚀 Cyber Watchtower Backend - Setup Guide

Complete step-by-step guide to set up and run the backend API server.

---

## 📋 Prerequisites

Before starting, ensure you have the following installed:

- **Python 3.11+** - [Download](https://www.python.org/downloads/)
- **Docker Desktop** - [Download](https://www.docker.com/products/docker-desktop/)
- **Git** - [Download](https://git-scm.com/downloads)
- **PostgreSQL Client Tools** (optional, for manual DB access) - [Download](https://www.postgresql.org/download/)

### Verify Installation

```bash
# Check Python version
python3 --version
# Should output: Python 3.11.x or higher

# Check Docker
docker --version
docker ps
# Should show running containers list (may be empty)

# Check Git
git --version
```

---

## 📁 Step 1: Clone the Repository

```bash
# Clone the project
git clone <your-repo-url>
cd cyber-watchtower-66/backend
```

---

## 🐳 Step 2: Start Docker Services

### 2.1 Start PostgreSQL Database

```bash
# Create and start PostgreSQL container
docker run -d \
  --name cyber-watchtower-postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=cyber_watchtower \
  -p 5432:5432 \
  -v postgres_data:/var/lib/postgresql/data \
  postgres:16-alpine

# Verify it's running
docker ps | grep postgres
# Should show: cyber-watchtower-postgres ... Up ... 0.0.0.0:5432->5432/tcp
```

**Test Database Connection:**
```bash
docker exec -it cyber-watchtower-postgres psql -U postgres -d cyber_watchtower -c "SELECT version();"
# Should show PostgreSQL version
```

### 2.2 Start Redis (Message Broker)

```bash
# Create and start Redis container
docker run -d \
  --name cyber-watchtower-redis \
  -p 6379:6379 \
  -v redis_data:/data \
  redis:7-alpine

# Verify it's running
docker ps | grep redis
# Should show: cyber-watchtower-redis ... Up ... 0.0.0.0:6379->6379/tcp
```

**Test Redis Connection:**
```bash
# Install redis-cli if needed: sudo apt-get install redis-tools
redis-cli -h 127.0.0.1 -p 6379 PING
# Should output: PONG
```

---

## 🐍 Step 3: Set Up Python Virtual Environment

```bash
# Navigate to backend directory
cd /path/to/cyber-watchtower-66/backend

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate
# On Windows: venv\Scripts\activate

# Your prompt should now show (venv)
```

---

## 📦 Step 4: Install Python Dependencies

```bash
# Ensure venv is activated (you should see (venv) in prompt)
pip install --upgrade pip

# Install all required packages
pip install -r requirements.txt

# This will install:
# - FastAPI (web framework)
# - Uvicorn (ASGI server)
# - SQLAlchemy (ORM)
# - Alembic (database migrations)
# - Celery (background tasks)
# - Redis client
# - Docker SDK
# - JWT libraries
# - Password hashing (bcrypt)
# - And more...

# Verify installation
pip list | grep fastapi
pip list | grep celery
```

---

## ⚙️ Step 5: Configure Environment Variables

```bash
# Copy example environment file
cp .env.example .env

# Edit .env file (use nano, vim, or any text editor)
nano .env
```

### Required Environment Variables

```bash
# Database Configuration
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/cyber_watchtower
DB_ECHO=False

# Application Settings
DEBUG=True
API_V1_STR=/api/v1
PROJECT_NAME=Cyber Watchtower API

# Security (CHANGE IN PRODUCTION!)
SECRET_KEY=your-very-long-random-secret-key-here-change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS Origins (comma-separated)
BACKEND_CORS_ORIGINS=http://localhost:5173,http://localhost:3000,http://localhost:8080

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# Celery Configuration
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

**Generate a secure SECRET_KEY:**
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
# Copy the output and paste into .env as SECRET_KEY
```

---

## 🗄️ Step 6: Initialize Database Schema

```bash
# Ensure venv is activated
source venv/bin/activate

# Run Alembic migrations to create database tables
alembic upgrade head

# You should see output like:
# INFO  [alembic.runtime.migration] Running upgrade -> abc123, initial migration
# INFO  [alembic.runtime.migration] Running upgrade abc123 -> def456, add vulnerabilities table
```

**Verify Tables Created:**
```bash
docker exec -it cyber-watchtower-postgres psql -U postgres -d cyber_watchtower -c "\dt"

# Should list tables:
# - users
# - scans
# - vulnerabilities
# - nmap_results
# - sqlmap_results
# - alembic_version
```

---

## 🚀 Step 7: Start the Backend Services

You need to run **THREE** services in separate terminal windows:

### Terminal 1: FastAPI Backend (Port 8000)

```bash
cd /path/to/cyber-watchtower-66/backend
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Expected Output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

**Test API:**
Open browser: http://localhost:8000/docs
You should see the Swagger UI with API documentation.

### Terminal 2: Celery Worker (Background Tasks)

```bash
cd /path/to/cyber-watchtower-66/backend
source venv/bin/activate
celery -A app.celery_app worker --loglevel=info -Q scans,reports,notifications
```

**Expected Output:**
```
 -------------- celery@hostname v5.3.4 (emerald-rush)
--- ***** ----- 
-- ******* ---- Linux-x.x.x-x-generic-x86_64-with-glibc2.xx
- *** --- * --- 
- ** ---------- [config]
- ** ---------- .> app:         cyber_watchtower:0x...
- ** ---------- .> transport:   redis://localhost:6379/0
- ** ---------- .> results:     redis://localhost:6379/0
- *** --- * --- .> concurrency: 12 (prefork)
-- ******* ---- .> task events: OFF
--- ***** ----- 
 -------------- [queues]
                .> scans            exchange=scans(direct) key=scans
                .> reports          exchange=reports(direct) key=reports
                .> notifications    exchange=notifications(direct) key=notifications

[tasks]
  . app.tasks.scan_tasks.execute_scan

[INFO/MainProcess] Connected to redis://localhost:6379/0
[INFO/MainProcess] celery@hostname ready.
```

### Terminal 3: Celery Flower (Optional - Monitoring UI)

```bash
cd /path/to/cyber-watchtower-66/backend
source venv/bin/activate
celery -A app.celery_app flower --port=5555
```

**Access Flower Dashboard:**
Open browser: http://localhost:5555

---

## ✅ Step 8: Verify Everything Works

### 8.1 Test API Health

```bash
curl http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "redis": "connected"
}
```

### 8.2 Create Test User

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "Test123!@#"
  }'
```

**Expected Response:**
```json
{
  "id": 1,
  "email": "test@example.com",
  "created_at": "2025-11-20T10:00:00Z"
}
```

### 8.3 Login and Get JWT Token

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "Test123!@#"
  }'
```

**Expected Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Save the token:**
```bash
TOKEN="<paste-your-token-here>"
```

### 8.4 Create a Scan (Test Celery Integration)

```bash
curl -X POST http://localhost:8000/api/v1/scans \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_url": "http://scanme.nmap.org",
    "scan_type": "nmap"
  }'
```

**Expected Response:**
```json
{
  "id": 1,
  "target_url": "http://scanme.nmap.org",
  "scan_type": "nmap",
  "status": "pending",
  "progress": 0,
  "created_at": "2025-11-20T10:00:00Z"
}
```

**Check Celery Worker Logs:**
You should see in Terminal 2:
```
[INFO/MainProcess] Task app.tasks.scan_tasks.execute_scan[...] received
[INFO/ForkPoolWorker-1] Starting scan 1: nmap on http://scanme.nmap.org
[INFO/ForkPoolWorker-1] Launching Docker container for scan 1
```

### 8.5 Monitor Scan Progress

```bash
# Poll scan status every 5 seconds
watch -n 5 "curl -s http://localhost:8000/api/v1/scans/1 -H 'Authorization: Bearer $TOKEN' | jq '{id, status, progress}'"
```

**Status will change:**
- `pending` → `running` → `completed`

### 8.6 View Scan Results

```bash
curl -s http://localhost:8000/api/v1/scans/1 \
  -H "Authorization: Bearer $TOKEN" | jq '.'
```

### 8.7 Check Database for Vulnerabilities

```bash
docker exec -it cyber-watchtower-postgres psql -U postgres -d cyber_watchtower -c \
  "SELECT id, severity, title, port, service FROM vulnerabilities WHERE scan_id = 1;"
```

**Expected Output:**
```
 id | severity | title                        | port | service
----+----------+------------------------------+------+---------
  1 | info     | Open Port: 22/tcp (ssh)      |   22 | ssh
  2 | info     | Open Port: 80/tcp (http)     |   80 | http
```

---

## 🔧 Troubleshooting

### Issue: "Port 5432 already in use"

**Solution:** Another PostgreSQL instance is running
```bash
# Stop local PostgreSQL service
sudo systemctl stop postgresql
# Or change Docker port mapping:
docker run -d ... -p 5433:5432 ... postgres:16-alpine
# Update DATABASE_URL in .env to use port 5433
```

### Issue: "Port 6379 already in use"

**Solution:** Another Redis instance is running
```bash
# Stop local Redis service
sudo systemctl stop redis
# Or use different port:
docker run -d ... -p 6380:6379 ... redis:7-alpine
# Update REDIS_URL in .env to use port 6380
```

### Issue: "ModuleNotFoundError: No module named 'app'"

**Solution:** Virtual environment not activated or wrong directory
```bash
# Activate venv
source venv/bin/activate
# Ensure you're in backend/ directory
cd /path/to/cyber-watchtower-66/backend
```

### Issue: "Connection to database failed"

**Solution:** PostgreSQL container not running or wrong credentials
```bash
# Check if container is running
docker ps | grep postgres

# Check container logs
docker logs cyber-watchtower-postgres

# Restart container
docker restart cyber-watchtower-postgres

# Verify .env DATABASE_URL matches container settings
```

### Issue: Celery worker not picking up tasks

**Solution:** Redis connection issue or worker not started
```bash
# Test Redis connection
redis-cli -h 127.0.0.1 -p 6379 PING

# Check Celery worker logs for errors
# Restart worker with verbose logging
celery -A app.celery_app worker --loglevel=debug -Q scans
```

### Issue: "Alembic command not found"

**Solution:** Virtual environment not activated
```bash
source venv/bin/activate
pip install alembic
```

---

## 🛑 Stopping Services

### Stop Backend Services
```bash
# In each terminal running a service, press:
Ctrl + C
```

### Stop Docker Containers
```bash
# Stop containers
docker stop cyber-watchtower-postgres cyber-watchtower-redis

# Remove containers (data persists in volumes)
docker rm cyber-watchtower-postgres cyber-watchtower-redis

# Remove volumes (DELETES ALL DATA!)
docker volume rm postgres_data redis_data
```

---

## 🔄 Restarting After Shutdown

```bash
# Start Docker containers
docker start cyber-watchtower-postgres cyber-watchtower-redis

# Start backend services (3 terminals)
# Terminal 1: API
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000

# Terminal 2: Celery Worker
cd backend && source venv/bin/activate && celery -A app.celery_app worker --loglevel=info -Q scans,reports,notifications

# Terminal 3: Flower (optional)
cd backend && source venv/bin/activate && celery -A app.celery_app flower --port=5555
```

---

## 📊 Quick Start Script (Optional)

Create `start.sh` in backend directory:

```bash
#!/bin/bash
# Start all backend services

echo "🚀 Starting Cyber Watchtower Backend..."

# Start Docker containers
echo "📦 Starting PostgreSQL..."
docker start cyber-watchtower-postgres 2>/dev/null || \
docker run -d --name cyber-watchtower-postgres \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=cyber_watchtower -p 5432:5432 \
  -v postgres_data:/var/lib/postgresql/data postgres:16-alpine

echo "📦 Starting Redis..."
docker start cyber-watchtower-redis 2>/dev/null || \
docker run -d --name cyber-watchtower-redis \
  -p 6379:6379 -v redis_data:/data redis:7-alpine

sleep 3

# Activate venv
source venv/bin/activate

# Start services in background
echo "🌐 Starting FastAPI..."
uvicorn app.main:app --reload --port 8000 > /tmp/fastapi.log 2>&1 &

echo "⚙️  Starting Celery Worker..."
celery -A app.celery_app worker --loglevel=info -Q scans,reports,notifications > /tmp/celery.log 2>&1 &

sleep 2

echo "✅ All services started!"
echo ""
echo "📍 API Documentation: http://localhost:8000/docs"
echo "📍 API Health: http://localhost:8000/health"
echo ""
echo "📄 Logs:"
echo "  - FastAPI: tail -f /tmp/fastapi.log"
echo "  - Celery: tail -f /tmp/celery.log"
echo ""
echo "🛑 To stop: pkill -f uvicorn && pkill -f celery"
```

**Make it executable and run:**
```bash
chmod +x start.sh
./start.sh
```

---

## 📚 Additional Resources

- **FastAPI Documentation:** https://fastapi.tiangolo.com/
- **Celery Documentation:** https://docs.celeryq.dev/
- **SQLAlchemy Documentation:** https://docs.sqlalchemy.org/
- **Docker Documentation:** https://docs.docker.com/
- **PostgreSQL Documentation:** https://www.postgresql.org/docs/

---

## 🆘 Getting Help

If you encounter issues:

1. Check the logs:
   - FastAPI: Check terminal output or `/tmp/fastapi.log`
   - Celery: Check terminal output or `/tmp/celery.log`
   - PostgreSQL: `docker logs cyber-watchtower-postgres`
   - Redis: `docker logs cyber-watchtower-redis`

2. Verify all services are running:
   ```bash
   docker ps  # Should show postgres and redis
   ps aux | grep uvicorn  # Should show FastAPI process
   ps aux | grep celery   # Should show Celery worker
   ```

3. Test individual components:
   - Database: `docker exec -it cyber-watchtower-postgres psql -U postgres -d cyber_watchtower`
   - Redis: `redis-cli PING`
   - API: `curl http://localhost:8000/health`

4. Check the [ARCHITECTURE.md](../ARCHITECTURE.md) for system design details

5. Review error messages carefully - they usually indicate what's wrong!

---

**You're all set! 🎉**

The backend is now ready to receive API requests and process security scans asynchronously.
