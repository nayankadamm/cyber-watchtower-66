# Copilot Instructions

## Environment Setup

- **Use Docker backend container** instead of local venv for all Python/Alembic commands
  - Start services: `cd backend && docker compose up -d backend celery_worker`
  - Restart backend: `cd backend && docker compose restart backend`
  - View logs: `cd backend && docker compose logs --tail=40 backend`
  - Run Python commands: `docker exec cyber-watchtower-backend python3 ...`
  - Run Alembic migrations: `docker exec cyber-watchtower-backend alembic ...`
  - This ensures consistent environment without needing local venv

## Credentials

- **Backend API**: `http://localhost:8000`
- **Admin user email**: `admin@cyberwatchtower.com`
- **Admin user password**: `SecurePassword123!`
- **DB**: `postgresql://postgres:postgres@localhost:5432/cyber_watchtower`
- **LM Studio**: `http://ip-172-31-42-159:1234` (Tailscale VPN, resolves via MagicDNS)
  - Available model: `lfm2-8b-a1b` (LiquidAI LFM2 8B)
- **Qdrant**: `http://localhost:6333`
- **Ollama**: `http://localhost:11434`

### Quick auth token
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login -H "Content-Type: application/json" -d '{"email":"admin@cyberwatchtower.com","password":"SecurePassword123!"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
```

## Current Work: Persistent Reports Implementation

Migrating threat model and test case reports from browser localStorage to PostgreSQL.

- Plan: [.github/prompts/plan-persistentReports.prompt.md](.github/prompts/plan-persistentReports.prompt.md)
- DB: `postgresql://postgres:postgres@localhost:5432/cyber_watchtower`
- Alembic HEAD: `b0000000_merge_migrations`
