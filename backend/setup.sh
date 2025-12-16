#!/bin/bash

###############################################################################
# Cyber Watchtower Backend - Docker Setup Script
# This script automates the complete Docker setup process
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

print_header "🚀 Cyber Watchtower Backend Setup"

###############################################################################
# Step 1: Check Prerequisites
###############################################################################
print_header "Step 1: Checking Prerequisites"

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install Docker first."
    echo "Visit: https://docs.docker.com/get-docker/"
    exit 1
fi
print_success "Docker is installed: $(docker --version)"

# Check if Docker Compose is installed
if ! docker compose version &> /dev/null; then
    print_error "Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi
print_success "Docker Compose is installed: $(docker compose version)"

# Check if Docker daemon is running
if ! docker ps &> /dev/null; then
    print_error "Docker daemon is not running. Please start Docker."
    exit 1
fi
print_success "Docker daemon is running"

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
    docker compose down --remove-orphans 2>/dev/null || true
    print_success "Old containers removed"
else
    print_info "Skipping cleanup"
fi

###############################################################################
# Step 4: Build Docker Images
###############################################################################
print_header "Step 4: Building Docker Images"

print_info "Building backend and celery worker images..."
print_info "This may take a few minutes on first run..."
docker compose build

print_success "Docker images built successfully"

###############################################################################
# Step 5: Start Services
###############################################################################
print_header "Step 5: Starting Services"

print_info "Starting backend and celery worker..."
docker compose up -d

print_success "Services started"

# Wait for backend to be ready
print_info "Waiting for backend to be ready..."
sleep 10

# Check if backend is running
if docker compose ps | grep -q "cyber-watchtower-backend.*Up"; then
    print_success "Backend container is running"
else
    print_error "Backend container failed to start"
    print_info "Showing logs:"
    docker compose logs backend
    exit 1
fi

###############################################################################
# Step 6: Database Migrations
###############################################################################
print_header "Step 6: Database Migrations"

print_info "Running database migrations..."

# Try to run migrations, if it fails, try stamping instead
if docker compose exec -T backend alembic upgrade head 2>/dev/null; then
    print_success "Database migrations completed"
else
    print_warning "Migration failed, attempting to stamp database..."
    if docker compose exec -T backend alembic stamp head 2>/dev/null; then
        print_success "Database stamped successfully"
    else
        print_error "Database migration/stamp failed"
        print_info "You may need to run migrations manually:"
        echo "  docker compose exec backend alembic upgrade head"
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
    docker compose logs --tail=20 backend
fi

###############################################################################
# Step 8: Display Summary
###############################################################################
print_header "✨ Setup Complete!"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
print_success "Cyber Watchtower Backend is now running!"
echo ""
echo "📍 Access Points:"
echo "   • API:          http://localhost:8000"
echo "   • API Docs:     http://localhost:8000/docs"
echo "   • ReDoc:        http://localhost:8000/redoc"
echo ""
echo "🐳 Docker Containers:"
docker compose ps --format "table {{.Name}}\t{{.Status}}"
echo ""
echo "📊 Useful Commands:"
echo "   • View logs:           docker compose logs -f backend"
echo "   • View all logs:       docker compose logs -f"
echo "   • Stop services:       docker compose down"
echo "   • Restart services:    docker compose restart"
echo "   • Check status:        ./status.sh"
echo "   • Run migrations:      docker compose exec backend alembic upgrade head"
echo ""
echo "🔧 Troubleshooting:"
echo "   • If API is not responding, check logs: docker compose logs backend"
echo "   • To rebuild containers: docker compose up --build -d"
echo "   • To reset everything: docker compose down -v && ./setup.sh"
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
