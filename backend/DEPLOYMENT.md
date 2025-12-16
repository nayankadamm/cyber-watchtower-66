# 🚀 Cyber Watchtower Backend - Deployment Guide

## Quick Start (One Command Setup)

```bash
cd backend
chmod +x setup.sh
./setup.sh
```

That's it! The script will handle everything automatically.

---

## What You Need Before Starting

### 1. Install Docker
- **Linux**: `sudo apt-get install docker.io docker-compose-plugin`
- **Mac**: Download [Docker Desktop](https://www.docker.com/products/docker-desktop)
- **Windows**: Download [Docker Desktop](https://www.docker.com/products/docker-desktop)

### 2. Verify Installation
```bash
docker --version
docker compose version
```

### 3. Environment Variables
Make sure you have a `.env` file in the `backend/` directory with:
```env
DATABASE_URL=your_database_connection_string
REDIS_URL=your_redis_connection_string
SECRET_KEY=your_secret_key
```

---

## Deployment Options

### Option 1: Automated Setup (Recommended)
```bash
./setup.sh
```

### Option 2: Manual Setup
```bash
# 1. Create .env file
cp .env.example .env
# Edit .env with your credentials

# 2. Build and start containers
docker compose up --build -d

# 3. Run database migrations
docker compose exec backend alembic upgrade head

# 4. Check status
./status.sh
```

---

## What Gets Deployed

The setup includes:
- ✅ **FastAPI Backend** - Python web application (Port 8000)
- ✅ **Celery Worker** - Background task processor
- ✅ **Auto-migrations** - Database schema setup
- ✅ **Health checks** - API verification

---

## Accessing the Application

Once deployed, access:
- **API**: http://localhost:8000
- **Interactive Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## Common Commands

### Check Status
```bash
./status.sh
```

### View Logs
```bash
# All services
docker compose logs -f

# Backend only
docker compose logs -f backend

# Celery worker only
docker compose logs -f celery_worker
```

### Restart Services
```bash
# Restart all
docker compose restart

# Restart specific service
docker compose restart backend
```

### Stop Services
```bash
docker compose down
```

### Update After Code Changes
```bash
docker compose up --build -d
```

---

## Troubleshooting

### Container won't start
```bash
# Check logs
docker compose logs backend

# Rebuild from scratch
docker compose down
docker compose up --build -d
```

### Database connection issues
```bash
# Verify DATABASE_URL in .env
cat .env | grep DATABASE_URL

# Test connection from container
docker compose exec backend python -c "from app.database import engine; print(engine.url)"
```

### Port already in use
```bash
# Check what's using port 8000
sudo lsof -i :8000

# Or change port in docker-compose.yml
```

### Reset everything
```bash
docker compose down -v
docker system prune -a
./setup.sh
```

---

## Deployment to Production

For production deployment:

1. **Update .env for production**
   - Set `DEBUG=False`
   - Use strong `SECRET_KEY`
   - Configure proper CORS origins

2. **Use production database**
   - Use managed PostgreSQL (not local)
   - Enable SSL connections
   - Set up backups

3. **Security hardening**
   ```bash
   # Don't use host network mode in production
   # Use proper Docker networks
   # Enable HTTPS/TLS
   ```

4. **Scaling**
   ```bash
   # Scale celery workers
   docker compose up -d --scale celery_worker=3
   ```

---

## File Structure

```
backend/
├── setup.sh              # Automated setup script (START HERE)
├── status.sh             # Check deployment status
├── docker-compose.yml    # Docker services configuration
├── Dockerfile            # Container build instructions
├── .dockerignore         # Files to exclude from container
├── .env                  # Environment variables (create this)
├── .env.example          # Environment template
├── requirements.txt      # Python dependencies
├── app/                  # Application code
└── alembic/              # Database migrations
```

---

## Migration Guide (From Non-Docker Setup)

If you're migrating from a local Python setup:

1. **Stop local services**
   ```bash
   # Stop local uvicorn/celery if running
   pkill -f uvicorn
   pkill -f celery
   ```

2. **Run setup**
   ```bash
   ./setup.sh
   ```

3. **Verify data**
   - Database should already have data (using same DATABASE_URL)
   - No data loss expected

---

## Sharing with Team

To share this with your team:

1. **Commit Docker files to git**
   ```bash
   git add Dockerfile docker-compose.yml .dockerignore setup.sh status.sh
   git commit -m "Add Docker deployment setup"
   git push
   ```

2. **Share .env template** (NOT the actual .env)
   - Commit `.env.example`
   - Share credentials separately (Slack, email, password manager)

3. **Team member setup**
   ```bash
   git clone your-repo
   cd backend
   cp .env.example .env
   # Update .env with credentials
   ./setup.sh
   ```

---

## CI/CD Integration

### GitHub Actions
```yaml
name: Deploy Backend
on: [push]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Build and Deploy
        run: |
          cd backend
          ./setup.sh
```

---

## Support

If you encounter issues:
1. Check logs: `docker compose logs`
2. Verify .env file is correct
3. Ensure Docker is running
4. Check port 8000 is not in use
5. Review error messages in terminal

---

## Next Steps

After successful deployment:
- ✅ Test API endpoints at http://localhost:8000/docs
- ✅ Configure frontend to connect to http://localhost:8000
- ✅ Set up monitoring and logging
- ✅ Configure backup strategy
- ✅ Plan scaling strategy

---

**Happy Deploying! 🎉**
