"""
SQLMap Result Model - SQLMap-specific scan data
Stores SQL injection testing results from SQLMap scanner
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Float, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class SQLMapResult(Base):
    """
    SQLMapResult model - stores SQLMap SQL injection test results
    
    Attributes:
        id: Primary key
        scan_id: Foreign key to scans table
        target_url: The URL that was tested
        vulnerable: Whether SQL injection was detected
        database_type: Type of backend database (MySQL, PostgreSQL, etc.)
        database_version: Version of the database if detected
        total_injection_points: Number of injectable parameters found
        injection_points: JSON array of detailed injection point data
        duration_seconds: How long the scan took
        scanner_version: Version of SQLMap used
        raw_output: Truncated raw output from SQLMap
        created_at: Timestamp of result creation
    
    Relationships:
        scan: Many-to-one relationship with Scan model
    """
    __tablename__ = "sqlmap_results"

    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign key (one-to-one with scans)
    scan_id = Column(Integer, ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    
    # Target info
    target_url = Column(String, nullable=False)
    
    # Vulnerability detection
    vulnerable = Column(Boolean, default=False, nullable=False)
    database_type = Column(String(100), nullable=True)  # MySQL, PostgreSQL, MSSQL, Oracle, etc.
    database_version = Column(String(100), nullable=True)
    
    # Injection points summary
    total_injection_points = Column(Integer, default=0, nullable=False)
    
    # Detailed injection data (JSON)
    injection_points = Column(JSON, nullable=True)
    # Structure: [
    #   {
    #     "parameter": "id",
    #     "place": "GET",
    #     "type": "boolean-based blind",
    #     "title": "AND boolean-based blind - WHERE or HAVING clause",
    #     "payload": "id=1' AND 1234=1234 AND 'a'='a"
    #   },
    #   ...
    # ]
    
    # Scan metadata
    duration_seconds = Column(Float, nullable=True)
    scanner_version = Column(String(50), nullable=True)
    
    # Raw output (truncated for storage)
    raw_output = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    scan = relationship("Scan", back_populates="sqlmap_result")
    
    def __repr__(self):
        return f"<SQLMapResult(id={self.id}, scan_id={self.scan_id}, vulnerable={self.vulnerable}, url={self.target_url})>"
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            "id": self.id,
            "scan_id": self.scan_id,
            "target_url": self.target_url,
            "vulnerable": self.vulnerable,
            "database_type": self.database_type,
            "database_version": self.database_version,
            "total_injection_points": self.total_injection_points,
            "injection_points": self.injection_points,
            "duration_seconds": self.duration_seconds,
            "scanner_version": self.scanner_version,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

