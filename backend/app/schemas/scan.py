"""
Pydantic schemas for Scan model - request/response validation.
"""
from pydantic import BaseModel, HttpUrl, validator
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum


class ScanTypeEnum(str, Enum):
    """Scan type options"""
    SQLMAP = "sqlmap"
    NMAP = "nmap"
    ZAP = "zap"
    NIKTO = "nikto"
    NESSUS = "nessus"
    FULL = "full"


class ScanStatusEnum(str, Enum):
    """Scan status options"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScanBase(BaseModel):
    """Base scan schema with common fields"""
    target_url: str
    scan_type: ScanTypeEnum = ScanTypeEnum.FULL
    
    @validator('target_url')
    def validate_url(cls, v):
        """Validate URL format"""
        if not v.startswith(('http://', 'https://')):
            raise ValueError('URL must start with http:// or https://')
        return v


class ScanCreate(ScanBase):
    """Schema for creating a new scan"""
    project_id: Optional[int] = None


class ScanUpdate(BaseModel):
    """Schema for updating a scan (admin/system use)"""
    status: Optional[ScanStatusEnum] = None
    progress: Optional[int] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    @validator('progress')
    def validate_progress(cls, v):
        """Ensure progress is between 0-100"""
        if v is not None and (v < 0 or v > 100):
            raise ValueError('Progress must be between 0 and 100')
        return v


class ScanResponse(ScanBase):
    """Schema for scan response (what API returns)"""
    id: int
    user_id: int
    status: ScanStatusEnum
    progress: int
    container_id: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    model_config = {"from_attributes": True}
    
    @classmethod
    def from_orm_with_vulnerabilities(cls, scan):
        """Create response with vulnerabilities included in result"""
        scan_dict = {
            "id": scan.id,
            "user_id": scan.user_id,
            "target_url": scan.target_url,
            "scan_type": scan.scan_type,
            "status": scan.status,
            "progress": scan.progress,
            "container_id": scan.container_id,
            "created_at": scan.created_at,
            "started_at": scan.started_at,
            "completed_at": scan.completed_at,
            "result": None
        }
        
        # Add vulnerabilities to result if scan is completed
        if scan.status == ScanStatusEnum.COMPLETED and hasattr(scan, 'vulnerabilities'):
            vulnerabilities = []
            for vuln in scan.vulnerabilities:
                vulnerabilities.append({
                    "id": vuln.id,
                    "scan_id": vuln.scan_id,
                    "severity": vuln.severity,
                    "title": vuln.title,
                    "description": vuln.description,
                    "recommendation": vuln.recommendation,
                    "port": vuln.port,
                    "service": vuln.service,
                    "product": vuln.product,
                    "version": vuln.version,
                    "created_at": vuln.created_at.isoformat() if vuln.created_at else None
                })
            
            scan_dict["result"] = {
                "vulnerabilities": vulnerabilities,
                "total": len(vulnerabilities)
            }
        
        return cls(**scan_dict)


class ScanListResponse(BaseModel):
    """Schema for listing multiple scans"""
    scans: list[ScanResponse]
    total: int
    page: int
    page_size: int
