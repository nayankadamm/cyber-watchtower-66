"""
tc_runner.py — High-level orchestrator for the LangGraph test-case generation pipeline.

Usage::

    from app.ai_modules.test_case_generator.tc_runner import TestCaseRunner
    from app.ai_modules.core.llm_client import LLMConfig

    runner = TestCaseRunner(
        llm_config=LLMConfig(backend="ollama", model="llama3.1:8b"),
    )

    # From a structured ThreatAnalysisReport (preferred)
    result = runner.run(input_report=report)

    # From a raw Markdown threat model (backward compat)
    result = runner.run(raw_markdown=markdown_text)

    # With custom coverage threshold (80 % minimum)
    from app.ai_modules.test_case_generator.tc_graph import CoverageConfig
    result = runner.run(
        input_report=report,
        coverage_config=CoverageConfig(min_threshold=0.8, enforce_on=["Critical", "High"]),
    )

    # Streaming (yields progress SSE dicts then a final result dict)
    async for event in runner.stream(input_report=report):
        print(event)

Responsibilities:
  - Bootstrap the RAG service (idempotent)
  - Create / update AIJobManager jobs for progress tracking
  - Invoke the LangGraph test-case generation pipeline (tc_graph)
  - Return the final test suite dict
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

from pydantic import BaseModel

from app.ai_modules.core.llm_client import LLMClient, LLMConfig
from app.ai_modules.core.rag_service import RAGService, get_rag_service
from app.ai_modules.test_case_generator.tc_graph import (
    CoverageConfig,
    TCGenConfig,
    TCGenerationState,
    get_compiled_tc_graph,
)
from app.ai_modules.threat_modeler.models import ThreatAnalysisReport

logger = logging.getLogger("tc_generation.runner")


# ─────────────────────────────────────────────────────────────────────────────
# Runner configuration
# ─────────────────────────────────────────────────────────────────────────────


class TCRunnerConfig(BaseModel):
    """All parameters required to run one test-case generation."""

    llm_config: LLMConfig = LLMConfig()
    coverage_config: CoverageConfig = CoverageConfig()
    job_id: Optional[str] = None    # if set, progress is posted to AIJobManager
    enable_rag: bool = True          # if False, RAG retrieval is skipped

    class Config:
        arbitrary_types_allowed = True


# ─────────────────────────────────────────────────────────────────────────────
# TestCaseRunner
# ─────────────────────────────────────────────────────────────────────────────


class TestCaseRunner:
    """
    Orchestrates the full LangGraph test-case generation pipeline.

    A single instance can be reused for multiple runs.
    """

    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        enable_rag: bool = True,
        rag_service: Optional[RAGService] = None,
    ) -> None:
        self.llm_config = llm_config or LLMConfig.from_env()
        self.enable_rag = enable_rag
        self._rag: RAGService = rag_service or get_rag_service()
        self._graph = get_compiled_tc_graph()
        logger.info(
            "[TCRunner] Initialised — backend=%s model=%s rag=%s",
            self.llm_config.backend, self.llm_config.model, enable_rag,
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
        logger.info("[TCRunner] Bootstrapping RAG service")
        self._rag.ensure_collections()
        self._rag.ingest_security_kb(force=force)

    # ── Synchronous run ───────────────────────────────────────────────────

    def run(
        self,
        input_report: Optional[ThreatAnalysisReport] = None,
        raw_markdown: Optional[str] = None,
        coverage_config: Optional[CoverageConfig] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full test-case generation pipeline synchronously.

        At least one of ``input_report`` or ``raw_markdown`` must be provided.

        Returns:
            The final test-suite dict (schema v2.0 compatible).
            On failure, returns a minimal dict with an ``errors`` key.
        """
        if input_report is None and not raw_markdown:
            raise ValueError("TestCaseRunner.run() requires either input_report or raw_markdown")

        run_id = job_id or str(uuid.uuid4())
        cfg = coverage_config or CoverageConfig()

        logger.info(
            "[TCRunner] Starting run run_id=%s source=%s threshold=%.0f%%",
            run_id,
            "report" if input_report else "markdown",
            cfg.min_threshold * 100,
        )

        progress_cb = _make_progress_callback(run_id) if job_id else None

        initial_state: TCGenerationState = {
            "raw_markdown": raw_markdown,
            "input_report": input_report,
            "coverage_config": cfg,
            "component_map": {},
            "all_threat_ids": [],
            "threat_risk_map": {},
            "rag_context": {},
            "per_component_test_cases": {},
            "coverage_report": None,
            "gap_fill_iterations": 0,
            "final_test_suite": None,
            "errors": [],
            "log": [],
            "start_time": time.time(),
        }

        graph_config: TCGenConfig = {
            "llm_config": self.llm_config,
            "rag_service": self._rag if self.enable_rag else None,
            "coverage_config": cfg,
            "job_id": job_id,
            "progress_callback": progress_cb,
        }

        try:
            final_state = self._graph.invoke(
                initial_state,
                config={"configurable": graph_config},
            )
            suite = final_state.get("final_test_suite")
            if suite is None:
                logger.error("[TCRunner] Graph returned no test suite — run_id=%s", run_id)
                suite = {
                    "meta": {"schema_version": "2.0", "generated_by": "tc_graph"},
                    "test_cases": [],
                    "summary": {"total_tests": 0, "by_risk": {}, "coverage": []},
                    "errors": final_state.get("errors", ["Graph produced no test suite"]),
                    "pipeline_log": final_state.get("log", []),
                }
        except Exception as exc:
            logger.error("[TCRunner] Pipeline failed run_id=%s: %s", run_id, exc, exc_info=True)
            suite = {
                "meta": {"schema_version": "2.0", "generated_by": "tc_graph"},
                "test_cases": [],
                "summary": {"total_tests": 0, "by_risk": {}, "coverage": []},
                "errors": [str(exc)],
            }

        n_tc = len(suite.get("test_cases", []))
        cov_pct = suite.get("summary", {}).get("coverage_metadata", {}).get("coverage_pct", "?")
        logger.info(
            "[TCRunner] Complete run_id=%s — %d test cases, %s%% coverage",
            run_id, n_tc, cov_pct,
        )
        return suite

    # ── Streaming run (yields progress events + final suite) ──────────────

    async def stream(
        self,
        input_report: Optional[ThreatAnalysisReport] = None,
        raw_markdown: Optional[str] = None,
        coverage_config: Optional[CoverageConfig] = None,
        job_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Async generator that yields server-sent-event dicts:
          {"type": "progress",  "percent": int,   "message": str}
          {"type": "result",    "data": <test suite dict>}
          {"type": "error",     "message": str}
        """
        import asyncio

        if input_report is None and not raw_markdown:
            yield {"type": "error", "message": "input_report or raw_markdown required"}
            return

        run_id = job_id or str(uuid.uuid4())
        cfg = coverage_config or CoverageConfig()
        logger.info("[TCRunner] Starting streaming run run_id=%s", run_id)

        queue: asyncio.Queue = asyncio.Queue(maxsize=256)

        def _progress_cb(pct: int, msg: str) -> None:
            try:
                queue.put_nowait({"type": "progress", "percent": pct, "message": msg})
            except Exception:
                pass

        initial_state: TCGenerationState = {
            "raw_markdown": raw_markdown,
            "input_report": input_report,
            "coverage_config": cfg,
            "component_map": {},
            "all_threat_ids": [],
            "threat_risk_map": {},
            "rag_context": {},
            "per_component_test_cases": {},
            "coverage_report": None,
            "gap_fill_iterations": 0,
            "final_test_suite": None,
            "errors": [],
            "log": [],
            "start_time": time.time(),
        }

        graph_config: TCGenConfig = {
            "llm_config": self.llm_config,
            "rag_service": self._rag if self.enable_rag else None,
            "coverage_config": cfg,
            "job_id": job_id,
            "progress_callback": _progress_cb,
        }

        final_suite: Optional[Dict[str, Any]] = None
        pipeline_error: Optional[str] = None

        async def _run_pipeline() -> None:
            nonlocal final_suite, pipeline_error
            try:
                loop = asyncio.get_event_loop()
                final_state = await loop.run_in_executor(
                    None,
                    lambda: self._graph.invoke(
                        initial_state,
                        config={"configurable": graph_config},
                    ),
                )
                final_suite = final_state.get("final_test_suite")
            except Exception as exc:
                pipeline_error = str(exc)
                logger.error("[TCRunner] Streaming pipeline failed: %s", exc, exc_info=True)
            finally:
                queue.put_nowait({"type": "_done"})

        pipeline_task = asyncio.create_task(_run_pipeline())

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
        elif final_suite is None:
            yield {"type": "error", "message": "Pipeline produced no test suite"}
        else:
            yield {"type": "result", "data": final_suite}
            n_tc = len(final_suite.get("test_cases", []))
            logger.info("[TCRunner] Stream complete run_id=%s — %d test cases", run_id, n_tc)


# ─────────────────────────────────────────────────────────────────────────────
# AIJobManager integration  (same pattern as threat_analysis_runner)
# ─────────────────────────────────────────────────────────────────────────────


def _make_progress_callback(job_id: str):
    """Returns a callback that posts progress to AIJobManager (lazy import)."""
    try:
        from app.services.ai_job_manager import ai_job_manager

        def _cb(pct: int, msg: str) -> None:
            try:
                if job_id in ai_job_manager._cache:
                    ai_job_manager._cache[job_id]["progress"] = pct
                    ai_job_manager._cache[job_id]["message"] = msg
                    ai_job_manager._save_jobs()
                    logger.debug("[TCRunner] Progress %d%% — %s", pct, msg)
            except Exception as exc:
                logger.warning("[TCRunner] Progress callback failed: %s", exc)

        return _cb
    except ImportError:
        logger.warning("[TCRunner] AIJobManager not available — progress tracking disabled")
        return None
