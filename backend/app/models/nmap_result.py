"""
Nmap Result Model - Nmap-specific scan data
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class NmapResult(Base):
    """
    NmapResult model - stores Nmap-specific scan summary data.
    
    This table contains metrics specific to Nmap scans like port counts,
    host status, and OS detection results. One-to-one relationship with Scan.
    """
    __tablename__ = "nmap_results"

    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign key (one-to-one with scans)
    scan_id = Column(Integer, ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    
    # Port scanning metrics
    total_ports_scanned = Column(Integer, default=0)
    open_ports = Column(Integer, default=0)
    closed_ports = Column(Integer, default=0)
    filtered_ports = Column(Integer, default=0)
    
    # Host information
    host_status = Column(String(20), default="up")  # up, down, unknown
    os_detection = Column(String(500), nullable=True)  # Detected OS if available
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    scan = relationship("Scan", back_populates="nmap_result")
    
    def __repr__(self):
        return f"<NmapResult(id={self.id}, scan_id={self.scan_id}, open_ports={self.open_ports})>"
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            "id": self.id,
            "scan_id": self.scan_id,
            "total_ports_scanned": self.total_ports_scanned,
            "open_ports": self.open_ports,
            "closed_ports": self.closed_ports,
            "filtered_ports": self.filtered_ports,
            "host_status": self.host_status,
            "os_detection": self.os_detection,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
