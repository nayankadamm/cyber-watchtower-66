# Simple Blog Application Architecture

## System Overview
A basic blog platform with user authentication, post management, and commenting features.

## Components

### Frontend
- **Web App**: React SPA served via NGINX on port 443

### Backend Services
- **API Server**: Node.js Express REST API
- **Auth Service**: JWT-based authentication with bcrypt password hashing

### Data Layer
- **Database**: PostgreSQL for users, posts, and comments
- **Cache**: Redis for session storage

## Data Flows

### User Login
1. User → Web App → API Server → Auth Service
2. Auth Service → PostgreSQL (credential verification)
3. Auth Service → Redis (store session)
4. Response with JWT token

### Create Blog Post
1. Authenticated User → API Server (with JWT)
2. API Server → PostgreSQL (save post)
3. API Server → Redis (invalidate cache)

### View Posts
1. User → Web App → API Server
2. API Server → Redis (check cache)
3. If miss: API Server → PostgreSQL
4. Return posts to user

## Trust Boundaries

### Public Internet
- Web App (HTTPS only)

### Internal Network
- API Server, Auth Service
- Database and Cache (no external access)

## Security Controls
- HTTPS/TLS for all traffic
- JWT tokens (1 hour expiry)
- SQL injection prevention via parameterized queries
- Rate limiting (100 requests/minute)
- Input validation on all endpoints
