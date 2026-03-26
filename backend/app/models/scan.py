"""
Scan model - Database table for security scans.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum, JSON, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class ScanStatus(str, enum.Enum):
    """Enum for scan status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScanType(str, enum.Enum):
    """Enum for scan types"""
    SQLMAP = "sqlmap"
    NMAP = "nmap"
    ZAP = "zap"
    NIKTO = "nikto"
    NESSUS = "nessus"
    FULL = "full"  # All tools


class Scan(Base):
    """
    Scan model - represents a security scan performed by a user.
    
    Relationships:
    - Many scans belong to one user
    """
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)

    # Scan configuration
    target_url = Column(String, nullable=False)
    scan_type = Column(SQLEnum(ScanType), nullable=False, default=ScanType.FULL)
    
    # Scan status tracking
    status = Column(SQLEnum(ScanStatus), nullable=False, default=ScanStatus.PENDING, index=True)
    progress = Column(Integer, default=0)  # 0-100 percentage
    container_id = Column(String, nullable=True)  # Docker container ID
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    owner = relationship("User", back_populates="scans")
    project = relationship("Project", back_populates="scans")
    
    # New relationships for normalized data (Phase 8.5)
    vulnerabilities = relationship(
        "Vulnerability",
        back_populates="scan",
        cascade="all, delete-orphan",
        lazy="dynamic"  # Load on demand for better performance
    )
    nmap_result = relationship(
        "NmapResult",
        back_populates="scan",
        uselist=False,  # One-to-one
        cascade="all, delete-orphan"
    )
    sqlmap_result = relationship(
        "SQLMapResult",
        back_populates="scan",
        uselist=False,  # One-to-one
        cascade="all, delete-orphan"
    )
    
    def __repr__(self):
        return f"<Scan(id={self.id}, target='{self.target_url}', status='{self.status}')>"
