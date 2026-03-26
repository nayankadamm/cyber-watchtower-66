"""
Pydantic schemas for Report models - request/response validation.
"""
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Dict, Any


# ============================================================================
# Threat Report Schemas
# ============================================================================

class ThreatReportBase(BaseModel):
    """Base threat report schema with common fields"""
    filename: str
    framework: str
    framework_label: str
    analysis_mode: str
    domain: Optional[str] = None
    compliance: List[str] = []
    model: str
    service: str
    timestamp: str
    content: str
    job_id: Optional[str] = None
    status: str = "completed"
    error: Optional[str] = None
    source_architecture: Optional[str] = None
    analysis_id: Optional[str] = None


class ThreatReportCreate(ThreatReportBase):
    """Schema for creating a new threat report"""
    project_id: Optional[int] = None


class ThreatReportUpdate(BaseModel):
    """Schema for updating a threat report (PATCH)"""
    filename: Optional[str] = None
    framework: Optional[str] = None
    framework_label: Optional[str] = None
    analysis_mode: Optional[str] = None
    domain: Optional[str] = None
    compliance: Optional[List[str]] = None
    model: Optional[str] = None
    service: Optional[str] = None
    timestamp: Optional[str] = None
    content: Optional[str] = None
    job_id: Optional[str] = None
    status: Optional[str] = None
    error: Optional[str] = None
    source_architecture: Optional[str] = None
    analysis_id: Optional[str] = None


class ThreatReportResponse(ThreatReportBase):
    """Schema for threat report response (what API returns)"""
    id: int
    user_id: int
    project_id: Optional[int] = None
    approved: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================================
# Test Case Report Schemas
# ============================================================================

class TCReportBase(BaseModel):
    """Base test case report schema with common fields"""
    source_label: str
    model: str
    service: str
    timestamp: str
    total_tests: int
    by_risk: Dict[str, int] = {}
    coverage: List[str] = []
    test_cases: List[Dict[str, Any]] = []
    summary: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None
    content: str
    job_id: Optional[str] = None
    status: str = "completed"
    error: Optional[str] = None
    raw_output: Optional[str] = None


class TCReportCreate(TCReportBase):
    """Schema for creating a new test case report"""
    project_id: Optional[int] = None


class TCReportUpdate(BaseModel):
    """Schema for updating a test case report (PATCH)"""
    source_label: Optional[str] = None
    model: Optional[str] = None
    service: Optional[str] = None
    timestamp: Optional[str] = None
    total_tests: Optional[int] = None
    by_risk: Optional[Dict[str, int]] = None
    coverage: Optional[List[str]] = None
    test_cases: Optional[List[Dict[str, Any]]] = None
    summary: Optional[Dict[str, Any]] = None
    meta: Optional[Dict[str, Any]] = None
    content: Optional[str] = None
    job_id: Optional[str] = None
    status: Optional[str] = None
    error: Optional[str] = None
    raw_output: Optional[str] = None


class TCReportResponse(TCReportBase):
    """Schema for test case report response (what API returns)"""
    id: int
    user_id: int
    project_id: Optional[int] = None
    approved: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}
