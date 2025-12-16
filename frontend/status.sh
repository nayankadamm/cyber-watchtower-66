#!/bin/bash

echo "🔍 Cyber Watchtower Frontend Status"
echo "===================================="
echo ""

# Check container status
echo "📦 Docker Container:"
docker ps --filter "name=cyber-watchtower-frontend" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# Check health
echo "🌐 Frontend Status:"
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/ 2>/dev/null || echo "000")
if [ "$HTTP_CODE" == "200" ]; then
    echo "✅ Frontend is RUNNING at http://localhost:3000"
else
    echo "❌ Frontend is not responding (HTTP $HTTP_CODE)"
fi
echo ""

# Check health endpoint
HEALTH=$(curl -s http://localhost:3000/health 2>/dev/null || echo "unreachable")
if [ "$HEALTH" == "healthy" ]; then
    echo "✅ Health check: PASSED"
else
    echo "⚠️  Health check: $HEALTH"
fi
echo ""

echo "📊 Useful commands:"
echo "   View logs:    docker compose logs -f"
echo "   Stop:         docker compose down"
echo "   Restart:      docker compose restart"
echo ""
