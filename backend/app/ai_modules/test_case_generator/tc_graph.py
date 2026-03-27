"""
tc_graph.py — LangGraph-based security test-case generation pipeline.

Pipeline (7 nodes):
  0. parse_or_passthrough      — convert raw Markdown threat model → ThreatAnalysisReport (if needed)
  1. decompose_threats         — extract per-component threat contexts  (pure Python)
  2. retrieve_tc_rag_context   — per-component RAG queries: tools, exploits, CWEs
  3. generate_per_component    — parallel fan-out: Reflexion loop per component via LLMClient
  4. validate_coverage         — cross-reference generated TC threat_ids vs input threat IDs
  5. fill_gaps (conditional)   — targeted generation for uncovered threats (max N iterations)
  6. assemble_test_suite       — merge, deduplicate, assign sequential IDs, attach metadata

Supports both input types:
  - ``ThreatAnalysisReport``  (preferred — direct, zero-shot parse)
  - Raw Markdown threat model  (backward compat — Node 0 extracts structure via LLM)

Coverage is configurable via ``CoverageConfig``:
  - ``min_threshold``          float  0.0–1.0  (default 1.0 = 100 %)
  - ``enforce_on``             list of risk-level strings to enforce threshold against
  - ``max_gap_fill_iterations`` int  (default 2  — caps runaway LLM calls)
"""

from __future__ import annotations

import concurrent.futures
import json
import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from app.ai_modules.core.llm_client import LLMClient, LLMConfig, _extract_json, _strip_think_blocks
from app.core.pipeline_config import get_pipeline_config
from app.ai_modules.core.prompt_templates import (
    FILL_GAPS_TEST_CASES_PROMPT,
    GENERATE_COMPONENT_TEST_CASES_PROMPT,
    PARSE_THREAT_MODEL_PROMPT,
)
from app.ai_modules.core.rag_service import RAGService, get_rag_service
from app.ai_modules.test_case_generator.tc_agent import TestCaseSchema
from app.ai_modules.threat_modeler.models import (
    ArchitectureComponent,
    ComponentAnalysisResult,
    ComponentInterface,
    ComponentType,
    DataSensitivity,
    ParsedArchitecture,
    RiskLevel,
    StrideCategory,
    Threat,
    ThreatAnalysisReport,
)

logger = logging.getLogger("tc_generation.graph")

# Regex pattern for threat IDs emitted by the LangGraph threat modeler.
# All other tuning constants are read at call-time from pipeline_config.json
# via get_pipeline_config() so they update without a server restart.
_THREAT_ID_RE = re.compile(r"\b(T-[A-Z0-9]+-\d+|T-\d{3,})\b")


# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class CoverageConfig:
    """Controls the coverage verification / gap-fill loop."""

    # Minimum fraction of threat IDs that must appear as test-case threat_ids.
    # 1.0 = 100 %; 0.8 = 80 %, etc.
    min_threshold: float = 1.0

    # Only enforce the threshold against these risk levels.
    # Defaults to all levels.
    enforce_on: List[str] = field(
        default_factory=lambda: ["Critical", "High", "Medium", "Low"]
    )

    # Maximum number of gap-fill iterations before the pipeline gives up and
    # assembles whatever it has.  Prevents infinite loops on stubborn LLMs.
    max_gap_fill_iterations: int = 2


class TCGenConfig(TypedDict, total=False):
    """Runtime configuration injected via config[\"configurable\"]."""

    llm_config: LLMConfig
    rag_service: Optional[RAGService]
    coverage_config: Optional[CoverageConfig]
    job_id: Optional[str]
    progress_callback: Optional[Any]  # callable(pct: int, msg: str)
    project_id: Optional[int]  # when set, also query project-specific RAG


# ─────────────────────────────────────────────────────────────────────────────
# Per-component context
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class ComponentTestContext:
    """Focused bundle of everything a single component LLM call needs."""

    component_name: str
    component_type: str = ""
    technology: str = ""
    trust_zone: str = ""
    threats: List[Dict[str, Any]] = field(default_factory=list)
    interfaces: List[Dict[str, Any]] = field(default_factory=list)
    assets: List[Dict[str, Any]] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# Coverage report
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class CoverageReport:
    total_threats: int = 0
    covered_threats: List[str] = field(default_factory=list)
    uncovered_threats: List[str] = field(default_factory=list)
    coverage_pct: float = 0.0
    by_risk_level: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    meets_threshold: bool = False


# ─────────────────────────────────────────────────────────────────────────────
# Graph state
# ─────────────────────────────────────────────────────────────────────────────


class TCGenerationState(TypedDict):
    # ── Input ─────────────────────────────────────────────────────────────────
    # Exactly one of these must be set by the caller.
    raw_markdown: Optional[str]                    # backward-compat: Markdown threat model
    input_report: Optional[ThreatAnalysisReport]   # preferred: output of ThreatAnalysisRunner

    # ── Coverage configuration ────────────────────────────────────────────────
    coverage_config: CoverageConfig

    # ── Node 1 output — per-component threat contexts ─────────────────────────
    component_map: Dict[str, ComponentTestContext]   # component_name → context
    all_threat_ids: List[str]                        # every threat ID in scope
    threat_risk_map: Dict[str, str]                  # threat_id → risk_level string

    # ── Node 2 output — RAG context per component ─────────────────────────────
    rag_context: Dict[str, str]                      # component_name → context text

    # ── Node 3 output — generated test cases ──────────────────────────────────
    per_component_test_cases: Dict[str, List[Dict[str, Any]]]  # component → TC list

    # ── Node 4 output — coverage check ────────────────────────────────────────
    coverage_report: Optional[CoverageReport]
    gap_fill_iterations: int

    # ── Node 6 output — final test suite ──────────────────────────────────────
    final_test_suite: Optional[Dict[str, Any]]

    # ── Pipeline metadata ─────────────────────────────────────────────────────
    errors: List[str]
    log: List[str]
    start_time: float


# ─────────────────────────────────────────────────────────────────────────────
# Progress helper
# ─────────────────────────────────────────────────────────────────────────────


def _progress(cfg: TCGenConfig, pct: int, msg: str) -> None:
    cb = cfg.get("progress_callback")
    if callable(cb):
        try:
            cb(pct, msg)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# JSON extraction / validation helpers
# ─────────────────────────────────────────────────────────────────────────────


def _extract_tc_json(raw: str) -> Dict[str, Any]:
    """Extract and return the outermost JSON object from raw LLM output."""
    cleaned = _strip_think_blocks(raw)
    # Strip ``` fences
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    return _extract_json(cleaned)


def _validate_test_cases(test_cases: List[Any]) -> List[str]:
    """Return a list of validation error strings; empty list = all valid."""
    errors: List[str] = []
    for tc in test_cases:
        if not isinstance(tc, dict):
            errors.append(f"Non-dict entry in test_cases: {type(tc)}")
            continue
        tc_id = tc.get("id", "UNKNOWN")
        try:
            TestCaseSchema(**tc)
        except Exception as exc:
            errors.append(f"{tc_id}: {exc}")
    return errors


# ─────────────────────────────────────────────────────────────────────────────
# Safe enum helpers (same pattern as threat_analysis_graph)
# ─────────────────────────────────────────────────────────────────────────────


def _safe_enum(cls: Any, val: Any, default: Any) -> Any:
    try:
        return cls(val)
    except Exception:
        return default


# ─────────────────────────────────────────────────────────────────────────────
# Helpers: chunked parsing for large Markdown threat models
# ─────────────────────────────────────────────────────────────────────────────


def _split_md_into_chunks(text: str, max_chars: int = 8_000) -> List[str]:
    """
    Split Markdown at H2/H3 heading boundaries so that each chunk is ≤ max_chars.
    Guarantees no chunk exceeds max_chars (hard-splits oversized sections).
    """
    lines = text.splitlines(keepends=True)
    chunks: List[str] = []
    current: List[str] = []
    current_len = 0

    for line in lines:
        is_heading = line.startswith("## ") or line.startswith("### ")
        if is_heading and current_len > 0:
            chunk_text = "".join(current)
            if current_len + len(line) > max_chars:
                # Emit current chunk and start a new one
                chunks.append(chunk_text)
                current = [line]
                current_len = len(line)
                continue
        current.append(line)
        current_len += len(line)
        if current_len >= max_chars:
            chunks.append("".join(current))
            current = []
            current_len = 0

    if current:
        chunks.append("".join(current))

    return [c for c in chunks if c.strip()]


def _regex_extract_threat_ids(text: str) -> List[str]:
    """
    Fast regex scan of the full Markdown to collect all threat IDs.
    Returns a deduplicated list in document order.
    """
    seen: dict = {}
    for m in _THREAT_ID_RE.finditer(text):
        tid = m.group(1)
        if tid not in seen:
            seen[tid] = True
    return list(seen.keys())


def _parse_single_chunk(
    chunk: str,
    client: "LLMClient",
) -> Dict[str, Any]:
    """Run the parse prompt on one chunk, returning a raw dict."""
    from app.ai_modules.core.prompt_templates import PARSE_THREAT_MODEL_PROMPT

    max_tok = get_pipeline_config().parse_max_output_tokens
    prompt = PARSE_THREAT_MODEL_PROMPT.render(threat_model_text=chunk)
    try:
        result = client.complete_json(prompt, max_tokens=max_tok)
    except Exception as exc:
        logger.warning("[TC-GRAPH] Chunk parse error: %s", exc)
        result = {}
    return result if isinstance(result, dict) else {}


def _merge_parsed_chunks(chunk_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge multiple parse results, deduplicating by component name and threat ID."""
    merged_components: Dict[str, Any] = {}  # name → dict
    merged_threats: Dict[str, Any] = {}      # id   → dict
    merged_interfaces: List[Any] = []

    for r in chunk_results:
        for c in r.get("components", []):
            name = str(c.get("name", "")).strip()
            if name and name not in merged_components:
                merged_components[name] = c
        for t in r.get("threats", []):
            tid = str(t.get("id", "")).strip()
            if tid and tid not in merged_threats:
                merged_threats[tid] = t
        for iface in r.get("interfaces", []):
            # Deduplicate interfaces by (source, target, protocol)
            key = (iface.get("source_component", ""), iface.get("target_component", ""), iface.get("protocol", ""))
            if not any(
                (i.get("source_component"), i.get("target_component"), i.get("protocol")) == key
                for i in merged_interfaces
            ):
                merged_interfaces.append(iface)

    return {
        "components": list(merged_components.values()),
        "threats": list(merged_threats.values()),
        "interfaces": merged_interfaces,
    }


def _parse_markdown_threat_model(
    raw_md: str,
    client: "LLMClient",
    cfg: "Optional[TCGenConfig]" = None,
) -> Dict[str, Any]:
    """
    Parse a Markdown threat model of any size into a structured dict.
    - Small inputs (≤ PARSE_SINGLE_CHUNK_LIMIT): single LLM call.
    - Large inputs (> PARSE_SINGLE_CHUNK_LIMIT): section-based chunked multi-pass.
    In both cases, performs a fast regex scan and synthesises placeholder
    Threat entries for any IDs found in the document but missed by the LLM.
    """
    # Regex pass over full document — catches every threat ID regardless of size
    all_regex_ids = set(_regex_extract_threat_ids(raw_md))

    _pipe_cfg = get_pipeline_config()
    if len(raw_md) <= _pipe_cfg.parse_single_chunk_limit:
        parsed = _parse_single_chunk(raw_md, client)
        chunk_count = 1
    else:
        chunks = _split_md_into_chunks(raw_md, max_chars=_pipe_cfg.parse_chunk_max_chars)
        chunk_count = len(chunks)
        logger.info(
            "[TC-GRAPH] Large input (%d chars) split into %d chunks for parsing",
            len(raw_md), chunk_count,
        )
        results = []
        for i, chunk in enumerate(chunks, start=1):
            if cfg is not None:
                # Spread progress 5% → 30% across the parse phase so users see
                # movement rather than a static 5% for the entire parse duration.
                pct = 5 + int((i - 1) / chunk_count * 25)
                _progress(cfg, pct, f"Parsing chunk {i}/{chunk_count} ({len(chunk):,} chars)…")
            results.append(_parse_single_chunk(chunk, client))
        parsed = _merge_parsed_chunks(results)

    logger.info(
        "[TC-GRAPH] Parsed %d components, %d threats, %d interfaces across %d chunk(s)",
        len(parsed.get("components", [])),
        len(parsed.get("threats", [])),
        len(parsed.get("interfaces", [])),
        chunk_count,
    )

    # Supplement: add stub threats for any IDs the LLM missed
    llm_ids = {str(t.get("id", "")) for t in parsed.get("threats", [])}
    missing_ids = all_regex_ids - llm_ids
    if missing_ids:
        logger.info("[TC-GRAPH] Regex found %d threat IDs not extracted by LLM — adding stubs", len(missing_ids))
        for tid in sorted(missing_ids):
            parsed.setdefault("threats", []).append({
                "id": tid,
                "title": f"Threat {tid}",
                "description": f"Threat {tid} identified in document (details not parsed).",
                "stride_category": "Tampering",
                "affected_components": [],
                "risk_level": "Medium",
                "cwe_id": None,
                "mitre_technique_id": None,
            })

    return parsed


# ─────────────────────────────────────────────────────────────────────────────
# Node 0: parse_or_passthrough
# ─────────────────────────────────────────────────────────────────────────────


def parse_or_passthrough(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    If ``input_report`` is already set, this node is a no-op.
    If only ``raw_markdown`` is set, call the LLM to parse the Markdown threat
    model into a minimal ``ThreatAnalysisReport`` so that the rest of the
    pipeline always sees a structured report.
    """
    if state.get("input_report") is not None:
        logger.info("[TC-GRAPH] parse_or_passthrough: structured report supplied — skipping LLM parse")
        return {}

    raw_md = state.get("raw_markdown") or ""
    if not raw_md.strip():
        err = "[TC-GRAPH] parse_or_passthrough: neither input_report nor raw_markdown provided"
        logger.error(err)
        return {"errors": state.get("errors", []) + [err]}

    cfg: TCGenConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    _progress(cfg, 5, f"Parsing Markdown threat model ({len(raw_md):,} chars)…")

    client = LLMClient(llm_config)
    client.load_model()

    try:
        parsed = _parse_markdown_threat_model(raw_md, client, cfg=cfg)
    except Exception as exc:
        err = f"[TC-GRAPH] Threat-model parse failed: {exc}"
        logger.error(err, exc_info=True)
        return {"errors": state.get("errors", []) + [err]}

    # Build minimal ThreatAnalysisReport from the parsed data
    components: List[ArchitectureComponent] = []
    for c in parsed.get("components", []):
        components.append(
            ArchitectureComponent(
                name=str(c.get("name", "Unknown")),
                type=_safe_enum(ComponentType, c.get("type"), ComponentType.UNKNOWN),
                technology=str(c.get("technology", "")),
                trust_zone=str(c.get("trust_zone", "")),
                data_classification=_safe_enum(
                    DataSensitivity, c.get("data_classification"), DataSensitivity.INTERNAL
                ),
                description=str(c.get("description", "")),
            )
        )

    interfaces: List[ComponentInterface] = []
    for iface in parsed.get("interfaces", []):
        interfaces.append(
            ComponentInterface(
                source_component=str(iface.get("source_component", "")),
                target_component=str(iface.get("target_component", "")),
                protocol=str(iface.get("protocol", "")),
                port=iface.get("port"),
                data_types=iface.get("data_types", []),
                authentication_method=str(iface.get("authentication_method", "")),
                encryption=bool(iface.get("encryption", True)),
                description=str(iface.get("description", "")),
            )
        )

    # Build Threat objects and group them by affected_component
    all_threats: List[Threat] = []
    comp_threat_map: Dict[str, List[Threat]] = {}
    for t in parsed.get("threats", []):
        tid = t.get("id") or f"T-{uuid.uuid4().hex[:6].upper()}"
        threat = Threat(
            id=str(tid),
            title=str(t.get("title", "Unnamed threat")),
            description=str(t.get("description", "")),
            stride_category=_safe_enum(
                StrideCategory, t.get("stride_category"), StrideCategory.TAMPERING
            ),
            affected_components=t.get("affected_components", []),
            risk_level=_safe_enum(RiskLevel, t.get("risk_level"), RiskLevel.MEDIUM),
            cwe_id=t.get("cwe_id"),
            mitre_technique_id=t.get("mitre_technique_id"),
        )
        all_threats.append(threat)
        for comp_name in threat.affected_components:
            comp_threat_map.setdefault(comp_name, []).append(threat)

    # Build ComponentAnalysisResult objects
    comp_analyses: List[ComponentAnalysisResult] = []
    for comp in components:
        comp_analyses.append(
            ComponentAnalysisResult(
                component=comp,
                threats=comp_threat_map.get(comp.name, []),
            )
        )
    # Handle threats assigned to unknown components
    known_names = {c.name for c in components}
    for comp_name, threats in comp_threat_map.items():
        if comp_name not in known_names:
            ghost_comp = ArchitectureComponent(name=comp_name)
            comp_analyses.append(ComponentAnalysisResult(component=ghost_comp, threats=threats))

    report = ThreatAnalysisReport(
        architecture_text=state.get("raw_markdown", ""),
        parsed_architecture=ParsedArchitecture(
            components=components,
            interfaces=interfaces,
        ),
        component_analyses=comp_analyses,
        all_threats=all_threats,
    )

    n_comp = len(components)
    n_threats = len(all_threats)
    msg = f"[TC-GRAPH] Parsed {n_comp} components and {n_threats} threats from Markdown"
    logger.info(msg)
    _progress(cfg, 10, f"Parsed: {n_comp} components, {n_threats} threats")
    return {
        "input_report": report,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 1: decompose_threats
# ─────────────────────────────────────────────────────────────────────────────


def decompose_threats(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    Pure Python.  Decompose the ``ThreatAnalysisReport`` into per-component
    ``ComponentTestContext`` objects so each component can be processed in
    isolation.
    """
    cfg: TCGenConfig = config.get("configurable", {})
    report: Optional[ThreatAnalysisReport] = state.get("input_report")

    if report is None:
        err = "[TC-GRAPH] decompose_threats: no input_report available"
        logger.error(err)
        return {"errors": state.get("errors", []) + [err]}

    _progress(cfg, 12, "Decomposing threats per component…")

    # Build interface lookup: component_name → list of simplified interface dicts
    iface_lookup: Dict[str, List[Dict]] = {}
    pa = report.parsed_architecture
    if pa:
        for iface in pa.interfaces:
            for name in (iface.source_component, iface.target_component):
                iface_lookup.setdefault(name, []).append({
                    "source": iface.source_component,
                    "target": iface.target_component,
                    "protocol": iface.protocol,
                    "port": iface.port,
                    "auth": iface.authentication_method,
                    "encrypted": iface.encryption,
                    "data_types": iface.data_types,
                    "description": iface.description,
                })

    component_map: Dict[str, ComponentTestContext] = {}
    all_threat_ids: List[str] = []
    threat_risk_map: Dict[str, str] = {}

    for ca in report.component_analyses:
        comp = ca.component
        threats_list = [
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "stride_category": t.stride_category.value,
                "risk_level": t.risk_level.value,
                "cwe_id": t.cwe_id,
                "mitre_technique_id": t.mitre_technique_id,
                "attack_vector": t.attack_vector.value if hasattr(t, "attack_vector") else "",
                "impact": t.impact if hasattr(t, "impact") else "",
            }
            for t in ca.threats
        ]
        assets_list = [
            {
                "name": a.name,
                "type": a.type.value,
                "sensitivity": a.sensitivity.value,
                "description": a.description,
            }
            for a in ca.assets
        ]

        ctx = ComponentTestContext(
            component_name=comp.name,
            component_type=comp.type.value,
            technology=comp.technology,
            trust_zone=comp.trust_zone,
            threats=threats_list,
            interfaces=iface_lookup.get(comp.name, []),
            assets=assets_list,
        )
        component_map[comp.name] = ctx

        for t in ca.threats:
            if t.id not in threat_risk_map:
                all_threat_ids.append(t.id)
                threat_risk_map[t.id] = t.risk_level.value

    # Also collect threats from report.all_threats not yet captured via component_analyses
    existing_ids = set(all_threat_ids)
    for t in report.all_threats:
        if t.id not in existing_ids:
            all_threat_ids.append(t.id)
            threat_risk_map[t.id] = t.risk_level.value
            existing_ids.add(t.id)
            # Attach to the first affected component, or a catch-all bucket
            bucket = t.affected_components[0] if t.affected_components else "__unassigned__"
            if bucket not in component_map:
                component_map[bucket] = ComponentTestContext(component_name=bucket)
            component_map[bucket].threats.append({
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "stride_category": t.stride_category.value,
                "risk_level": t.risk_level.value,
                "cwe_id": t.cwe_id,
                "mitre_technique_id": t.mitre_technique_id,
                "attack_vector": "",
                "impact": "",
            })

    n_comp = len(component_map)
    n_threats = len(all_threat_ids)
    msg = f"[TC-GRAPH] Decomposed into {n_comp} components covering {n_threats} threats"
    logger.info(msg)
    _progress(cfg, 15, f"Decomposed: {n_comp} components, {n_threats} threats")

    return {
        "component_map": component_map,
        "all_threat_ids": all_threat_ids,
        "threat_risk_map": threat_risk_map,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 2: retrieve_tc_rag_context
# ─────────────────────────────────────────────────────────────────────────────


def retrieve_tc_rag_context(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    For each component, query the Qdrant security knowledge base for:
      - penetration testing techniques specific to the component type
      - exploit patterns for each CWE ID found in component threats
      - tool-specific query for common security testing tools
    """
    cfg: TCGenConfig = config.get("configurable", {})
    component_map: Dict[str, ComponentTestContext] = state.get("component_map", {})

    if not component_map:
        logger.warning("[TC-GRAPH] retrieve_tc_rag_context: no components — skipping")
        return {"rag_context": {}}

    rag: RAGService = cfg.get("rag_service") or get_rag_service()

    if not rag.is_available():
        logger.warning("[TC-GRAPH] RAG unavailable — proceeding without knowledge-base context")
        _progress(cfg, 20, "RAG unavailable — proceeding without security KB context")
        return {"rag_context": {}}

    _progress(cfg, 18, "Retrieving security knowledge base context…")

    project_id: Optional[int] = cfg.get("project_id")

    rag_context: Dict[str, str] = {}
    for comp_name, ctx in component_map.items():
        cwe_ids = list({
            t["cwe_id"] for t in ctx.threats
            if t.get("cwe_id")
        })[:3]  # limit queries

        queries = [
            f"{ctx.component_type} penetration testing techniques",
            f"{ctx.technology} security vulnerabilities exploitation" if ctx.technology
            else f"{comp_name} attack techniques",
            "security testing tools nmap sqlmap nikto nuclei zaproxy",
        ]
        for cwe in cwe_ids:
            queries.append(f"{cwe} exploitation and testing")

        # Shared security knowledge base
        docs = rag.query_multi(queries, top_k_per_query=2)

        # Project-specific RAG (approved analyses/TCs + uploaded docs)
        if project_id:
            for q in queries:
                project_docs = rag.query_project(q, project_id, top_k=2)
                for pd in project_docs:
                    if pd.id not in {d.id for d in docs}:
                        docs.append(pd)

        rag_context[comp_name] = rag.format_context(docs, max_chars=1_800)
        logger.debug("[TC-GRAPH] RAG component '%s' → %d docs (project_id=%s)", comp_name, len(docs), project_id)

    msg = f"[TC-GRAPH] RAG context retrieved for {len(rag_context)} components"
    if project_id:
        msg += f" (project {project_id})"
    logger.info(msg)
    _progress(cfg, 22, "Security knowledge base context loaded")
    return {
        "rag_context": rag_context,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Per-component Reflexion loop  (used by Node 3 and Node 5)
# ─────────────────────────────────────────────────────────────────────────────


def _build_component_user_prompt(
    ctx: ComponentTestContext,
    rag_ctx: str,
    threat_subset: Optional[List[Dict]] = None,
) -> str:
    """Build the user-facing part of the component TC generation prompt."""
    threats = threat_subset if threat_subset is not None else ctx.threats

    iface_lines = []
    for iface in ctx.interfaces[:12]:  # cap to keep prompt size manageable
        direction = "→" if iface.get("source") == ctx.component_name else "←"
        peer = iface.get("target") if iface.get("source") == ctx.component_name else iface.get("source")
        iface_lines.append(
            f"  {direction} {peer}: {iface.get('protocol','')} "
            f"auth={iface.get('auth','')} encrypted={iface.get('encrypted',True)}"
        )
    interfaces_text = "\n".join(iface_lines) or "  (no interfaces defined)"

    assets_lines = [
        f"  - {a.get('name','')} ({a.get('type','')} / {a.get('sensitivity','')})"
        for a in ctx.assets[:8]
    ]
    assets_text = "\n".join(assets_lines) or "  (no assets identified)"

    return GENERATE_COMPONENT_TEST_CASES_PROMPT.render(
        component_name=ctx.component_name,
        component_type=ctx.component_type,
        technology=ctx.technology or "Not specified",
        trust_zone=ctx.trust_zone or "Not specified",
        threats_json=json.dumps(threats, indent=2),
        interfaces_text=interfaces_text,
        assets_text=assets_text,
        rag_context=rag_ctx or "(No relevant security knowledge base entries available)",
    )


def _build_repair_prompt(previous_output: str, errors: List[str], ctx: ComponentTestContext) -> str:
    """Build a targeted repair prompt for the component Reflexion loop."""
    affected_ids = sorted({e.split(":")[0].strip() for e in errors if re.match(r"TC-", e)})
    id_hint = (
        f"Only fix test cases with ids: {', '.join(affected_ids)}. Keep all others unchanged."
        if affected_ids
        else "Review and fix all invalid test cases."
    )
    error_list = "\n".join(f"  - {e}" for e in errors[:10])
    return (
        f"The following test cases for component '{ctx.component_name}' have validation errors. "
        f"{id_hint}\n\n"
        f"Errors:\n{error_list}\n\n"
        f"Previous output:\n{previous_output[:6000]}\n\n"
        "Return ONLY the corrected complete JSON object with the test_cases array. No explanations."
    )


def _reflexion_generate(
    ctx: ComponentTestContext,
    rag_ctx: str,
    client: LLMClient,
    max_retries: int = 3,
    threat_subset: Optional[List[Dict]] = None,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Reflexion loop for a single component.  Returns (valid_test_cases, last_errors).
    Uses LLMClient so backend is fully abstracted.
    """
    _system = (
        "You are a senior penetration tester and application security expert. "
        "Generate machine-executable security test cases in strict JSON format. "
        "Return ONLY valid JSON — no explanations, no markdown."
    )
    user_prompt = _build_component_user_prompt(ctx, rag_ctx, threat_subset)
    last_output = ""
    last_errors: List[str] = []

    for attempt in range(1, max_retries + 1):
        try:
            if attempt == 1:
                raw = client.complete(user_prompt, system_prompt=_system, json_mode=True)
            else:
                repair = _build_repair_prompt(last_output, last_errors, ctx)
                raw = client.complete(repair, system_prompt=_system, json_mode=True)
        except Exception as exc:
            last_errors = [f"LLM call failed: {exc}"]
            logger.warning("[TC-GRAPH] Component '%s' attempt %d LLM error: %s", ctx.component_name, attempt, exc)
            continue

        raw = _strip_think_blocks(raw)
        last_output = raw

        try:
            data = _extract_tc_json(raw)
            test_cases = data.get("test_cases", [])
            if not isinstance(test_cases, list):
                last_errors = ["test_cases is not a list"]
                continue

            errors = _validate_test_cases(test_cases)
            if not errors:
                logger.info(
                    "[TC-GRAPH] Component '%s' validated on attempt %d → %d TCs",
                    ctx.component_name, attempt, len(test_cases),
                )
                return test_cases, []
            last_errors = errors
            logger.debug(
                "[TC-GRAPH] Component '%s' attempt %d: %d validation errors",
                ctx.component_name, attempt, len(errors),
            )
        except Exception as exc:
            last_errors = [f"JSON extraction failed: {exc}"]
            logger.debug("[TC-GRAPH] Component '%s' attempt %d JSON error: %s", ctx.component_name, attempt, exc)

    # All retries exhausted — return best-effort
    logger.warning(
        "[TC-GRAPH] Component '%s' reflexion exhausted (%d retries) — returning best-effort",
        ctx.component_name, max_retries,
    )
    try:
        data = _extract_tc_json(last_output)
        return data.get("test_cases", []), last_errors
    except Exception:
        return [], last_errors


# ─────────────────────────────────────────────────────────────────────────────
# Node 3: generate_per_component  (parallel fan-out)
# ─────────────────────────────────────────────────────────────────────────────


def generate_per_component(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    Fan-out: generate test cases for each component independently via a
    Reflexion loop (generate → validate → repair).  Components run in a
    ThreadPoolExecutor for concurrency.
    """
    cfg: TCGenConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    component_map: Dict[str, ComponentTestContext] = state.get("component_map", {})
    rag_ctx_map: Dict[str, str] = state.get("rag_context", {})

    if not component_map:
        logger.warning("[TC-GRAPH] generate_per_component: no components to generate for")
        return {"per_component_test_cases": {}}

    # Skip components with no threats
    active = {
        name: ctx for name, ctx in component_map.items() if ctx.threats
    }
    if not active:
        logger.warning("[TC-GRAPH] generate_per_component: no components have threats — nothing to generate")
        return {"per_component_test_cases": {}}

    n = len(active)
    logger.info("[TC-GRAPH] Generating test cases for %d components in parallel", n)
    _progress(cfg, 25, f"Generating test cases for {n} components in parallel…")

    client = LLMClient(llm_config)
    client.load_model()

    per_component_tcs: Dict[str, List[Dict]] = {}
    errors = list(state.get("errors", []))
    log_entries = list(state.get("log", []))
    completed = 0

    _pipe_cfg = get_pipeline_config()
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(n, _pipe_cfg.max_parallel_workers)) as executor:
        futures = {
            executor.submit(
                _reflexion_generate,
                ctx,
                rag_ctx_map.get(comp_name, ""),
                client,
                3,  # max_retries per component
                None,
            ): comp_name
            for comp_name, ctx in active.items()
        }

        for future in concurrent.futures.as_completed(futures):
            comp_name = futures[future]
            completed += 1
            try:
                test_cases, comp_errors = future.result()
                per_component_tcs[comp_name] = test_cases
                if comp_errors:
                    errors.extend([f"[{comp_name}] {e}" for e in comp_errors])
                logger.info(
                    "[TC-GRAPH] Component '%s' → %d test cases generated", comp_name, len(test_cases)
                )
            except Exception as exc:
                err = f"[TC-GRAPH] Future failed for '{comp_name}': {exc}"
                logger.error(err)
                errors.append(err)
                per_component_tcs[comp_name] = []

            pct = 25 + int((completed / n) * 45)  # 25% → 70%
            _progress(cfg, pct, f"Components: {completed}/{n} test cases generated")

    total_tcs = sum(len(v) for v in per_component_tcs.values())
    msg = f"[TC-GRAPH] Generation complete — {n} components, {total_tcs} test cases produced"
    logger.info(msg)
    log_entries.append(msg)

    return {
        "per_component_test_cases": per_component_tcs,
        "errors": errors,
        "log": log_entries,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 4: validate_coverage
# ─────────────────────────────────────────────────────────────────────────────


def validate_coverage(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    Pure Python.  Cross-reference the ``threat_id`` fields of all generated
    test cases against the full list of input threat IDs.

    Populates ``coverage_report`` with:
      - covered / uncovered threat ID lists
      - overall coverage percentage
      - per-risk-level breakdown
      - ``meets_threshold`` flag against the configured ``CoverageConfig``
    """
    cfg: TCGenConfig = config.get("configurable", {})
    coverage_cfg: CoverageConfig = state.get("coverage_config") or CoverageConfig()
    all_threat_ids: List[str] = state.get("all_threat_ids", [])
    threat_risk_map: Dict[str, str] = state.get("threat_risk_map", {})
    per_component_tcs: Dict[str, List[Dict]] = state.get("per_component_test_cases", {})

    if not all_threat_ids:
        # Nothing to verify — mark as meeting threshold
        cr = CoverageReport(total_threats=0, coverage_pct=1.0, meets_threshold=True)
        return {"coverage_report": cr}

    # Collect all referenced threat IDs from generated test cases
    referenced_ids: set[str] = set()
    for tc_list in per_component_tcs.values():
        for tc in tc_list:
            tid = tc.get("threat_id")
            if tid:
                referenced_ids.add(str(tid).strip())

    # Restrict coverage check to enforced risk levels
    enforced_ids = [
        tid for tid in all_threat_ids
        if threat_risk_map.get(tid, "Medium") in coverage_cfg.enforce_on
    ] if coverage_cfg.enforce_on else all_threat_ids

    covered = [tid for tid in enforced_ids if tid in referenced_ids]
    uncovered = [tid for tid in enforced_ids if tid not in referenced_ids]
    total = len(enforced_ids)
    pct = len(covered) / total if total > 0 else 1.0

    # Per-risk-level breakdown
    by_risk: Dict[str, Dict[str, Any]] = {}
    for risk in ["Critical", "High", "Medium", "Low"]:
        ids_at_risk = [tid for tid in enforced_ids if threat_risk_map.get(tid) == risk]
        cov_at_risk = [tid for tid in ids_at_risk if tid in referenced_ids]
        by_risk[risk] = {
            "total": len(ids_at_risk),
            "covered": len(cov_at_risk),
            "pct": len(cov_at_risk) / len(ids_at_risk) if ids_at_risk else 1.0,
        }

    meets = pct >= coverage_cfg.min_threshold

    cr = CoverageReport(
        total_threats=total,
        covered_threats=covered,
        uncovered_threats=uncovered,
        coverage_pct=pct,
        by_risk_level=by_risk,
        meets_threshold=meets,
    )

    msg = (
        f"[TC-GRAPH] Coverage: {len(covered)}/{total} threats ({pct*100:.1f}%) — "
        f"{'✓ meets threshold' if meets else '✗ below threshold'}"
    )
    logger.info(msg)
    _progress(
        cfg,
        72,
        f"Coverage: {pct*100:.0f}% ({len(covered)}/{total} threats) — "
        + ("all covered ✓" if meets else f"{len(uncovered)} uncovered ✗"),
    )

    return {
        "coverage_report": cr,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 5: fill_gaps  (conditional loop node)
# ─────────────────────────────────────────────────────────────────────────────


def fill_gaps(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    Targeted generation for threat IDs not yet covered.  Groups uncovered
    threats by component and makes focused LLM calls for each group.
    After this node the graph loops back to ``validate_coverage``.
    """
    cfg: TCGenConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    coverage_report: Optional[CoverageReport] = state.get("coverage_report")
    component_map: Dict[str, ComponentTestContext] = state.get("component_map", {})
    rag_ctx_map: Dict[str, str] = state.get("rag_context", {})
    per_component_tcs: Dict[str, List[Dict]] = dict(state.get("per_component_test_cases", {}))
    gap_iterations = state.get("gap_fill_iterations", 0)

    if coverage_report is None or not coverage_report.uncovered_threats:
        logger.info("[TC-GRAPH] fill_gaps: nothing to fill")
        return {"gap_fill_iterations": gap_iterations + 1}

    uncovered = coverage_report.uncovered_threats
    threat_risk_map: Dict[str, str] = state.get("threat_risk_map", {})

    _progress(cfg, 75, f"Gap-fill iteration {gap_iterations + 1}: {len(uncovered)} uncovered threats…")
    logger.info("[TC-GRAPH] fill_gaps iteration %d — %d uncovered threats", gap_iterations + 1, len(uncovered))

    # Group uncovered threat IDs by their originating component
    comp_gaps: Dict[str, List[Dict]] = {}
    for tid in uncovered:
        # Find which component owns this threat
        owner: Optional[str] = None
        for comp_name, ctx in component_map.items():
            if any(t["id"] == tid for t in ctx.threats):
                owner = comp_name
                break
        if owner is None:
            owner = "__unassigned__"
        comp_gaps.setdefault(owner, [])
        comp_gaps[owner].append({
            "id": tid,
            "title": f"Threat {tid}",
            "risk_level": threat_risk_map.get(tid, "Medium"),
            "description": "",
            "stride_category": "",
        })
        # Fill in actual data if available
        ctx = component_map.get(owner)
        if ctx:
            for t in ctx.threats:
                if t["id"] == tid:
                    comp_gaps[owner][-1] = t
                    break

    client = LLMClient(llm_config)
    client.load_model()
    new_tcs: Dict[str, List[Dict]] = {}
    errors = list(state.get("errors", []))

    def _fill_for_component(comp_name: str, gap_threats: List[Dict]) -> List[Dict]:
        ctx = component_map.get(comp_name) or ComponentTestContext(component_name=comp_name)
        rag_ctx = rag_ctx_map.get(comp_name, "")
        comp_context = json.dumps({
            "component_name": ctx.component_name,
            "component_type": ctx.component_type,
            "technology": ctx.technology,
            "trust_zone": ctx.trust_zone,
        }, indent=2)
        prompt = FILL_GAPS_TEST_CASES_PROMPT.render(
            uncovered_threats_json=json.dumps(gap_threats, indent=2),
            component_context=comp_context,
            rag_context=rag_ctx or "(No RAG context available)",
        )
        _system = (
            "You are a senior penetration tester. Generate test cases in strict JSON format. "
            "Return ONLY valid JSON — no explanations."
        )
        try:
            raw = client.complete(prompt, system_prompt=_system, json_mode=True)
            raw = _strip_think_blocks(raw)
            data = _extract_tc_json(raw)
            return data.get("test_cases", [])
        except Exception as exc:
            logger.warning("[TC-GRAPH] fill_gaps component '%s' failed: %s", comp_name, exc)
            return []

    n_groups = len(comp_gaps)
    _pipe_cfg = get_pipeline_config()
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(n_groups, _pipe_cfg.max_parallel_workers)) as executor:
        futures = {
            executor.submit(_fill_for_component, comp_name, gap_threats): comp_name
            for comp_name, gap_threats in comp_gaps.items()
        }
        for future in concurrent.futures.as_completed(futures):
            comp_name = futures[future]
            try:
                tcs = future.result()
                new_tcs[comp_name] = tcs
                logger.info(
                    "[TC-GRAPH] fill_gaps component '%s' → %d new TCs", comp_name, len(tcs)
                )
            except Exception as exc:
                err = f"[TC-GRAPH] fill_gaps future failed for '{comp_name}': {exc}"
                logger.error(err)
                errors.append(err)

    # Merge new TCs into per_component_tcs
    for comp_name, new_list in new_tcs.items():
        per_component_tcs.setdefault(comp_name, [])
        per_component_tcs[comp_name].extend(new_list)

    total_added = sum(len(v) for v in new_tcs.values())
    msg = f"[TC-GRAPH] fill_gaps iteration {gap_iterations + 1} added {total_added} test cases"
    logger.info(msg)
    _progress(cfg, 80, f"Gap-fill: added {total_added} test cases")

    return {
        "per_component_test_cases": per_component_tcs,
        "gap_fill_iterations": gap_iterations + 1,
        "errors": errors,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 6: assemble_test_suite
# ─────────────────────────────────────────────────────────────────────────────


def assemble_test_suite(state: TCGenerationState, config: RunnableConfig) -> dict:
    """
    Pure Python.  Merges all per-component test cases, deduplicates by
    (threat_id, tool_name), assigns sequential IDs (TC-001, TC-002, …),
    and builds the final test suite dict with metadata.
    """
    cfg: TCGenConfig = config.get("configurable", {})
    per_component_tcs: Dict[str, List[Dict]] = state.get("per_component_test_cases", {})
    coverage_report: Optional[CoverageReport] = state.get("coverage_report")
    all_threat_ids: List[str] = state.get("all_threat_ids", [])

    _progress(cfg, 90, "Assembling and deduplicating final test suite…")

    # Collect all test cases, preserving the component they came from
    raw_all: List[Dict] = []
    for comp_name, tc_list in per_component_tcs.items():
        for tc in tc_list:
            raw_all.append({**tc, "_source_component": comp_name})

    # Deduplicate by (threat_id, tool_name)
    seen: set[tuple] = set()
    deduped: List[Dict] = []
    for tc in raw_all:
        tid = tc.get("threat_id", "")
        tool_name = ""
        exec_block = tc.get("execution") or {}
        if isinstance(exec_block, dict):
            tool_obj = exec_block.get("tool") or {}
            if isinstance(tool_obj, dict):
                tool_name = tool_obj.get("name", "")
        key = (tid, tool_name, tc.get("title", ""))
        if key not in seen:
            seen.add(key)
            deduped.append(tc)

    # Sort by risk level (Critical first), then by threat_id
    _risk_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    deduped.sort(
        key=lambda tc: (
            _risk_order.get(tc.get("risk_level", "Low"), 4),
            tc.get("threat_id", ""),
        )
    )

    # Assign sequential IDs and strip internal _source_component field
    final_tcs: List[Dict] = []
    by_risk: Dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    categories: set[str] = set()
    for i, tc in enumerate(deduped, start=1):
        tc_copy = {k: v for k, v in tc.items() if not k.startswith("_")}
        tc_copy["id"] = f"TC-{i:03d}"
        final_tcs.append(tc_copy)
        risk = tc_copy.get("risk_level", "Low")
        if risk in by_risk:
            by_risk[risk] += 1
        cat = tc_copy.get("category")
        if cat:
            categories.add(str(cat))

    # Build coverage metadata
    cr = coverage_report
    cov_pct = cr.coverage_pct if cr else (1.0 if all_threat_ids else 1.0)
    uncovered = cr.uncovered_threats if cr else []

    test_suite = {
        "meta": {
            "schema_version": "2.0",
            "generated_by": "tc_graph",
            "execution": {
                "parallel": False,
                "timeout_per_test_seconds": 120,
                "network": "isolated",
            },
        },
        "test_cases": final_tcs,
        "summary": {
            "total_tests": len(final_tcs),
            "by_risk": by_risk,
            "coverage": sorted(categories),
            "coverage_metadata": {
                "total_threats_in_scope": len(all_threat_ids),
                "threats_covered": int(cov_pct * len(all_threat_ids)) if all_threat_ids else 0,
                "coverage_pct": round(cov_pct * 100, 1),
                "uncovered_threat_ids": uncovered,
            },
        },
    }

    msg = (
        f"[TC-GRAPH] Assembly complete — {len(final_tcs)} test cases "
        f"({len(deduped) - len(final_tcs)} duplicates removed), "
        f"coverage {round(cov_pct*100,1)}%"
    )
    logger.info(msg)
    _progress(cfg, 100, f"Done — {len(final_tcs)} security test cases generated ({cov_pct*100:.0f}% coverage)")

    return {
        "final_test_suite": test_suite,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Conditional routing
# ─────────────────────────────────────────────────────────────────────────────


def _route_after_validate(state: TCGenerationState) -> str:
    """
    Decide whether to fill gaps or assemble the final suite.
    Routing:
      - coverage meets threshold   → assemble_test_suite
      - gap-fill iterations exhausted → assemble_test_suite  (best effort)
      - otherwise                  → fill_gaps
    """
    cr: Optional[CoverageReport] = state.get("coverage_report")
    coverage_cfg: CoverageConfig = state.get("coverage_config") or CoverageConfig()

    if cr is None or cr.meets_threshold:
        return "assemble_test_suite"

    iterations = state.get("gap_fill_iterations", 0)
    if iterations >= coverage_cfg.max_gap_fill_iterations:
        logger.warning(
            "[TC-GRAPH] Gap-fill cap (%d) reached — assembling best-effort suite",
            coverage_cfg.max_gap_fill_iterations,
        )
        return "assemble_test_suite"

    return "fill_gaps"


# ─────────────────────────────────────────────────────────────────────────────
# Graph construction
# ─────────────────────────────────────────────────────────────────────────────


def build_tc_graph() -> Any:
    """Compile and return the LangGraph test-case generation pipeline."""
    graph = StateGraph(TCGenerationState)

    graph.add_node("parse_or_passthrough", parse_or_passthrough)
    graph.add_node("decompose_threats", decompose_threats)
    graph.add_node("retrieve_tc_rag_context", retrieve_tc_rag_context)
    graph.add_node("generate_per_component", generate_per_component)
    graph.add_node("validate_coverage", validate_coverage)
    graph.add_node("fill_gaps", fill_gaps)
    graph.add_node("assemble_test_suite", assemble_test_suite)

    graph.set_entry_point("parse_or_passthrough")
    graph.add_edge("parse_or_passthrough", "decompose_threats")
    graph.add_edge("decompose_threats", "retrieve_tc_rag_context")
    graph.add_edge("retrieve_tc_rag_context", "generate_per_component")
    graph.add_edge("generate_per_component", "validate_coverage")
    graph.add_conditional_edges(
        "validate_coverage",
        _route_after_validate,
        {
            "assemble_test_suite": "assemble_test_suite",
            "fill_gaps": "fill_gaps",
        },
    )
    graph.add_edge("fill_gaps", "validate_coverage")
    graph.add_edge("assemble_test_suite", END)

    return graph.compile()


# Module-level compiled graph singleton
_compiled_tc_graph: Any = None


def get_compiled_tc_graph() -> Any:
    """Return the process-wide compiled TC generation graph (lazy-initialised)."""
    global _compiled_tc_graph
    if _compiled_tc_graph is None:
        logger.info("[TC-GRAPH] Compiling LangGraph test-case generation pipeline")
        _compiled_tc_graph = build_tc_graph()
        logger.info("[TC-GRAPH] Pipeline compiled successfully")
    return _compiled_tc_graph
