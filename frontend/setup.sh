#!/bin/bash

###############################################################################
# Cyber Watchtower Frontend - Docker Setup Script
###############################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
print_success() { echo -e "${GREEN}✅ $1${NC}"; }
print_warning() { echo -e "${YELLOW}⚠️  $1${NC}"; }
print_error() { echo -e "${RED}❌ $1${NC}"; }
print_header() {
    echo ""
    echo -e "${BLUE}================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}================================${NC}"
    echo ""
}

if [ ! -f "docker-compose.yml" ]; then
    print_error "Please run this script from the frontend directory"
    exit 1
fi

print_header "🚀 Cyber Watchtower Frontend Setup"

###############################################################################
# Check Prerequisites
###############################################################################
print_header "Step 1: Checking Prerequisites"

if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed"
    exit 1
fi
print_success "Docker is installed: $(docker --version)"

if ! docker compose version &> /dev/null; then
    print_error "Docker Compose is not installed"
    exit 1
fi
print_success "Docker Compose is installed: $(docker compose version)"

if ! docker ps &> /dev/null; then
    print_error "Docker daemon is not running"
    exit 1
fi
print_success "Docker daemon is running"

###############################################################################
# Cleanup
###############################################################################
print_header "Step 2: Cleanup"

read -p "Remove old containers? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    print_info "Stopping and removing old containers..."
    docker compose down --remove-orphans 2>/dev/null || true
    print_success "Cleanup complete"
else
    print_info "Skipping cleanup"
fi

###############################################################################
# Build
###############################################################################
print_header "Step 3: Building Frontend"

print_info "Building React app and Docker image..."
print_info "This may take a few minutes on first run..."
docker compose build

print_success "Frontend built successfully"

###############################################################################
# Start
###############################################################################
print_header "Step 4: Starting Frontend"

print_info "Starting frontend container..."
docker compose up -d

print_success "Frontend started"

# Wait for health check
print_info "Waiting for frontend to be ready..."
sleep 5

if docker compose ps | grep -q "cyber-watchtower-frontend.*Up"; then
    print_success "Frontend container is running"
else
    print_error "Frontend container failed to start"
    docker compose logs frontend
    exit 1
fi

###############################################################################
# Health Check
###############################################################################
print_header "Step 5: Health Check"

sleep 3
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/ 2>/dev/null || echo "000")

if [ "$HTTP_CODE" == "200" ]; then
    print_success "Frontend is responding"
else
    print_warning "Frontend might not be ready yet (HTTP $HTTP_CODE)"
    print_info "Checking logs..."
    docker compose logs --tail=20 frontend
fi

###############################################################################
# Summary
###############################################################################
print_header "✨ Frontend Setup Complete!"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
print_success "Cyber Watchtower Frontend is now running!"
echo ""
echo "📍 Access Points:"
echo "   • Frontend:     http://localhost:3000"
echo "   • Health Check: http://localhost:3000/health"
echo ""
echo "🐳 Docker Container:"
docker compose ps --format "table {{.Name}}\t{{.Status}}"
echo ""
echo "📊 Useful Commands:"
echo "   • View logs:        docker compose logs -f"
echo "   • Stop:             docker compose down"
echo "   • Restart:          docker compose restart"
echo "   • Rebuild:          docker compose up --build -d"
echo ""
echo "🔧 Troubleshooting:"
echo "   • Check logs:       docker compose logs frontend"
echo "   • Inspect:          docker compose exec frontend sh"
echo "   • Reset:            docker compose down && ./setup.sh"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

read -p "Open frontend in browser? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if command -v xdg-open &> /dev/null; then
        xdg-open http://localhost:3000
    elif command -v open &> /dev/null; then
        open http://localhost:3000
    else
        print_info "Please open http://localhost:3000 in your browser"
    fi
fi

print_success "Setup completed successfully! 🎉"
