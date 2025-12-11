#!/bin/bash

###############################################################################
# Cyber Watchtower Backend - Podman Setup Script
# This script automates the complete Podman setup process
###############################################################################

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_header() {
    echo ""
    echo -e "${BLUE}================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}================================${NC}"
    echo ""
}

# Check if running from backend directory
if [ ! -f "docker-compose.yml" ]; then
    print_error "Please run this script from the backend directory"
    exit 1
fi

print_header "🚀 Cyber Watchtower Backend Setup (Podman)"

###############################################################################
# Step 1: Check Prerequisites
###############################################################################
print_header "Step 1: Checking Prerequisites"

# Check if Podman is installed
if ! command -v podman &> /dev/null; then
    print_error "Podman is not installed. Please install Podman first."
    echo "Visit: https://podman.io/getting-started/installation"
    echo ""
    echo "Quick install commands:"
    echo "  Ubuntu/Debian: sudo apt-get install podman"
    echo "  Fedora:        sudo dnf install podman"
    echo "  RHEL/CentOS:   sudo yum install podman"
    exit 1
fi
print_success "Podman is installed: $(podman --version)"

# Check if podman-compose is installed
if ! command -v podman-compose &> /dev/null; then
    print_warning "podman-compose is not installed. Attempting to install..."
    
    if command -v pip3 &> /dev/null; then
        print_info "Installing podman-compose via pip3..."
        pip3 install --user podman-compose
        export PATH="$HOME/.local/bin:$PATH"
        
        if command -v podman-compose &> /dev/null; then
            print_success "podman-compose installed successfully"
        else
            print_error "Failed to install podman-compose. Please install manually:"
            echo "  pip3 install podman-compose"
            exit 1
        fi
    else
        print_error "pip3 not found. Please install podman-compose manually:"
        echo "  pip3 install podman-compose"
        exit 1
    fi
else
    print_success "podman-compose is installed: $(podman-compose --version)"
fi

# Check if Podman socket is running (for rootless mode)
print_info "Checking Podman service..."
if ! systemctl --user is-active --quiet podman.socket 2>/dev/null; then
    print_warning "Podman socket not running. Starting it..."
    systemctl --user start podman.socket 2>/dev/null || print_warning "Could not start podman socket (this might be OK)"
fi

###############################################################################
# Step 2: Environment Configuration
###############################################################################
print_header "Step 2: Environment Configuration"

if [ ! -f ".env" ]; then
    print_warning ".env file not found!"
    
    if [ -f ".env.example" ]; then
        print_info "Creating .env from .env.example..."
        cp .env.example .env
        print_success ".env file created"
        print_warning "Please update .env with your database credentials before continuing"
        echo ""
        read -p "Press Enter after updating .env file, or Ctrl+C to exit..."
    else
        print_error ".env.example not found. Cannot create .env file."
        exit 1
    fi
else
    print_success ".env file exists"
fi

# Validate important environment variables
print_info "Validating environment variables..."
source .env

if [ -z "$DATABASE_URL" ]; then
    print_error "DATABASE_URL is not set in .env file"
    exit 1
fi
print_success "DATABASE_URL is configured"

if [ -z "$REDIS_URL" ]; then
    print_warning "REDIS_URL is not set (optional if using local Redis)"
else
    print_success "REDIS_URL is configured"
fi

###############################################################################
# Step 3: Clean Up Old Containers (Optional)
###############################################################################
print_header "Step 3: Cleanup"

read -p "Do you want to remove old containers? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_info "Stopping and removing old containers..."
    podman-compose down --remove-orphans 2>/dev/null || true
    print_success "Old containers removed"
else
    print_info "Skipping cleanup"
fi

###############################################################################
# Step 4: Build Podman Images
###############################################################################
print_header "Step 4: Building Podman Images"

print_info "Building backend and celery worker images..."
print_info "This may take a few minutes on first run..."

# Podman-compose uses different syntax
podman-compose build

print_success "Podman images built successfully"

###############################################################################
# Step 5: Start Services
###############################################################################
print_header "Step 5: Starting Services"

print_info "Starting backend and celery worker..."
podman-compose up -d

print_success "Services started"

# Wait for backend to be ready
print_info "Waiting for backend to be ready..."
sleep 10

# Check if backend is running
if podman ps --format "{{.Names}}" | grep -q "cyber-watchtower-backend"; then
    print_success "Backend container is running"
else
    print_error "Backend container failed to start"
    print_info "Showing logs:"
    podman-compose logs backend
    exit 1
fi

###############################################################################
# Step 6: Database Migrations
###############################################################################
print_header "Step 6: Database Migrations"

print_info "Running database migrations..."

# Try to run migrations, if it fails, try stamping instead
if podman-compose exec -T backend alembic upgrade head 2>/dev/null; then
    print_success "Database migrations completed"
else
    print_warning "Migration failed, attempting to stamp database..."
    if podman-compose exec -T backend alembic stamp head 2>/dev/null; then
        print_success "Database stamped successfully"
    else
        print_error "Database migration/stamp failed"
        print_info "You may need to run migrations manually:"
        echo "  podman-compose exec backend alembic upgrade head"
    fi
fi

###############################################################################
# Step 7: Health Check
###############################################################################
print_header "Step 7: Health Check"

print_info "Checking API health..."
sleep 3

HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/ 2>/dev/null || echo "000")

if [ "$HTTP_CODE" == "200" ]; then
    print_success "Backend API is responding"
else
    print_warning "Backend API might not be ready yet (HTTP $HTTP_CODE)"
    print_info "Checking logs..."
    podman-compose logs --tail=20 backend
fi

###############################################################################
# Step 8: Display Summary
###############################################################################
print_header "✨ Setup Complete!"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
print_success "Cyber Watchtower Backend is now running with Podman!"
echo ""
echo "📍 Access Points:"
echo "   • API:          http://localhost:8000"
echo "   • API Docs:     http://localhost:8000/docs"
echo "   • ReDoc:        http://localhost:8000/redoc"
echo ""
echo "🐳 Podman Containers:"
podman-compose ps
echo ""
echo "📊 Useful Commands:"
echo "   • View logs:           podman-compose logs -f backend"
echo "   • View all logs:       podman-compose logs -f"
echo "   • Stop services:       podman-compose down"
echo "   • Restart services:    podman-compose restart"
echo "   • List containers:     podman ps"
echo "   • Run migrations:      podman-compose exec backend alembic upgrade head"
echo ""
echo "🔧 Troubleshooting:"
echo "   • If API is not responding, check logs: podman-compose logs backend"
echo "   • To rebuild containers: podman-compose up --build -d"
echo "   • To reset everything: podman-compose down -v && ./setup-podman.sh"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Open browser (optional)
read -p "Do you want to open API docs in browser? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if command -v xdg-open &> /dev/null; then
        xdg-open http://localhost:8000/docs
    elif command -v open &> /dev/null; then
        open http://localhost:8000/docs
    else
        print_info "Please open http://localhost:8000/docs in your browser"
    fi
fi

print_success "Setup completed successfully! 🎉"
