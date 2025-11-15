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
    pass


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


class ScanListResponse(BaseModel):
    """Schema for listing multiple scans"""
    scans: list[ScanResponse]
    total: int
    page: int
    page_size: int
