# Backend - Cyber Watchtower

This is the backend service for the Cyber Watchtower penetration testing automation platform.

## Features

- RESTful API for vulnerability scanning
- Integration with security tools (SQLMap, OWASP ZAP, Nmap, Metasploit)
- Real-time scan status updates via WebSockets
- Vulnerability data storage and management
- Report generation

## Tech Stack

- Node.js / Python (to be determined)
- Express / FastAPI
- PostgreSQL / MongoDB (to be determined)
- Redis (for caching and job queues)
- WebSocket support

## Setup

```bash
# Installation instructions to be added
npm install

# Start development server
npm run dev
```

## API Documentation

API documentation will be available at `/api/docs` once the server is running.

## Project Structure

```
backend/
├── src/
│   ├── api/          # API routes
│   ├── services/     # Business logic
│   ├── models/       # Data models
│   ├── utils/        # Utility functions
│   └── config/       # Configuration files
├── tests/            # Test files
└── package.json
```

## Environment Variables

Create a `.env` file with the following variables:

```env
PORT=3000
DATABASE_URL=
REDIS_URL=
JWT_SECRET=
```
