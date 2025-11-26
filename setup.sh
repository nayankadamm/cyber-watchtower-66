#!/bin/bash
# Quick setup script for Cyber Watchtower

set -e

echo "🚀 Starting Cyber Watchtower Setup..."

# Navigate to project root
cd "$(dirname "$0")"

# Backend setup
echo "📦 Setting up backend..."
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Copy local SQLMap for Docker build
echo "📋 Copying SQLMap..."
cp -r /home/nayan/sqlmap sqlmap_scanner/

# Build Docker images
echo "🐳 Building Nmap scanner..."
docker build -t nmap-scanner:latest -f nmap_scanner/Dockerfile nmap_scanner/

echo "🐳 Building SQLMap scanner..."
docker build -t sqlmap-scanner:latest -f sqlmap_scanner/Dockerfile sqlmap_scanner/

# Database setup
echo "🗄️ Setting up database..."
alembic upgrade head

# Frontend setup
echo "⚛️ Setting up frontend..."
cd ../
npm install

echo "✅ Setup complete!"
echo ""
echo "To start services:"
echo "  Terminal 1: cd backend && source venv/bin/activate && uvicorn app.main:app --reload"
echo "  Terminal 2: cd backend && source venv/bin/activate && celery -A app.celery_app worker --loglevel=info -Q scans,celery"
echo "  Terminal 3: npm run dev"
