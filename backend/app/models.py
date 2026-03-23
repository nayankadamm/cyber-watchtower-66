"""
Database models for Cyber Watchtower.
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean, text
from sqlalchemy.sql import func
from app.database import Base


class User(Base):
    """
    User model - represents users who can perform scans.
    
    This is the first and simplest model.
    Later we'll add: Scans, Vulnerabilities, Reports, etc.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, server_default=text('true'), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}')>"
