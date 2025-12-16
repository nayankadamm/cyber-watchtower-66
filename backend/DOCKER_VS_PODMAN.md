# 🐳 Docker vs Podman - What's the Difference?

## Quick Comparison

| Feature | Docker | Podman |
|---------|--------|--------|
| **Architecture** | Client-server (daemon) | Daemonless |
| **Root Access** | Requires root/sudo | Can run rootless |
| **Command Compatibility** | `docker` | `podman` (alias to docker) |
| **Compose Tool** | `docker compose` | `podman-compose` |
| **Security** | Runs as root daemon | Runs as regular user |
| **Systemd Integration** | Limited | Native support |

---

## Using the Same Setup with Podman

### ✅ What Works Out of the Box

Most things are identical! You can simply replace `docker` with `podman`:

```bash
# Docker commands
docker ps
docker images
docker build -t myapp .
docker run myapp

# Podman equivalents (same syntax!)
podman ps
podman images
podman build -t myapp .
podman run myapp
```

### 🔄 Key Differences

#### 1. **Compose Command**
```bash
# Docker
docker compose up -d

# Podman
podman-compose up -d
```

#### 2. **Installation**
```bash
# Docker Compose (built-in with Docker Desktop)
# Already included

# Podman Compose (needs separate install)
pip3 install podman-compose
```

#### 3. **Socket/Daemon**
```bash
# Docker - daemon runs automatically
sudo systemctl start docker

# Podman - no daemon, but optional socket
systemctl --user start podman.socket
```

---

## Setup Options

### Option 1: Use Podman (Recommended for Linux)
```bash
chmod +x setup-podman.sh
./setup-podman.sh
```

**Advantages:**
- ✅ No root daemon required
- ✅ Better security (rootless)
- ✅ Native Linux integration
- ✅ Compatible with Docker images

### Option 2: Use Docker
```bash
chmod +x setup.sh
./setup.sh
```

**Advantages:**
- ✅ Works on Windows/Mac/Linux
- ✅ Better GUI tools (Docker Desktop)
- ✅ Larger community support
- ✅ Official support from most projects

---

## Making Docker Commands Work with Podman

### Create Alias (Recommended)
```bash
# Add to ~/.bashrc or ~/.zshrc
alias docker='podman'
alias docker-compose='podman-compose'

# Reload shell
source ~/.bashrc
```

Now you can use Docker commands directly:
```bash
docker ps
docker compose up -d
```

---

## Installation Guides

### Installing Podman

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install podman podman-compose
```

**Fedora:**
```bash
sudo dnf install podman podman-compose
```

**RHEL/CentOS 8+:**
```bash
sudo yum install podman
pip3 install podman-compose
```

**Arch Linux:**
```bash
sudo pacman -S podman podman-compose
```

### Installing Docker

**Ubuntu:**
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
```

**Mac/Windows:**
- Download [Docker Desktop](https://www.docker.com/products/docker-desktop)

---

## Which One Should You Use?

### Use Podman if:
- ✅ You're on Linux
- ✅ You want rootless containers
- ✅ You prefer daemonless architecture
- ✅ You want better security
- ✅ You're using Red Hat ecosystem

### Use Docker if:
- ✅ You're on Windows/Mac
- ✅ You want Docker Desktop GUI
- ✅ Your team already uses Docker
- ✅ You need maximum compatibility
- ✅ You want easier troubleshooting (more docs)

---

## Converting Between Docker and Podman

### From Docker to Podman

**Step 1:** Install Podman
```bash
sudo apt-get install podman
pip3 install podman-compose
```

**Step 2:** Use the Podman setup script
```bash
./setup-podman.sh
```

**Step 3:** (Optional) Create aliases
```bash
alias docker='podman'
alias docker-compose='podman-compose'
```

### From Podman to Docker

**Step 1:** Install Docker
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
```

**Step 2:** Use the Docker setup script
```bash
./setup.sh
```

No other changes needed!

---

## Compatibility Notes

### ✅ What's Compatible
- Same Dockerfile syntax
- Same docker-compose.yml format
- Same image formats
- Same registry (Docker Hub, etc.)
- Can pull/push to same registries

### ⚠️ Minor Differences

1. **Network modes**
   - Docker: `bridge` is default
   - Podman: `slirp4netns` for rootless

2. **Volume permissions**
   - Podman handles rootless volumes differently
   - May need `:Z` or `:z` for SELinux contexts

3. **Socket location**
   - Docker: `/var/run/docker.sock`
   - Podman: `/run/user/$UID/podman/podman.sock`

---

## Common Issues & Solutions

### Issue: "podman-compose: command not found"
```bash
# Solution
pip3 install --user podman-compose
export PATH="$HOME/.local/bin:$PATH"
```

### Issue: Permission denied on volumes
```bash
# Solution: Add :Z flag for SELinux
volumes:
  - ./app:/app:Z
```

### Issue: Network unreachable
```bash
# Solution: Use host network
network_mode: "host"
```

---

## Performance Comparison

Both are nearly identical in performance:
- **Image building**: ~same speed
- **Container startup**: Podman slightly faster (no daemon)
- **Runtime performance**: Identical (same OCI runtime)

---

## Our Recommendation

For **Cyber Watchtower Backend**:

🐧 **Linux users**: Use Podman
- Better security with rootless mode
- Native systemd integration
- Our `setup-podman.sh` handles everything

🪟 **Windows/Mac users**: Use Docker
- Docker Desktop provides better UX
- Easier to get started
- Our `setup.sh` handles everything

Both work perfectly! Choose based on your OS and preferences.

---

## Quick Reference

| Task | Docker | Podman |
|------|--------|--------|
| **Setup** | `./setup.sh` | `./setup-podman.sh` |
| **Start** | `docker compose up -d` | `podman-compose up -d` |
| **Stop** | `docker compose down` | `podman-compose down` |
| **Logs** | `docker compose logs -f` | `podman-compose logs -f` |
| **Restart** | `docker compose restart` | `podman-compose restart` |
| **Exec** | `docker compose exec backend bash` | `podman-compose exec backend bash` |
| **Status** | `docker ps` | `podman ps` |

---

**Both work great! Pick what suits you best! 🚀**
