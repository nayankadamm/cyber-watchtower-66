"""
Report management endpoints - CRUD operations for threat model and test case reports.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import List, Optional
import logging
from app.database import get_db
from app.models import User
from app.models.report import ThreatReportModel, TCReportModel
from app.schemas.report import (
    ThreatReportCreate, ThreatReportUpdate, ThreatReportResponse,
    TCReportCreate, TCReportUpdate, TCReportResponse
)
from app.api.deps import get_current_user

router = APIRouter()
logger = logging.getLogger(__name__)


def check_threat_report_ownership(report: ThreatReportModel, current_user: User) -> None:
    """Check if the current user owns the threat report."""
    if report.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this report"
        )


def check_tc_report_ownership(report: TCReportModel, current_user: User) -> None:
    """Check if the current user owns the test case report."""
    if report.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this report"
        )


# ============================================================================
# Threat Model Report Endpoints
# ============================================================================

@router.post("/threat-models", response_model=ThreatReportResponse, status_code=status.HTTP_201_CREATED)
def create_threat_report(
    report_data: ThreatReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new threat model report.
    
    Used when a threat model generation starts, completes, or fails.
    """
    new_report = ThreatReportModel(
        user_id=current_user.id,
        project_id=report_data.project_id,
        filename=report_data.filename,
        framework=report_data.framework,
        framework_label=report_data.framework_label,
        analysis_mode=report_data.analysis_mode,
        domain=report_data.domain,
        compliance=report_data.compliance,
        model=report_data.model,
        service=report_data.service,
        timestamp=report_data.timestamp,
        content=report_data.content,
        job_id=report_data.job_id,
        status=report_data.status,
        error=report_data.error,
        source_architecture=report_data.source_architecture,
        analysis_id=report_data.analysis_id,
    )
    
    db.add(new_report)
    db.commit()
    db.refresh(new_report)
    
    return new_report


@router.get("/threat-models", response_model=List[ThreatReportResponse])
def list_threat_reports(
    project_id: Optional[int] = Query(None, description="Filter by project"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all threat model reports for the current user.
    """
    q = db.query(ThreatReportModel).filter(ThreatReportModel.user_id == current_user.id)
    if project_id is not None:
        q = q.filter(ThreatReportModel.project_id == project_id)
    reports = q.order_by(ThreatReportModel.created_at.desc()).all()

    return reports


@router.get("/threat-models/{report_id}", response_model=ThreatReportResponse)
def get_threat_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get details of a specific threat model report.
    """
    report = db.query(ThreatReportModel).filter(ThreatReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat report not found"
        )
    
    check_threat_report_ownership(report, current_user)
    
    return report


@router.patch("/threat-models/{report_id}", response_model=ThreatReportResponse)
def update_threat_report(
    report_id: int,
    report_update: ThreatReportUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a threat model report (partial update).
    
    Used for polling updates: status, content, error.
    """
    report = db.query(ThreatReportModel).filter(ThreatReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat report not found"
        )
    
    check_threat_report_ownership(report, current_user)
    
    # Update only provided fields
    update_data = report_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(report, field, value)
    
    db.commit()
    db.refresh(report)
    
    return report


@router.delete("/threat-models/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_threat_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a specific threat model report.
    """
    report = db.query(ThreatReportModel).filter(ThreatReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat report not found"
        )
    
    check_threat_report_ownership(report, current_user)
    
    db.delete(report)
    db.commit()


@router.delete("/threat-models", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_threat_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete all threat model reports for the current user.
    """
    db.query(ThreatReportModel)\
        .filter(ThreatReportModel.user_id == current_user.id)\
        .delete()
    
    db.commit()


# ============================================================================
# Test Case Report Endpoints
# ============================================================================

@router.post("/test-cases", response_model=TCReportResponse, status_code=status.HTTP_201_CREATED)
def create_tc_report(
    report_data: TCReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new test case report.
    
    Used when a test case generation starts, completes, or fails.
    """
    new_report = TCReportModel(
        user_id=current_user.id,
        project_id=report_data.project_id,
        source_label=report_data.source_label,
        model=report_data.model,
        service=report_data.service,
        timestamp=report_data.timestamp,
        total_tests=report_data.total_tests,
        by_risk=report_data.by_risk,
        coverage=report_data.coverage,
        test_cases=report_data.test_cases,
        summary=report_data.summary,
        meta=report_data.meta,
        content=report_data.content,
        job_id=report_data.job_id,
        status=report_data.status,
        error=report_data.error,
        raw_output=report_data.raw_output
    )
    
    db.add(new_report)
    db.commit()
    db.refresh(new_report)
    
    return new_report


@router.get("/test-cases", response_model=List[TCReportResponse])
def list_tc_reports(
    project_id: Optional[int] = Query(None, description="Filter by project"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all test case reports for the current user.
    """
    q = db.query(TCReportModel).filter(TCReportModel.user_id == current_user.id)
    if project_id is not None:
        q = q.filter(TCReportModel.project_id == project_id)
    reports = q.order_by(TCReportModel.created_at.desc()).all()

    return reports


@router.get("/test-cases/{report_id}", response_model=TCReportResponse)
def get_tc_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get details of a specific test case report.
    """
    report = db.query(TCReportModel).filter(TCReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case report not found"
        )
    
    check_tc_report_ownership(report, current_user)
    
    return report


@router.patch("/test-cases/{report_id}", response_model=TCReportResponse)
def update_tc_report(
    report_id: int,
    report_update: TCReportUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a test case report (partial update).
    
    Used for polling updates: status, content, error.
    """
    report = db.query(TCReportModel).filter(TCReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case report not found"
        )
    
    check_tc_report_ownership(report, current_user)
    
    # Update only provided fields
    update_data = report_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(report, field, value)
    
    db.commit()
    db.refresh(report)
    
    return report


@router.delete("/test-cases/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tc_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a specific test case report.
    """
    report = db.query(TCReportModel).filter(TCReportModel.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case report not found"
        )
    
    check_tc_report_ownership(report, current_user)
    
    db.delete(report)
    db.commit()


@router.delete("/test-cases", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_tc_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete all test case reports for the current user.
    """
    db.query(TCReportModel)\
        .filter(TCReportModel.user_id == current_user.id)\
        .delete()
    
    db.commit()
