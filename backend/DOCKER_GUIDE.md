# 🐳 Docker Setup Guide

## Quick Start

### Option 1: Using the start script (Recommended)
```bash
cd backend
./docker-start.sh
```

### Option 2: Manual steps
```bash
cd backend

# Build and start all containers
docker-compose up --build -d

# Run database migrations
docker-compose exec backend alembic upgrade head
```

## What Gets Dockerized?

The following services run in Docker containers:

1. **PostgreSQL Database** - Port 5432
2. **Redis** - Port 6379
3. **FastAPI Backend** - Port 8000
4. **Celery Worker** - Background task processing

## Useful Commands

### View logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend
docker-compose logs -f postgres
docker-compose logs -f celery_worker
```

### Stop services
```bash
# Stop all containers
docker-compose down

# Stop and remove volumes (⚠️ deletes data)
docker-compose down -v
```

### Restart a service
```bash
docker-compose restart backend
```

### Access container shell
```bash
# Backend container
docker-compose exec backend bash

# PostgreSQL
docker-compose exec postgres psql -U postgres -d cyber_watchtower
```

### Rebuild after code changes
```bash
docker-compose up --build -d
```

### Run database migrations
```bash
docker-compose exec backend alembic upgrade head
```

### Create new migration
```bash
docker-compose exec backend alembic revision --autogenerate -m "Your message"
```

## Environment Variables

Make sure you have a `.env` file in the backend directory. Copy from `.env.example`:

```bash
cp .env.example .env
```

For Docker, the DATABASE_URL and REDIS_URL will use container hostnames:
- `postgresql://postgres:postgres@postgres:5432/cyber_watchtower`
- `redis://redis:6379/0`

## Troubleshooting

### Container won't start
```bash
# Check logs
docker-compose logs backend

# Check if ports are in use
sudo lsof -i :8000
sudo lsof -i :5432
```

### Database connection issues
```bash
# Check if postgres is healthy
docker-compose ps

# Verify database is accessible
docker-compose exec postgres pg_isready -U postgres
```

### Reset everything
```bash
# Stop and remove all containers and volumes
docker-compose down -v

# Start fresh
./docker-start.sh
```

## Development Workflow

1. **Make code changes** - Changes are reflected immediately due to volume mounts
2. **Backend automatically reloads** - Thanks to `--reload` flag in uvicorn
3. **For dependency changes** - Rebuild: `docker-compose up --build -d`
4. **For database schema changes** - Create and run migrations

## Production Considerations

For production, you should:

1. Remove `--reload` from the uvicorn command
2. Use environment-specific `.env` files
3. Set proper `SECRET_KEY`
4. Configure proper CORS origins
5. Use managed databases instead of containerized ones
6. Set up proper logging and monitoring
7. Use docker secrets for sensitive data

## API Access

Once running, access:
- **API Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **API Base**: http://localhost:8000/api/v1

## Next Steps

1. Ensure frontend can connect to `http://localhost:8000`
2. Test scanner containers integration
3. Set up monitoring with Flower for Celery tasks
4. Configure proper backup strategy for PostgreSQL data
