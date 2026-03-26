"""
projects.py — REST API endpoints for project management.

Endpoints:
  GET    /                                    List user's projects
  POST   /                                    Create project
  GET    /{id}                                Get project detail with counts
  PATCH  /{id}                                Update project name/description
  DELETE /{id}                                Delete project + clean up Qdrant
  GET    /{id}/documents                      List project RAG documents
  POST   /{id}/documents/upload               Upload file(s) to project RAG
  DELETE /{id}/documents/{doc_id}             Remove document from project RAG
  POST   /{id}/documents/{doc_id}/reingest    Re-ingest a document
  POST   /{id}/approve/analysis/{analysis_id} Approve analysis for project RAG
  DELETE /{id}/approve/analysis/{analysis_id} Unapprove analysis
  POST   /{id}/approve/tc/{report_id}         Approve TC report for project RAG
  DELETE /{id}/approve/tc/{report_id}         Unapprove TC report
  GET    /{id}/rag/status                     Project-specific RAG stats

All endpoints require JWT authentication.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import User
from app.models.project import Project, ProjectDocument, ProjectDocumentType
from app.models.threat_analysis import ThreatAnalysis as ThreatAnalysisModel
from app.models.report import ThreatReportModel, TCReportModel
from app.models.scan import Scan
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectDetailResponse,
    ProjectDocumentResponse,
    ProjectListResponse,
    ProjectRAGStatusResponse,
)

logger = logging.getLogger("projects.api")

router = APIRouter()

# Directory where project documents are stored on disk
_KB_DIR = Path(__file__).resolve().parent.parent.parent.parent / "app" / "ai_modules" / "knowledge"
_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
_ALLOWED_EXTENSIONS = {".json", ".md", ".pdf", ".docx"}


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _get_project_or_404(project_id: int, db: Session, current_user: User) -> Project:
    """Fetch project by ID, asserting ownership."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _project_dir(project_id: int) -> Path:
    """Return the on-disk directory for a project's uploaded documents."""
    return _KB_DIR / f"project_{project_id}"


def _get_rag_service():
    """Lazy import to avoid circular deps."""
    from app.ai_modules.core.rag_service import get_rag_service  # noqa: PLC0415
    return get_rag_service()


# ─────────────────────────────────────────────────────────────────────────────
# Project CRUD
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/", response_model=ProjectListResponse)
def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all projects owned by the current user."""
    query = db.query(Project).filter(Project.user_id == current_user.id)
    total = query.count()
    projects = query.order_by(Project.created_at.desc()).offset(skip).limit(limit).all()
    return ProjectListResponse(
        projects=[ProjectResponse.model_validate(p) for p in projects],
        total=total,
    )


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new project."""
    project = Project(
        user_id=current_user.id,
        name=body.name,
        description=body.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get project detail with resource counts."""
    project = _get_project_or_404(project_id, db, current_user)

    document_count = db.query(ProjectDocument).filter(ProjectDocument.project_id == project_id).count()
    analysis_count = db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.project_id == project_id).count()
    tc_report_count = db.query(TCReportModel).filter(TCReportModel.project_id == project_id).count()
    scan_count = db.query(Scan).filter(Scan.project_id == project_id).count()

    documents = db.query(ProjectDocument).filter(ProjectDocument.project_id == project_id).all()

    return ProjectDetailResponse(
        id=project.id,
        user_id=project.user_id,
        name=project.name,
        description=project.description,
        created_at=project.created_at,
        updated_at=project.updated_at,
        document_count=document_count,
        analysis_count=analysis_count,
        tc_report_count=tc_report_count,
        scan_count=scan_count,
        documents=[ProjectDocumentResponse.model_validate(d) for d in documents],
    )


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    body: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update project name/description."""
    project = _get_project_or_404(project_id, db, current_user)
    if body.name is not None:
        project.name = body.name
    if body.description is not None:
        project.description = body.description
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete project, clean up Qdrant points, and nullify FKs on resources."""
    project = _get_project_or_404(project_id, db, current_user)

    # Clean up Qdrant project docs
    try:
        rag = _get_rag_service()
        rag.delete_project_docs(project_id)
    except Exception as exc:
        logger.warning("Failed to clean Qdrant for project %d: %s", project_id, exc)

    # Clean up on-disk files
    doc_dir = _project_dir(project_id)
    if doc_dir.exists():
        shutil.rmtree(doc_dir, ignore_errors=True)

    # Nullify project_id on associated resources (SET NULL handled by FK, but let's be explicit)
    db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.project_id == project_id).update(
        {"project_id": None, "approved": False}
    )
    db.query(ThreatReportModel).filter(ThreatReportModel.project_id == project_id).update(
        {"project_id": None, "approved": False}
    )
    db.query(TCReportModel).filter(TCReportModel.project_id == project_id).update(
        {"project_id": None, "approved": False}
    )
    db.query(Scan).filter(Scan.project_id == project_id).update({"project_id": None})

    db.delete(project)
    db.commit()


# ─────────────────────────────────────────────────────────────────────────────
# Document management
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/{project_id}/documents", response_model=List[ProjectDocumentResponse])
def list_project_documents(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all RAG documents for a project."""
    _get_project_or_404(project_id, db, current_user)
    docs = db.query(ProjectDocument).filter(ProjectDocument.project_id == project_id).all()
    return [ProjectDocumentResponse.model_validate(d) for d in docs]


@router.post("/{project_id}/documents/upload", response_model=List[ProjectDocumentResponse], status_code=status.HTTP_201_CREATED)
async def upload_project_documents(
    project_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload file(s) to project RAG. Supports JSON, MD, PDF, DOCX (10 MB max each)."""
    _get_project_or_404(project_id, db, current_user)

    doc_dir = _project_dir(project_id)
    doc_dir.mkdir(parents=True, exist_ok=True)

    created_docs = []
    rag = _get_rag_service()

    for upload_file in files:
        filename = upload_file.filename or "unnamed"
        # Security: prevent path traversal
        if ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(status_code=400, detail=f"Invalid filename: {filename}")

        ext = Path(filename).suffix.lower()
        if ext not in _ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {ext}. Allowed: {', '.join(_ALLOWED_EXTENSIONS)}",
            )

        content = await upload_file.read()
        if len(content) > _MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail=f"File too large: {filename} (max 10 MB)")

        file_path = doc_dir / filename
        file_path.write_bytes(content)

        # Ingest into Qdrant
        chunk_count = 0
        try:
            chunk_count = rag.ingest_project_document(
                project_id=project_id,
                file_path=file_path,
                label=filename,
            )
        except Exception as exc:
            logger.error("Failed to ingest %s for project %d: %s", filename, project_id, exc)

        doc = ProjectDocument(
            project_id=project_id,
            doc_type=ProjectDocumentType.UPLOAD.value,
            label=filename,
            filename=str(file_path),
            ingested=chunk_count > 0,
            chunk_count=chunk_count,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        created_docs.append(ProjectDocumentResponse.model_validate(doc))

    return created_docs


@router.delete("/{project_id}/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_document(
    project_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a document from project RAG and delete from disk."""
    _get_project_or_404(project_id, db, current_user)
    doc = db.query(ProjectDocument).filter(
        ProjectDocument.id == doc_id,
        ProjectDocument.project_id == project_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from Qdrant
    try:
        rag = _get_rag_service()
        rag.delete_single_project_doc(project_id, doc.label)
    except Exception as exc:
        logger.warning("Failed to remove Qdrant docs for doc %d: %s", doc_id, exc)

    # Remove from disk if it's an uploaded file
    if doc.filename:
        file_path = Path(doc.filename)
        if file_path.exists():
            file_path.unlink()

    # If it was an approved analysis/TC, reset the approved flag
    if doc.doc_type == ProjectDocumentType.APPROVED_ANALYSIS.value and doc.source_id:
        analysis = db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.id == doc.source_id).first()
        if analysis:
            analysis.approved = False
    elif doc.doc_type == ProjectDocumentType.APPROVED_TC.value and doc.source_id:
        tc = db.query(TCReportModel).filter(TCReportModel.id == int(doc.source_id)).first()
        if tc:
            tc.approved = False

    db.delete(doc)
    db.commit()


@router.post("/{project_id}/documents/{doc_id}/reingest", response_model=ProjectDocumentResponse)
def reingest_project_document(
    project_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Re-ingest a document into the project RAG."""
    _get_project_or_404(project_id, db, current_user)
    doc = db.query(ProjectDocument).filter(
        ProjectDocument.id == doc_id,
        ProjectDocument.project_id == project_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    rag = _get_rag_service()

    # Delete old chunks first
    rag.delete_single_project_doc(project_id, doc.label)

    chunk_count = 0
    if doc.doc_type == ProjectDocumentType.UPLOAD.value and doc.filename:
        file_path = Path(doc.filename)
        if file_path.exists():
            chunk_count = rag.ingest_project_document(project_id, file_path, doc.label)
    elif doc.doc_type == ProjectDocumentType.APPROVED_ANALYSIS.value and doc.source_id:
        analysis = db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.id == doc.source_id).first()
        if analysis and analysis.report_json:
            summary = analysis.report_json.get("executive_summary", "") or str(analysis.report_json)[:2000]
            chunk_count = rag.ingest_approved_analysis(
                project_id, analysis.id, analysis.architecture_text, summary,
            )
    elif doc.doc_type == ProjectDocumentType.APPROVED_TC.value and doc.source_id:
        tc = db.query(TCReportModel).filter(TCReportModel.id == int(doc.source_id)).first()
        if tc:
            summary = tc.content[:2000] if tc.content else str(tc.test_cases)[:2000]
            chunk_count = rag.ingest_approved_tc(project_id, int(doc.source_id), summary)

    doc.ingested = chunk_count > 0
    doc.chunk_count = chunk_count
    db.commit()
    db.refresh(doc)
    return ProjectDocumentResponse.model_validate(doc)


# ─────────────────────────────────────────────────────────────────────────────
# Approval workflow
# ─────────────────────────────────────────────────────────────────────────────


@router.post("/{project_id}/approve/analysis/{analysis_id}", response_model=ProjectDocumentResponse, status_code=status.HTTP_201_CREATED)
def approve_analysis(
    project_id: int,
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve a threat analysis for inclusion in project-specific RAG."""
    _get_project_or_404(project_id, db, current_user)

    analysis = db.query(ThreatAnalysisModel).filter(
        ThreatAnalysisModel.id == analysis_id,
        ThreatAnalysisModel.user_id == current_user.id,
    ).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    # Check not already approved for this project
    existing = db.query(ProjectDocument).filter(
        ProjectDocument.project_id == project_id,
        ProjectDocument.doc_type == ProjectDocumentType.APPROVED_ANALYSIS.value,
        ProjectDocument.source_id == analysis_id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Analysis already approved for this project")

    # Set approved flag and project_id on the analysis
    analysis.approved = True
    analysis.project_id = project_id

    # Ingest into Qdrant
    rag = _get_rag_service()
    summary = ""
    if analysis.report_json:
        summary = analysis.report_json.get("executive_summary", "") or str(analysis.report_json)[:2000]

    chunk_count = 0
    try:
        chunk_count = rag.ingest_approved_analysis(
            project_id=project_id,
            analysis_id=analysis_id,
            architecture_text=analysis.architecture_text,
            report_summary=summary,
        )
    except Exception as exc:
        logger.error("Failed to ingest approved analysis %s: %s", analysis_id, exc)

    doc = ProjectDocument(
        project_id=project_id,
        doc_type=ProjectDocumentType.APPROVED_ANALYSIS.value,
        label=f"Threat Analysis: {analysis_id[:8]}…",
        source_id=analysis_id,
        ingested=chunk_count > 0,
        chunk_count=chunk_count,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return ProjectDocumentResponse.model_validate(doc)


@router.delete("/{project_id}/approve/analysis/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def unapprove_analysis(
    project_id: int,
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a threat analysis from project RAG."""
    _get_project_or_404(project_id, db, current_user)

    doc = db.query(ProjectDocument).filter(
        ProjectDocument.project_id == project_id,
        ProjectDocument.doc_type == ProjectDocumentType.APPROVED_ANALYSIS.value,
        ProjectDocument.source_id == analysis_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Approved analysis not found")

    # Remove from Qdrant
    try:
        rag = _get_rag_service()
        rag.delete_single_project_doc(project_id, doc.label)
    except Exception as exc:
        logger.warning("Failed to remove Qdrant docs for analysis %s: %s", analysis_id, exc)

    # Reset approved flag
    analysis = db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.id == analysis_id).first()
    if analysis:
        analysis.approved = False

    db.delete(doc)
    db.commit()


@router.post("/{project_id}/approve/tc/{report_id}", response_model=ProjectDocumentResponse, status_code=status.HTTP_201_CREATED)
def approve_tc_report(
    project_id: int,
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve a test case report for inclusion in project-specific RAG."""
    _get_project_or_404(project_id, db, current_user)

    tc = db.query(TCReportModel).filter(
        TCReportModel.id == report_id,
        TCReportModel.user_id == current_user.id,
    ).first()
    if not tc:
        raise HTTPException(status_code=404, detail="TC report not found")

    # Check not already approved
    existing = db.query(ProjectDocument).filter(
        ProjectDocument.project_id == project_id,
        ProjectDocument.doc_type == ProjectDocumentType.APPROVED_TC.value,
        ProjectDocument.source_id == str(report_id),
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="TC report already approved for this project")

    tc.approved = True
    tc.project_id = project_id

    rag = _get_rag_service()
    summary = tc.content[:2000] if tc.content else str(tc.test_cases)[:2000]

    chunk_count = 0
    try:
        chunk_count = rag.ingest_approved_tc(
            project_id=project_id,
            tc_report_id=report_id,
            summary_text=summary,
        )
    except Exception as exc:
        logger.error("Failed to ingest approved TC %d: %s", report_id, exc)

    doc = ProjectDocument(
        project_id=project_id,
        doc_type=ProjectDocumentType.APPROVED_TC.value,
        label=f"Test Cases: {tc.source_label}",
        source_id=str(report_id),
        ingested=chunk_count > 0,
        chunk_count=chunk_count,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return ProjectDocumentResponse.model_validate(doc)


@router.delete("/{project_id}/approve/tc/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def unapprove_tc_report(
    project_id: int,
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a TC report from project RAG."""
    _get_project_or_404(project_id, db, current_user)

    doc = db.query(ProjectDocument).filter(
        ProjectDocument.project_id == project_id,
        ProjectDocument.doc_type == ProjectDocumentType.APPROVED_TC.value,
        ProjectDocument.source_id == str(report_id),
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Approved TC report not found")

    try:
        rag = _get_rag_service()
        rag.delete_single_project_doc(project_id, doc.label)
    except Exception as exc:
        logger.warning("Failed to remove Qdrant docs for TC %d: %s", report_id, exc)

    tc = db.query(TCReportModel).filter(TCReportModel.id == report_id).first()
    if tc:
        tc.approved = False

    db.delete(doc)
    db.commit()


# ─────────────────────────────────────────────────────────────────────────────
# RAG status
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/{project_id}/rag/status", response_model=ProjectRAGStatusResponse)
def get_project_rag_status(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get RAG stats for a specific project."""
    project = _get_project_or_404(project_id, db, current_user)

    docs = db.query(ProjectDocument).filter(ProjectDocument.project_id == project_id).all()
    total_documents = len(docs)
    ingested_documents = sum(1 for d in docs if d.ingested)
    total_chunks = sum(d.chunk_count for d in docs)

    approved_analyses = db.query(ThreatAnalysisModel).filter(
        ThreatAnalysisModel.project_id == project_id,
        ThreatAnalysisModel.approved == True,
    ).count()
    approved_tcs = db.query(TCReportModel).filter(
        TCReportModel.project_id == project_id,
        TCReportModel.approved == True,
    ).count()

    return ProjectRAGStatusResponse(
        project_id=project.id,
        project_name=project.name,
        total_documents=total_documents,
        ingested_documents=ingested_documents,
        total_chunks=total_chunks,
        approved_analyses=approved_analyses,
        approved_tcs=approved_tcs,
    )
