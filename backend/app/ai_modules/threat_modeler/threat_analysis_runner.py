"""
threat_analysis_runner.py — High-level orchestrator for the component-wise
threat analysis pipeline.

Usage::

    from app.ai_modules.threat_modeler.threat_analysis_runner import ThreatAnalysisRunner
    from app.ai_modules.core.llm_client import LLMConfig

    runner = ThreatAnalysisRunner(
        llm_config=LLMConfig(backend="ollama", model="llama3.1:8b"),
        domain="ecommerce",
        compliance=["pci-dss"],
    )
    report = runner.run(architecture_text)

    # Or with SSE streaming (progress events):
    async for event in runner.stream(architecture_text):
        print(event)

Responsibilities:
  - Bootstrap the RAG service (ensure_collections + ingest_security_kb)
  - Create / update AIJobManager jobs for progress tracking
  - Invoke the LangGraph pipeline
  - Persist results to the database (SQLAlchemy)
  - Index completed analyses in Qdrant project_history
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

from pydantic import BaseModel

from app.ai_modules.core.llm_client import LLMClient, LLMConfig
from app.ai_modules.core.rag_service import RAGService, get_rag_service
from app.ai_modules.threat_modeler.models import ThreatAnalysisReport
from app.ai_modules.threat_modeler.threat_analysis_graph import (
    ThreatAnalysisState,
    AnalysisConfig,
    get_compiled_graph,
)

logger = logging.getLogger("threat_analysis.runner")


# ─────────────────────────────────────────────────────────────────────────────
# Runner configuration
# ─────────────────────────────────────────────────────────────────────────────

class RunnerConfig(BaseModel):
    """All parameters needed to run one threat analysis."""

    llm_config: LLMConfig = LLMConfig()
    domain: Optional[str] = None
    compliance: List[str] = []
    job_id: Optional[str] = None   # if set, progress is posted to AIJobManager
    enable_rag: bool = True         # if False, RAG retrieval is skipped
    max_components: int = 20        # Guard: skip analysis if architecture has >N components


# ─────────────────────────────────────────────────────────────────────────────
# ThreatAnalysisRunner
# ─────────────────────────────────────────────────────────────────────────────

class ThreatAnalysisRunner:
    """
    Orchestrates the full LangGraph threat analysis pipeline.

    A single instance can be reused for multiple runs.
    """

    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        domain: Optional[str] = None,
        compliance: Optional[List[str]] = None,
        enable_rag: bool = True,
        rag_service: Optional[RAGService] = None,
    ) -> None:
        self.llm_config = llm_config or LLMConfig.from_env()
        self.domain = domain
        self.compliance = compliance or []
        self.enable_rag = enable_rag
        self._rag: RAGService = rag_service or get_rag_service()
        self._graph = get_compiled_graph()
        logger.info(
            "[Runner] Initialised — backend=%s model=%s domain=%s rag=%s",
            self.llm_config.backend, self.llm_config.model, domain, enable_rag,
        )

    # ── RAG bootstrap ─────────────────────────────────────────────────────

    def bootstrap_rag(self, force: bool = False) -> None:
        """
        Ensure Qdrant collections exist and security KB is ingested.
        Safe to call multiple times (idempotent unless force=True).
        Should be called once on application startup.
        """
        if not self.enable_rag:
            return
        logger.info("[Runner] Bootstrapping RAG service")
        self._rag.ensure_collections()
        self._rag.ingest_security_kb(force=force)

    # ── Synchronous run ───────────────────────────────────────────────────

    def run(
        self,
        architecture_text: str,
        job_id: Optional[str] = None,
        domain: Optional[str] = None,
        compliance: Optional[List[str]] = None,
    ) -> ThreatAnalysisReport:
        """
        Execute the full pipeline synchronously.

        Returns a ThreatAnalysisReport.  Never raises; errors are captured
        in report.errors.
        """
        run_id = job_id or str(uuid.uuid4())
        effective_domain = domain or self.domain
        effective_compliance = compliance if compliance is not None else self.compliance

        logger.info(
            "[Runner] Starting analysis run_id=%s len=%d domain=%s compliance=%s",
            run_id, len(architecture_text), effective_domain, effective_compliance,
        )

        # Progress callback posts to AIJobManager if job_id is provided
        progress_cb = _make_progress_callback(run_id) if job_id else None

        initial_state: ThreatAnalysisState = {
            "architecture_text": architecture_text,
            "domain": effective_domain,
            "compliance": effective_compliance,
            "parsed_architecture": None,
            "rag_context": {},
            "component_analyses": {},
            "interaction_analyses": [],
            "systemic_design_flaws": [],
            "all_controls": [],
            "all_mitigations": [],
            "report": None,
            "errors": [],
            "log": [],
            "start_time": time.time(),
        }

        analysis_config: AnalysisConfig = {
            "llm_config": self.llm_config,
            "rag_service": self._rag if self.enable_rag else None,
            "domain": effective_domain,
            "compliance": effective_compliance,
            "job_id": job_id,
            "progress_callback": progress_cb,
        }

        try:
            final_state = self._graph.invoke(
                initial_state,
                config={"configurable": analysis_config},
            )
            report: ThreatAnalysisReport = final_state.get("report")
            if report is None:
                logger.error("[Runner] Graph returned no report — run_id=%s", run_id)
                from datetime import datetime, timezone
                report = ThreatAnalysisReport(
                    architecture_text=architecture_text,
                    errors=final_state.get("errors", ["Graph produced no report"]),
                    pipeline_log=final_state.get("log", []),
                    created_at=datetime.now(timezone.utc).isoformat(),
                )
        except Exception as exc:
            logger.error("[Runner] Pipeline failed run_id=%s: %s", run_id, exc, exc_info=True)
            from datetime import datetime, timezone
            report = ThreatAnalysisReport(
                architecture_text=architecture_text,
                errors=[str(exc)],
                created_at=datetime.now(timezone.utc).isoformat(),
            )

        logger.info(
            "[Runner] Complete run_id=%s — %d threats, %d flaws, %d errors",
            run_id,
            report.summary.total_threats,
            report.summary.design_flaw_count,
            len(report.errors),
        )
        return report

    # ── Streaming run (yields progress + final report) ────────────────────

    async def stream(
        self,
        architecture_text: str,
        job_id: Optional[str] = None,
        domain: Optional[str] = None,
        compliance: Optional[List[str]] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Async generator that yields server-sent-event dicts:
          {"type": "progress", "percent": int, "message": str}
          {"type": "node_complete", "node": str, "data": {...}}
          {"type": "report", "data": <ThreatAnalysisReport as dict>}
          {"type": "error", "message": str}

        Uses LangGraph's astream_events under the hood.
        """
        import asyncio

        effective_domain = domain or self.domain
        effective_compliance = compliance if compliance is not None else self.compliance
        run_id = job_id or str(uuid.uuid4())

        logger.info("[Runner] Starting streaming analysis run_id=%s", run_id)

        initial_state: ThreatAnalysisState = {
            "architecture_text": architecture_text,
            "domain": effective_domain,
            "compliance": effective_compliance,
            "parsed_architecture": None,
            "rag_context": {},
            "component_analyses": {},
            "interaction_analyses": [],
            "systemic_design_flaws": [],
            "all_controls": [],
            "all_mitigations": [],
            "report": None,
            "errors": [],
            "log": [],
            "start_time": time.time(),
        }

        # In streaming mode, progress callback yields events via a queue
        queue: asyncio.Queue = asyncio.Queue()

        def _progress_cb(pct: int, msg: str) -> None:
            try:
                queue.put_nowait({"type": "progress", "percent": pct, "message": msg})
            except asyncio.QueueFull:
                pass

        analysis_config: AnalysisConfig = {
            "llm_config": self.llm_config,
            "rag_service": self._rag if self.enable_rag else None,
            "domain": effective_domain,
            "compliance": effective_compliance,
            "job_id": job_id,
            "progress_callback": _progress_cb,
        }

        final_report: Optional[ThreatAnalysisReport] = None
        pipeline_error: Optional[str] = None

        async def _run_pipeline() -> None:
            nonlocal final_report, pipeline_error
            try:
                # Run the synchronous graph in a thread executor
                loop = asyncio.get_event_loop()
                final_state = await loop.run_in_executor(
                    None,
                    lambda: self._graph.invoke(
                        initial_state,
                        config={"configurable": analysis_config},
                    ),
                )
                final_report = final_state.get("report")
            except Exception as exc:
                pipeline_error = str(exc)
                logger.error("[Runner] Streaming pipeline failed: %s", exc, exc_info=True)
            finally:
                queue.put_nowait({"type": "_done"})

        # Start pipeline in background
        pipeline_task = asyncio.create_task(_run_pipeline())

        # Drain progress events while pipeline runs
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue

            if event.get("type") == "_done":
                break
            yield event

        await pipeline_task

        if pipeline_error:
            yield {"type": "error", "message": pipeline_error}
        elif final_report is None:
            yield {"type": "error", "message": "Pipeline produced no report"}
        else:
            yield {"type": "report", "data": final_report.model_dump(mode="json")}
            logger.info(
                "[Runner] Stream complete run_id=%s — %d threats",
                run_id, final_report.summary.total_threats,
            )

    # ── Persistence ───────────────────────────────────────────────────────

    def persist(
        self,
        report: ThreatAnalysisReport,
        db_session: Any,
        user_id: int,
        analysis_id: Optional[str] = None,
    ) -> "ThreatAnalysisDBRecord":
        """
        Persist a ThreatAnalysisReport to the database.

        Returns a ThreatAnalysisDBRecord ORM object.
        Caller is responsible for db_session.commit().
        """
        from app.models.threat_analysis import (
            ThreatAnalysis as ThreatAnalysisModel,
            AnalyzedComponent,
            AnalyzedInterface,
            AnalyzedThreat,
            AnalyzedControl,
            AnalysisStatus,
        )

        aid = analysis_id or str(uuid.uuid4())
        logger.info("[Runner] Persisting analysis id=%s user_id=%d", aid, user_id)

        final_status = AnalysisStatus.COMPLETED if not report.errors else AnalysisStatus.PARTIAL

        # The /run endpoint pre-creates a placeholder row; update it if present,
        # otherwise create a fresh record (e.g. called from /stream or tests).
        parent = db_session.query(ThreatAnalysisModel).filter(ThreatAnalysisModel.id == aid).first()
        if parent is not None:
            parent.architecture_text = report.architecture_text[:50000]
            parent.report_json = report.model_dump(mode="json")
            parent.domain = report.domain
            parent.compliance = report.compliance
            parent.model = report.model_used
            parent.backend = report.backend_used
            parent.rag_enabled = report.rag_enabled
            parent.total_threats = report.summary.total_threats
            parent.total_design_flaws = report.summary.design_flaw_count
            parent.total_components = len(report.component_analyses)
            parent.errors = report.errors
            parent.status = final_status
            logger.debug("[Runner] Updated existing placeholder analysis_id=%s", aid)
        else:
            parent = ThreatAnalysisModel(
                id=aid,
                user_id=user_id,
                architecture_text=report.architecture_text[:50000],
                report_json=report.model_dump(mode="json"),
                domain=report.domain,
                compliance=report.compliance,
                model=report.model_used,
                backend=report.backend_used,
                rag_enabled=report.rag_enabled,
                total_threats=report.summary.total_threats,
                total_design_flaws=report.summary.design_flaw_count,
                total_components=len(report.component_analyses),
                errors=report.errors,
                status=final_status,
                created_at=report.created_at,
            )
            db_session.add(parent)
        db_session.flush()

        # Persist normalised component rows
        for comp_analysis in report.component_analyses:
            comp = comp_analysis.component
            db_comp = AnalyzedComponent(
                analysis_id=aid,
                name=comp.name,
                comp_type=comp.type.value,
                description=comp.description,
                technology=comp.technology,
                trust_zone=comp.trust_zone,
                data_classification=comp.data_classification.value,
                threat_count=len(comp_analysis.threats),
                flaw_count=len(comp_analysis.design_flaws),
                control_count=len(comp_analysis.security_controls),
            )
            db_session.add(db_comp)

        # Persist normalised interface rows
        for ia in report.interaction_analyses:
            db_iface = AnalyzedInterface(
                analysis_id=aid,
                source_component=ia.source_component,
                target_component=ia.target_component,
                protocol=ia.interface.protocol,
                encryption=ia.interface.encryption,
                trust_boundary_crossed=ia.trust_boundary_crossed,
                threat_count=len(ia.threats),
            )
            db_session.add(db_iface)

        # Persist normalised threat rows
        for threat in report.all_threats:
            db_threat = AnalyzedThreat(
                analysis_id=aid,
                threat_id=threat.id,
                title=threat.title,
                stride_category=threat.stride_category.value,
                risk_level=threat.risk_level.value,
                affected_components=threat.affected_components,
                cwe_id=threat.cwe_id,
                mitre_technique_id=threat.mitre_technique_id,
            )
            db_session.add(db_threat)

        # Persist normalised control rows
        for control in report.all_controls:
            db_ctrl = AnalyzedControl(
                analysis_id=aid,
                control_id=control.id,
                title=control.title,
                control_type=control.control_type.value,
                implementation_status=control.implementation_status.value,
                addresses_threats=control.addresses_threats,
            )
            db_session.add(db_ctrl)

        logger.info(
            "[Runner] Persisted analysis=%s components=%d threats=%d controls=%d",
            aid,
            len(report.component_analyses),
            len(report.all_threats),
            len(report.all_controls),
        )

        # Index into project history for future RAG retrieval
        if self.enable_rag and self._rag.is_available():
            summary_text = (
                f"Threat analysis for architecture with {len(report.component_analyses)} components, "
                f"{report.summary.total_threats} threats identified. "
                f"Top risk components: {', '.join(report.summary.top_components_by_risk[:3])}. "
                f"Domain: {report.domain}. Compliance: {', '.join(report.compliance)}."
            )
            self._rag.ingest_threat_report(
                analysis_id=aid,
                architecture_text=report.architecture_text,
                report_summary=summary_text,
                metadata={"domain": report.domain, "model": report.model_used},
            )

        return parent


# ─────────────────────────────────────────────────────────────────────────────
# AIJobManager integration
# ─────────────────────────────────────────────────────────────────────────────

def _make_progress_callback(job_id: str):
    """
    Returns a progress callback that posts to AIJobManager.
    Imported lazily to avoid circular imports.
    """
    try:
        from app.services.ai_job_manager import ai_job_manager

        def _cb(pct: int, msg: str) -> None:
            try:
                if job_id in ai_job_manager._cache:
                    ai_job_manager._cache[job_id]["progress"] = pct
                    ai_job_manager._cache[job_id]["message"] = msg
                    ai_job_manager._save_jobs()
                    logger.debug("[Runner] Progress %d%% — %s", pct, msg)
            except Exception as exc:
                logger.warning("[Runner] Progress callback failed: %s", exc)

        return _cb
    except ImportError:
        logger.warning("[Runner] AIJobManager not available — progress tracking disabled")
        return None
