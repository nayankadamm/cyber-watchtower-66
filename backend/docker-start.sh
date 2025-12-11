#!/bin/bash

echo "🚀 Building and starting Cyber Watchtower Backend..."
echo "📡 Using external Supabase (PostgreSQL) and Redis Cloud"
echo ""

# Build and start all services
docker compose up --build -d

# Wait for backend to be ready
echo "⏳ Waiting for backend to be ready..."
sleep 5

# Run database migrations
echo "🗄️  Running database migrations..."
docker compose exec backend alembic upgrade head

echo ""
echo "✅ Backend is ready!"
echo ""
echo "📍 Services running at:"
echo "   - Backend API: http://localhost:8000"
echo "   - API Docs: http://localhost:8000/docs"
echo ""
echo "🌐 Connected to:"
echo "   - Supabase PostgreSQL (external)"
echo "   - Redis Cloud (external)"
echo ""
echo "📊 To view logs:"
echo "   docker compose logs -f backend"
echo "   docker compose logs -f celery_worker"
echo ""
echo "🛑 To stop all services:"
echo "   docker compose down"
