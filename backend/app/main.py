from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.database import engine, Base, get_db
from app.models import User, Scan
from app.api.v1.endpoints import auth, users, scans, ai_services

# Create all database tables
Base.metadata.create_all(bind=engine)

# Create FastAPI application instance
app = FastAPI(
    title="Cyber Watchtower API",
    description="Automated Penetration Testing and Vulnerability Management Platform",
    version="1.0.0"
)

# Configure CORS - Allow frontend to make requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(scans.router, prefix="/api/v1/scans", tags=["Scans"])
app.include_router(ai_services.router, prefix="/api/v1/ai", tags=["AI Services"])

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

