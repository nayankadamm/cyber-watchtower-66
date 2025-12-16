# 🚀 Quick Deployment Guide

## One-Command Setup

```bash
cd backend
./start.sh
```

That's it! The script will:
- ✅ Auto-detect Docker or Podman
- ✅ Build containers
- ✅ Start services
- ✅ Run migrations
- ✅ Verify everything works

---

## What You Get

After running `./start.sh`, you'll have:

- **Backend API** running at http://localhost:8000
- **API Documentation** at http://localhost:8000/docs
- **Celery Workers** processing background tasks
- **Database** connected to Supabase
- **Redis** connected to Redis Cloud

---

## Prerequisites

### Install Container Runtime

**Pick ONE:**

### Option 1: Docker (Recommended for Mac/Windows)
```bash
# Mac/Windows: Download Docker Desktop
https://www.docker.com/products/docker-desktop

# Linux
curl -fsSL https://get.docker.com | sh
```

### Option 2: Podman (Recommended for Linux)
```bash
# Ubuntu/Debian
sudo apt-get install podman

# Fedora
sudo dnf install podman

# Then install compose
pip3 install podman-compose
```

---

## Setup Scripts

We provide 3 scripts:

### 1. `./start.sh` - Smart Launcher ⭐ RECOMMENDED
Auto-detects Docker/Podman and runs the right setup
```bash
./start.sh
```

### 2. `./setup.sh` - Docker Setup
Explicitly use Docker
```bash
./setup.sh
```

### 3. `./setup-podman.sh` - Podman Setup
Explicitly use Podman
```bash
./setup-podman.sh
```

---

## For New Team Members

**Step 1:** Clone the repository
```bash
git clone https://github.com/nayankadamm/cyber-watchtower-66.git
cd cyber-watchtower-66/backend
```

**Step 2:** Set up environment
```bash
cp .env.example .env
# Edit .env with database credentials (ask your team lead)
```

**Step 3:** Run setup
```bash
./start.sh
```

**Step 4:** Verify
```bash
./status.sh
```

---

## Environment Variables

Create `.env` file with:

```env
# Database (Required)
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Redis (Required)
REDIS_URL=redis://host:6379/0

# Security (Required)
SECRET_KEY=your-secret-key-here

# Optional
DEBUG=True
```

**Get credentials from:**
- Team lead
- Password manager
- Slack/Email

---

## Troubleshooting

### Script not executable
```bash
chmod +x start.sh setup.sh setup-podman.sh
```

### Port 8000 already in use
```bash
# Find what's using it
sudo lsof -i :8000

# Kill it
sudo kill -9 <PID>
```

### Containers won't start
```bash
# View logs
docker compose logs
# or
podman-compose logs
```

### Reset everything
```bash
# Docker
docker compose down -v
./setup.sh

# Podman
podman-compose down -v
./setup-podman.sh
```

---

## Documentation

- **[DEPLOYMENT.md](DEPLOYMENT.md)** - Detailed deployment guide
- **[DOCKER_GUIDE.md](DOCKER_GUIDE.md)** - Docker usage guide
- **[DOCKER_VS_PODMAN.md](DOCKER_VS_PODMAN.md)** - Docker vs Podman comparison

---

## Daily Workflow

```bash
# Start services
./start.sh

# Check status
./status.sh

# View logs
docker compose logs -f
# or
podman-compose logs -f

# Stop services
docker compose down
# or
podman-compose down
```

---

## Need Help?

1. Check logs: `./status.sh`
2. Read troubleshooting section above
3. Check documentation files
4. Ask team on Slack

---

**Happy Coding! 🎉**
