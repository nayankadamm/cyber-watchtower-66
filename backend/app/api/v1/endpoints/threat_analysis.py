"""
threat_analysis.py — REST API endpoints for component-wise threat analysis.

Endpoints:
  POST /run            Async run (returns job_id + analysis_id)
  POST /stream         SSE streaming analysis with progress events
  GET  /               List analyses for the current user
  GET  /rag/status     Qdrant / RAG service health
  GET  /{id}           Full analysis (use ?full=true for report_json)
  GET  /{id}/components               List all components
  GET  /{id}/components/{comp_id}     Detailed component analysis
  GET  /{id}/interactions             All interaction analyses
  GET  /{id}/threats                  All threats (filterable by risk_level, stride_category)
  GET  /{id}/mitigations              Prioritised mitigations
  DELETE /{id}                        Delete analysis

All endpoints require JWT authentication.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import User
from app.models.threat_analysis import (
    ThreatAnalysis as ThreatAnalysisModel,
    AnalyzedComponent,
    AnalyzedInterface,
    AnalyzedThreat,
    AnalyzedControl,
    AnalysisStatus,
)
from app.schemas.threat_analysis import (
    ThreatAnalysisRequest,
    ThreatAnalysisListItem,
    ThreatAnalysisResponse,
    ComponentSummary,
    ComponentDetailResponse,
    ThreatItem,
    AttackSurfaceItem,
    AssetItem,
    DesignFlawItem,
    ControlItem,
    MitigationItem,
    InteractionSummary,
    AsyncJobResponse,
    RAGStatusResponse,
    ThreatSummaryResponse,
)
from app.ai_modules.core.llm_client import LLMConfig
from app.ai_modules.core.rag_service import get_rag_service
from app.ai_modules.threat_modeler.threat_analysis_runner import ThreatAnalysisRunner
from app.services.ai_job_manager import ai_job_manager

logger = logging.getLogger("threat_analysis.api")

router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_analysis_or_404(
    analysis_id: str, db: Session, current_user: User
) -> ThreatAnalysisModel:
    """Fetch ThreatAnalysis by ID, asserting ownership."""
    obj = db.query(ThreatAnalysisModel).filter(
        ThreatAnalysisModel.id == analysis_id,
        ThreatAnalysisModel.user_id == current_user.id,
    ).first()
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Threat analysis '{analysis_id}' not found",
        )
    return obj


def _make_llm_config(req: ThreatAnalysisRequest) -> LLMConfig:
    kwargs: dict = dict(
        backend=req.backend,
        model=req.model,
        api_key=req.api_key,
        ollama_url=req.ollama_url,
        lmstudio_url=req.lmstudio_url,
    )
    if req.temperature is not None:
        kwargs["temperature"] = req.temperature
    if req.max_tokens is not None:
        kwargs["max_tokens"] = req.max_tokens
    if req.top_p is not None:
        kwargs["top_p"] = req.top_p
    if req.repeat_penalty is not None:
        kwargs["repeat_penalty"] = req.repeat_penalty
    return LLMConfig(**kwargs)


def _build_runner(req: ThreatAnalysisRequest) -> ThreatAnalysisRunner:
    return ThreatAnalysisRunner(
        llm_config=_make_llm_config(req),
        domain=req.domain,
        compliance=req.compliance,
        enable_rag=req.enable_rag,
    )


def _build_list_item(obj: ThreatAnalysisModel) -> ThreatAnalysisListItem:
    return ThreatAnalysisListItem(
        id=obj.id,
        status=obj.status,
        project_id=obj.project_id,
        approved=obj.approved or False,
        domain=obj.domain,
        compliance=obj.compliance or [],
        model=obj.model,
        backend=obj.backend,
        total_components=obj.total_components,
        total_threats=obj.total_threats,
        total_design_flaws=obj.total_design_flaws,
        rag_enabled=obj.rag_enabled,
        created_at=obj.created_at,
        db_created_at=obj.db_created_at.isoformat() if obj.db_created_at else None,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Background task helper
# ─────────────────────────────────────────────────────────────────────────────

def _run_analysis_background(
    analysis_id: str,
    job_id: str,
    architecture_text: str,
    req: ThreatAnalysisRequest,
    user_id: int,
    db_url: str,
) -> None:
    """
    Runs inside FastAPI BackgroundTasks.
    Creates its own DB session (cannot reuse the request-scope session).
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    logger.info("[API] Background task started — analysis_id=%s", analysis_id)

    try:
        # Create a fresh DB session for the background thread
        engine = create_engine(db_url, pool_pre_ping=True)
        LocalSession = sessionmaker(bind=engine)
        db = LocalSession()

        runner = _build_runner(req)
        runner.bootstrap_rag()

        report = runner.run(
            architecture_text=architecture_text,
            job_id=job_id,
            domain=req.domain,
            compliance=req.compliance,
            project_id=req.project_id,
        )

        # Persist
        record = runner.persist(report, db, user_id, analysis_id=analysis_id)
        db.commit()

        # Update job as completed
        ai_job_manager.update_job_success(job_id, {
            "analysis_id": analysis_id,
            "total_threats": report.summary.total_threats,
            "total_components": len(report.component_analyses),
        })
        logger.info("[API] Background task completed — analysis_id=%s", analysis_id)

    except Exception as exc:
        logger.error("[API] Background task failed — analysis_id=%s: %s", analysis_id, exc, exc_info=True)
        ai_job_manager.update_job_error(job_id, str(exc))
        # Mark analysis as failed in DB
        try:
            db = LocalSession()
            obj = db.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.id == analysis_id).first()
            if obj:
                obj.status = AnalysisStatus.FAILED
                obj.errors = [str(exc)]
                db.commit()
        except Exception:
            pass
    finally:
        try:
            db.close()
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/run", response_model=AsyncJobResponse, status_code=status.HTTP_202_ACCEPTED)
def run_analysis(
    req: ThreatAnalysisRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AsyncJobResponse:
    """
    Trigger a full component-wise threat analysis asynchronously.

    Returns immediately with a `job_id` and `analysis_id`.
    Poll `GET /api/v1/ai/jobs/{job_id}` for progress.
    Retrieve the result via `GET /api/v1/threat-analysis/{analysis_id}`.
    """
    analysis_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())

    logger.info(
        "[API] run_analysis user=%d analysis_id=%s backend=%s model=%s",
        current_user.id, analysis_id, req.backend, req.model,
    )

    # Create a placeholder DB record so /list works immediately
    # Validate project ownership if project_id is provided
    if req.project_id:
        from app.models.project import Project
        project = db.query(Project).filter(
            Project.id == req.project_id,
            Project.user_id == current_user.id,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

    placeholder = ThreatAnalysisModel(
        id=analysis_id,
        user_id=current_user.id,
        project_id=req.project_id,
        architecture_text=req.architecture_text[:1000] + ("…" if len(req.architecture_text) > 1000 else ""),
        domain=req.domain,
        compliance=req.compliance,
        model=req.model,
        backend=req.backend,
        rag_enabled=req.enable_rag,
        status=AnalysisStatus.RUNNING,
        job_id=job_id,
        errors=[],
    )
    db.add(placeholder)
    db.commit()
    logger.debug("[API] Placeholder record created analysis_id=%s", analysis_id)

    # Register job in AIJobManager
    ai_job_manager.create_job(job_id, "threat_analysis", metadata={
        "analysis_id": analysis_id,
        "backend": req.backend,
        "model": req.model,
    })

    # Get DB URL for background task (can't share session across threads)
    from app.database import DATABASE_URL
    background_tasks.add_task(
        _run_analysis_background,
        analysis_id=analysis_id,
        job_id=job_id,
        architecture_text=req.architecture_text,
        req=req,
        user_id=current_user.id,
        db_url=DATABASE_URL,
    )

    return AsyncJobResponse(
        job_id=job_id,
        analysis_id=analysis_id,
        status="running",
        message="Component-wise threat analysis started",
    )


@router.post("/stream")
async def stream_analysis(
    req: ThreatAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Run threat analysis with Server-Sent Events streaming of progress.

    Yields:
      data: {"type": "progress", "percent": int, "message": str}
      data: {"type": "node_complete", "node": str}
      data: {"type": "report", "data": {...}}
      data: {"type": "error", "message": str}
    """
    analysis_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())

    logger.info(
        "[API] stream_analysis user=%d analysis_id=%s",
        current_user.id, analysis_id,
    )

    runner = _build_runner(req)
    runner.bootstrap_rag()

    async def _event_generator():
        final_report_data = None
        try:
            async for event in runner.stream(
                architecture_text=req.architecture_text,
                job_id=job_id,
                domain=req.domain,
                compliance=req.compliance,
                project_id=req.project_id,
            ):
                if event.get("type") == "report":
                    final_report_data = event.get("data")
                yield f"data: {json.dumps(event)}\n\n"

            # Persist the report after streaming completes
            if final_report_data:
                from app.ai_modules.threat_modeler.models import ThreatAnalysisReport
                try:
                    report = ThreatAnalysisReport.model_validate(final_report_data)
                    runner.persist(report, db, current_user.id, analysis_id=analysis_id)
                    db.commit()
                    yield f"data: {json.dumps({'type': 'persisted', 'analysis_id': analysis_id})}\n\n"
                except Exception as persist_exc:
                    logger.error("[API] Persist failed: %s", persist_exc)
                    yield f"data: {json.dumps({'type': 'warning', 'message': f'Result not persisted: {persist_exc}'})}\n\n"

        except Exception as exc:
            logger.error("[API] Streaming error: %s", exc, exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
            "X-Analysis-Id": analysis_id,
        },
    )


@router.get("/", response_model=List[ThreatAnalysisListItem])
def list_analyses(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    domain: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    project_id: Optional[int] = Query(None, description="Filter by project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[ThreatAnalysisListItem]:
    """List all threat analyses for the current user."""
    q = db.query(ThreatAnalysisModel).filter(
        ThreatAnalysisModel.user_id == current_user.id
    )
    if project_id is not None:
        q = q.filter(ThreatAnalysisModel.project_id == project_id)
    if domain:
        q = q.filter(ThreatAnalysisModel.domain == domain)
    if status_filter:
        q = q.filter(ThreatAnalysisModel.status == status_filter)
    records = q.order_by(ThreatAnalysisModel.db_created_at.desc()).offset(skip).limit(limit).all()
    logger.debug("[API] list_analyses user=%d count=%d", current_user.id, len(records))
    return [_build_list_item(r) for r in records]


@router.get("/rag/status", response_model=RAGStatusResponse)
def rag_status() -> RAGStatusResponse:
    """Return Qdrant / RAG service health and collection sizes."""
    rag = get_rag_service()
    available = rag.is_available()
    kb_count = rag.collection_count("security_knowledge") if available else 0
    hist_count = rag.collection_count("project_history") if available else 0

    from app.ai_modules.core.rag_service import HAS_QDRANT, HAS_SENTENCE_TRANSFORMERS
    return RAGStatusResponse(
        qdrant_available=available,
        sentence_transformers_available=HAS_SENTENCE_TRANSFORMERS,
        security_knowledge_count=kb_count,
        project_history_count=hist_count,
        message=(
            "RAG service operational" if available
            else "RAG unavailable — ensure Qdrant is running and sentence-transformers is installed"
        ),
    )


@router.post("/rag/bootstrap")
def bootstrap_rag(
    force: bool = Query(False),
    current_user: User = Depends(get_current_user),
):
    """Trigger security KB ingestion into Qdrant (one-time setup or re-ingestion)."""
    logger.info("[API] Manual RAG bootstrap requested by user=%d force=%s", current_user.id, force)
    rag = get_rag_service()
    if not rag.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Qdrant is not available",
        )
    rag.ensure_collections()
    rag.ingest_security_kb(force=force)
    kb_count = rag.collection_count("security_knowledge")
    return {"message": "Bootstrap complete", "security_knowledge_count": kb_count}


@router.get("/{analysis_id}", response_model=ThreatAnalysisResponse)
def get_analysis(
    analysis_id: str,
    full: bool = Query(False, description="Include full report_json in response"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ThreatAnalysisResponse:
    """Retrieve a completed threat analysis."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)

    components = [
        ComponentSummary(
            name=c.name,
            comp_type=c.comp_type,
            trust_zone=c.trust_zone or "",
            data_classification=c.data_classification,
            threat_count=c.threat_count,
            flaw_count=c.flaw_count,
            control_count=c.control_count,
        )
        for c in obj.components
    ]

    report_json_field: Dict[str, Any] = obj.report_json if (full and obj.report_json) else {}
    summary_data = report_json_field.get("summary", {}) if full and obj.report_json else {}

    return ThreatAnalysisResponse(
        id=obj.id,
        status=obj.status,
        domain=obj.domain,
        compliance=obj.compliance or [],
        model=obj.model,
        backend=obj.backend,
        rag_enabled=obj.rag_enabled,
        total_components=obj.total_components,
        total_threats=obj.total_threats,
        total_design_flaws=obj.total_design_flaws,
        architecture_text=obj.architecture_text,
        components=components,
        summary=ThreatSummaryResponse(
            total_threats=obj.total_threats,
            by_risk_level=summary_data.get("by_risk_level", {}),
            by_stride_category=summary_data.get("by_stride_category", {}),
            top_components_by_risk=summary_data.get("top_components_by_risk", []),
            design_flaw_count=obj.total_design_flaws,
            missing_controls_count=summary_data.get("missing_controls_count", 0),
        ),
        errors=obj.errors or [],
        created_at=obj.created_at,
        report_json=obj.report_json if full else None,
    )


@router.get("/{analysis_id}/components", response_model=List[ComponentSummary])
def list_components(
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[ComponentSummary]:
    """List all analyzed components for a threat analysis."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)
    return [
        ComponentSummary(
            name=c.name,
            comp_type=c.comp_type,
            trust_zone=c.trust_zone or "",
            data_classification=c.data_classification,
            threat_count=c.threat_count,
            flaw_count=c.flaw_count,
            control_count=c.control_count,
        )
        for c in obj.components
    ]


@router.get("/{analysis_id}/components/{component_name}", response_model=ComponentDetailResponse)
def get_component_detail(
    analysis_id: str,
    component_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ComponentDetailResponse:
    """
    Get detailed threat analysis for a specific component.
    Reads from the full report_json snapshot.
    """
    obj = _get_analysis_or_404(analysis_id, db, current_user)
    if not obj.report_json:
        raise HTTPException(status_code=404, detail="Report data not available")

    # Find the component analysis in the JSON snapshot
    component_analyses = obj.report_json.get("component_analyses", [])
    ca_data = next(
        (ca for ca in component_analyses
         if ca.get("component", {}).get("name", "").lower() == component_name.lower()),
        None,
    )
    if ca_data is None:
        raise HTTPException(
            status_code=404,
            detail=f"Component '{component_name}' not found in analysis '{analysis_id}'",
        )

    comp = ca_data.get("component", {})
    return ComponentDetailResponse(
        name=comp.get("name", ""),
        comp_type=comp.get("type", ""),
        description=comp.get("description", ""),
        technology=comp.get("technology", ""),
        trust_zone=comp.get("trust_zone", ""),
        data_classification=comp.get("data_classification", ""),
        assets=[
            AssetItem(
                name=a.get("name", ""),
                type=a.get("type", ""),
                sensitivity=a.get("sensitivity", ""),
                description=a.get("description", ""),
            )
            for a in ca_data.get("assets", [])
        ],
        attack_surfaces=[
            AttackSurfaceItem(
                surface_type=s.get("surface_type", ""),
                exposure=s.get("exposure", ""),
                authentication_required=s.get("authentication_required", True),
                description=s.get("description", ""),
                details=s.get("details", []),
            )
            for s in ca_data.get("attack_surfaces", [])
        ],
        threats=[
            ThreatItem(
                id=t.get("id", ""),
                title=t.get("title", ""),
                description=t.get("description", ""),
                stride_category=t.get("stride_category", ""),
                risk_level=t.get("risk_level", ""),
                affected_components=t.get("affected_components", []),
                cwe_id=t.get("cwe_id"),
                mitre_technique_id=t.get("mitre_technique_id"),
                attack_vector=t.get("attack_vector", ""),
                impact=t.get("impact", ""),
                likelihood=t.get("likelihood", ""),
            )
            for t in ca_data.get("threats", [])
        ],
        design_flaws=[
            DesignFlawItem(
                id=f.get("id", ""),
                title=f.get("title", ""),
                description=f.get("description", ""),
                severity=f.get("severity", ""),
                recommendation=f.get("recommendation", ""),
                category=f.get("category", ""),
                affected_components=f.get("affected_components", []),
            )
            for f in ca_data.get("design_flaws", [])
        ],
        security_controls=[
            ControlItem(
                id=c.get("id", ""),
                title=c.get("title", ""),
                control_type=c.get("control_type", ""),
                implementation_status=c.get("implementation_status", ""),
                description=c.get("description", ""),
                addresses_threats=c.get("addresses_threats", []),
                implementation_notes=c.get("implementation_notes", ""),
            )
            for c in ca_data.get("security_controls", [])
        ],
        rag_context_used=ca_data.get("rag_context_used", False),
        analysis_notes=ca_data.get("analysis_notes", ""),
    )


@router.get("/{analysis_id}/interactions", response_model=List[InteractionSummary])
def list_interactions(
    analysis_id: str,
    trust_boundary_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[InteractionSummary]:
    """List inter-component interaction analyses."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)

    iface_records = obj.interfaces
    if trust_boundary_only:
        iface_records = [i for i in iface_records if i.trust_boundary_crossed]

    # Enrich with threat data from JSON snapshot
    ia_map: Dict[str, Any] = {}
    if obj.report_json:
        for ia in obj.report_json.get("interaction_analyses", []):
            key = f"{ia.get('source_component')}→{ia.get('target_component')}"
            ia_map[key] = ia

    results = []
    for iface in iface_records:
        key = f"{iface.source_component}→{iface.target_component}"
        ia_data = ia_map.get(key, {})
        results.append(InteractionSummary(
            source_component=iface.source_component,
            target_component=iface.target_component,
            protocol=iface.protocol or "",
            encryption=iface.encryption,
            trust_boundary_crossed=iface.trust_boundary_crossed,
            threat_count=iface.threat_count,
            threats=[
                ThreatItem(
                    id=t.get("id", ""),
                    title=t.get("title", ""),
                    description=t.get("description", ""),
                    stride_category=t.get("stride_category", ""),
                    risk_level=t.get("risk_level", ""),
                    affected_components=t.get("affected_components", []),
                    cwe_id=t.get("cwe_id"),
                    mitre_technique_id=t.get("mitre_technique_id"),
                    attack_vector=t.get("attack_vector", ""),
                    impact=t.get("impact", ""),
                    likelihood=t.get("likelihood", ""),
                )
                for t in ia_data.get("threats", [])
            ],
            design_flaws=[
                DesignFlawItem(
                    id=f.get("id", ""),
                    title=f.get("title", ""),
                    description=f.get("description", ""),
                    severity=f.get("severity", ""),
                    recommendation=f.get("recommendation", ""),
                    category=f.get("category", ""),
                    affected_components=f.get("affected_components", []),
                )
                for f in ia_data.get("design_flaws", [])
            ],
        ))
    return results


@router.get("/{analysis_id}/threats", response_model=List[ThreatItem])
def list_threats(
    analysis_id: str,
    risk_level: Optional[str] = Query(None, description="Filter by: Critical|High|Medium|Low"),
    stride_category: Optional[str] = Query(None),
    component: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[ThreatItem]:
    """List all threats for an analysis (filterable)."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)

    q = db.query(AnalyzedThreat).filter(AnalyzedThreat.analysis_id == analysis_id)
    if risk_level:
        q = q.filter(AnalyzedThreat.risk_level == risk_level)
    if stride_category:
        q = q.filter(AnalyzedThreat.stride_category == stride_category)

    threat_records = q.offset(skip).limit(limit).all()

    # Enrich from JSON snapshot to get full description / impact
    threat_detail_map: Dict[str, Any] = {}
    if obj.report_json:
        for t in obj.report_json.get("all_threats", []):
            threat_detail_map[t.get("id", "")] = t

    results = []
    for tr in threat_records:
        if component and component.lower() not in [c.lower() for c in (tr.affected_components or [])]:
            continue
        detail = threat_detail_map.get(tr.threat_id, {})
        results.append(ThreatItem(
            id=tr.threat_id,
            title=tr.title,
            description=detail.get("description", ""),
            stride_category=tr.stride_category,
            risk_level=tr.risk_level,
            affected_components=tr.affected_components or [],
            cwe_id=tr.cwe_id,
            mitre_technique_id=tr.mitre_technique_id,
            attack_vector=detail.get("attack_vector", ""),
            impact=detail.get("impact", ""),
            likelihood=detail.get("likelihood", ""),
        ))

    return results


@router.get("/{analysis_id}/mitigations", response_model=List[MitigationItem])
def list_mitigations(
    analysis_id: str,
    priority_max: int = Query(5, ge=1, le=5),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[MitigationItem]:
    """Return the prioritised mitigation roadmap."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)
    if not obj.report_json:
        return []

    mitigations = obj.report_json.get("prioritized_mitigations", [])
    return [
        MitigationItem(
            threat_id=m.get("threat_id", ""),
            control_id=m.get("control_id"),
            title=m.get("title", ""),
            description=m.get("description", ""),
            residual_risk=m.get("residual_risk", ""),
            priority=m.get("priority", 3),
            effort=m.get("effort", "Medium"),
        )
        for m in mitigations
        if m.get("priority", 5) <= priority_max
    ]


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_analysis(
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a threat analysis and all its normalised records."""
    obj = _get_analysis_or_404(analysis_id, db, current_user)
    logger.info("[API] Deleting analysis id=%s user=%d", analysis_id, current_user.id)
    db.delete(obj)
    db.commit()
