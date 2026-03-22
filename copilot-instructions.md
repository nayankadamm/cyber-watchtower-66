# Copilot Instructions

## Environment Setup

- **Use Docker backend container** instead of local venv for all Python/Alembic commands
  - Start services: `cd backend && docker-compose up -d postgres redis backend`
  - Run Python commands: `docker-compose exec backend python ...`
  - Run Alembic migrations: `docker-compose exec backend alembic ...`
  - This ensures consistent environment without needing local venv

## Current Work: Persistent Reports Implementation

Migrating threat model and test case reports from browser localStorage to PostgreSQL.

- Plan: [.github/prompts/plan-persistentReports.prompt.md](.github/prompts/plan-persistentReports.prompt.md)
- DB: `postgresql://postgres:postgres@localhost:5432/cyber_watchtower`
- Alembic HEAD: `b0000000_merge_migrations`
