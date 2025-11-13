# 🚀 Quick Start Guide - Database Setup

## ✅ What We Have Now

```
✅ FastAPI server: http://localhost:8000
✅ PostgreSQL: localhost:5432 (standard port)
✅ Redis: localhost:6379
✅ Interactive docs: http://localhost:8000/docs
```

---

## 🔧 Quick Commands

### Start Everything:
```bash
cd backend
docker compose up -d
PYTHONPATH=$PWD:$PYTHONPATH ./venv/bin/uvicorn app.main:app --reload
```

### Stop Everything:
```bash
docker compose down
```

### Test Database:
```bash
curl http://localhost:8000/api/v1/test-db
```

### Access Database:
```bash
docker exec -it cyber-watchtower-postgres psql -U postgres -d cyber_watchtower
```

---

## 📊 Current Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Welcome message |
| `/health` | GET | Health check |
| `/api/v1/info` | GET | API information |
| `/api/v1/test-db` | GET | Test database |
| `/docs` | GET | Interactive API docs |

---

## 🎯 Next: Phase 3 - Authentication

Build:
1. Registration endpoint
2. Login endpoint (JWT)
3. Protected routes

Estimated time: 2-3 hours

---

## 🐳 Docker Services

```bash
# Status check
docker ps

# Logs
docker logs cyber-watchtower-postgres
docker logs cyber-watchtower-redis
```

---

**Status:** ✅ Phase 2 Complete!
