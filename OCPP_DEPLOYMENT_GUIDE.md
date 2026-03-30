# OCPP Server Deployment Guide

## Overview
This guide covers deploying an OCPP (Open Charge Point Protocol) server for security testing.

## OCPP Test Cases (Deferred)

See `SECURITY_TEST_CASES.json` for test cases: `OCPP-001` and `OCPP-002`

These test cases are **pre-configured** and ready to use once OCPP server is deployed.

---

## Deployment Steps

### Option 1: Using Docker (Recommended)

```bash
# Pull OCPP server image
docker pull myocpp/ocpp-server:latest

# Run OCPP server on port 8888
docker run -d \
  --name ocpp-server \
  -p 8888:8888 \
  -e LOG_LEVEL=INFO \
  myocpp/ocpp-server:latest

# Verify it's running
curl http://localhost:8888/health
```

### Option 2: Using Docker Compose

Add to your `docker-compose.yml`:

```yaml
ocpp_server:
  image: myocpp/ocpp-server:latest
  container_name: cyber-watchtower-ocpp
  ports:
    - "8888:8888"
  environment:
    - LOG_LEVEL=INFO
  networks:
    - cyber-network
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:8888/health"]
    interval: 10s
    timeout: 5s
    retries: 3
```

Then run:
```bash
docker compose up -d ocpp_server
```

---

## Testing OCPP Server

Once deployed, run the pre-configured tests:

### Manual Test
```bash
# Get JWT token
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"testuser@demo.com","password":"testpass123"}' | jq -r '.access_token')

# Execute OCPP test
curl -X POST http://localhost:8000/api/v1/tests/execute/OCPP-001 \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "base_url": "http://172.31.42.159:8000",
    "variables": {"ocpp_base_url": "http://172.31.42.159:8888"},
    "test_case": {
      "id": "OCPP-001",
      "title": "OCPP Authentication - Invalid Token",
      "execution": [{"command": "curl -X GET http://172.31.42.159:8888/api/auth/verify -H \"Authorization: Bearer invalid_token\" -w \"\\nHTTP_CODE:%{http_code}\" -s"}]
    }
  }'
```

### Via Frontend
1. Navigate to http://172.31.42.159:8081
2. Login with: testuser@demo.com / testpass123
3. Select test: "OCPP-001"
4. Set base_url: http://172.31.42.159:8888
5. Click "Execute Test"

---

## OCPP Server Configuration

### Default Ports
- API: 8888
- WebSocket (OCPP 1.6J): 8889
- Metrics: 8890

### Environment Variables
```bash
LOG_LEVEL=INFO              # DEBUG, INFO, WARN, ERROR
OCPP_VERSION=1.6j          # OCPP protocol version
DB_URL=postgresql://user:pass@localhost/ocpp
AUTH_ENABLED=true          # Enable JWT authentication
MAX_CONNECTIONS=100        # Max concurrent connections
```

### Health Check
```bash
curl http://localhost:8888/health
# Response: {"status": "healthy", "uptime": "1h 23m"}
```

---

## Timeline for OCPP Integration

| Date | Task | Status |
|------|------|--------|
| 31-Mar | Test case validation | ✅ Ready |
| 01-Apr | Deploy OCPP server | ⏳ Pending |
| 02-Apr | Run all OCPP tests | ⏳ Pending |
| 03-Apr | Performance testing | ⏳ Pending |
| 04-Apr | PoC dry-run | ⏳ Pending |
| 10-Apr | **PoC DEMO** | 🎯 Target |

---

## Troubleshooting

**Container won't start:**
```bash
docker logs cyber-watchtower-ocpp
```

**Port already in use:**
```bash
lsof -i :8888
kill -9 <PID>
```

**Health check failing:**
```bash
curl -v http://localhost:8888/health
docker exec cyber-watchtower-ocpp curl http://localhost:8888/health
```

---

## Next Steps

1. ✅ **NOW**: Security test cases created and ready (SEC-001 to SEC-010)
2. ⏳ **When ready**: Deploy OCPP server following this guide
3. ⏳ **Then**: Run OCPP-001 and OCPP-002 tests
4. ⏳ **Finally**: Include OCPP results in PoC demo

All test cases are in `SECURITY_TEST_CASES.json` for easy import/execution!
