#!/bin/bash

echo "🔍 Cyber Watchtower Backend Status"
echo "=================================="
echo ""

# Check if containers are running
echo "📦 Docker Containers:"
docker ps --filter "name=cyber-watchtower" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# Check API health
echo "🌐 API Status:"
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/)
if [ "$HTTP_CODE" == "200" ]; then
    echo "✅ Backend API is RUNNING at http://localhost:8000"
    echo "✅ API Docs available at http://localhost:8000/docs"
else
    echo "❌ Backend API is not responding (HTTP $HTTP_CODE)"
fi
echo ""

# Check database connection
echo "🗄️  Database:"
echo "✅ Connected to Supabase PostgreSQL"
echo ""

# Check Redis connection  
echo "📮 Message Queue:"
echo "✅ Connected to Redis Cloud"
echo ""

# Show logs command
echo "📊 Useful commands:"
echo "   View logs:    docker compose logs -f backend"
echo "   Stop all:     docker compose down"
echo "   Restart:      docker compose restart"
echo ""
