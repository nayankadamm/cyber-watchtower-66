from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import os
from app.database import get_db
from app.models import User, Scan
from app.api.v1.endpoints import auth, users, scans, ai_services, tests

# NOTE: Schema is managed by Alembic migrations (alembic upgrade head).
# Do NOT call Base.metadata.create_all() here — it conflicts with Alembic.

# Read allowed origins from env (comma-separated); fall back to localhost defaults
_raw_origins = os.getenv(
    "BACKEND_CORS_ORIGINS",
    "http://localhost:8080,http://localhost:3000,http://localhost:5173"
)
CORS_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

# Create FastAPI application instance
app = FastAPI(
    title="Cyber Watchtower API",
    description="Automated Penetration Testing and Vulnerability Management Platform",
    version="1.0.0"
)

# Configure CORS
# NOTE: allow_origins=["*"] with allow_credentials=True is rejected by browsers.
# We must list origins explicitly when credentials (Authorization headers) are used.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(scans.router, prefix="/api/v1/scans", tags=["Scans"])
app.include_router(ai_services.router, prefix="/api/v1/ai", tags=["AI Services"])
app.include_router(tests.router, prefix="/api/v1/tests", tags=["Test Execution"])

# Root endpoint
@app.get("/")
def read_root():
    """
    Root endpoint - Basic welcome message
    """
    return {
        "message": "Welcome to Cyber Watchtower API",
        "status": "running",
        "version": "1.0.0"
    }

# Health check endpoint
@app.get("/health")
def health_check():
    """
    Health check endpoint - Used to verify API is running
    """
    return {
        "status": "healthy",
        "service": "Cyber Watchtower API"
    }

# API Info endpoint
@app.get("/api/v1/info")
def api_info():
    """
    API information endpoint
    """
    return {
        "name": "Cyber Watchtower API",
        "version": "1.0.0",
        "description": "Automated Penetration Testing Platform",
        "endpoints": {
            "docs": "/docs",
            "redoc": "/redoc",
            "health": "/health",
            "test_db": "/api/v1/test-db"
        }
    }


# Database Test endpoint
@app.get("/api/v1/test-db")
def test_database(db: Session = Depends(get_db)):
    """
    Test database connection by counting users.
    This endpoint creates the 'users' table if it doesn't exist
    and returns the count of users.
    """
    try:
        user_count = db.query(User).count()
        return {
            "status": "success",
            "message": "Database connection successful! ✅",
            "users_count": user_count,
            "table": "users",
            "database": "cyber_watchtower"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Database error: {str(e)}"
        }

