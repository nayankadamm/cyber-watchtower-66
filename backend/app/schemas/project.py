"""
Pydantic schemas for Project-related requests and responses.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Request schemas
# ─────────────────────────────────────────────────────────────────────────────


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=256)
    description: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# Response schemas
# ─────────────────────────────────────────────────────────────────────────────


class ProjectDocumentResponse(BaseModel):
    id: int
    project_id: int
    doc_type: str
    label: str
    filename: Optional[str] = None
    source_id: Optional[str] = None
    ingested: bool
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: int
    user_id: int
    name: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProjectDetailResponse(ProjectResponse):
    """Extended response with resource counts."""
    document_count: int = 0
    analysis_count: int = 0
    tc_report_count: int = 0
    scan_count: int = 0
    documents: List[ProjectDocumentResponse] = []


class ProjectListResponse(BaseModel):
    projects: List[ProjectResponse]
    total: int


class ProjectRAGStatusResponse(BaseModel):
    project_id: int
    project_name: str
    total_documents: int
    ingested_documents: int
    total_chunks: int
    approved_analyses: int
    approved_tcs: int
