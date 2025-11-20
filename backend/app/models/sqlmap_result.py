"""
SQLMap Result Model - SQLMap-specific scan data (Placeholder for future implementation)
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class SQLMapResult(Base):
    """
    SQLMapResult model - stores SQLMap-specific scan data.
    
    This table will contain SQL injection test results including
    database type, injection types, and vulnerable parameters.
    One-to-one relationship with Scan.
    
    NOTE: This is a placeholder model for future Phase 8+ when SQLMap is integrated.
    """
    __tablename__ = "sqlmap_results"

    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign key (one-to-one with scans)
    scan_id = Column(Integer, ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    
    # SQL injection test results
    database_type = Column(String(50), nullable=True)  # MySQL, PostgreSQL, MSSQL, Oracle, etc.
    database_version = Column(String(100), nullable=True)
    injection_type = Column(String(100), nullable=True)  # boolean-based, time-based, error-based, etc.
    
    # Vulnerable parameters (stored as JSON)
    vulnerable_parameters = Column(JSON, nullable=True)  # List of vulnerable GET/POST parameters
    
    # Test statistics
    payloads_tested = Column(Integer, default=0)
    vulnerabilities_found = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    scan = relationship("Scan", back_populates="sqlmap_result")
    
    def __repr__(self):
        return f"<SQLMapResult(id={self.id}, scan_id={self.scan_id}, database_type='{self.database_type}')>"
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            "id": self.id,
            "scan_id": self.scan_id,
            "database_type": self.database_type,
            "database_version": self.database_version,
            "injection_type": self.injection_type,
            "vulnerable_parameters": self.vulnerable_parameters,
            "payloads_tested": self.payloads_tested,
            "vulnerabilities_found": self.vulnerabilities_found,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
