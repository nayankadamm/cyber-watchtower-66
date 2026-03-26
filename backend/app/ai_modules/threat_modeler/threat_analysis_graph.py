"""
threat_analysis_graph.py — LangGraph orchestration pipeline for component-wise
threat analysis.

Pipeline stages:
  1. parse_architecture   — LLM extracts structured components & interfaces
  2. retrieve_rag_context — Qdrant retrieves relevant security KB entries
  3. analyze_components   — independent LLM call per component (parallel)
  4. analyze_interactions — LLM call per component interface / data flow
  5. identify_design_flaws — systemic architectural weaknesses
  6. generate_mitigations  — prioritised remediation roadmap
  7. aggregate_report      — assemble the final ThreatAnalysisReport

State flows through the graph as a typed dict; each node receives the full
state and returns a partial update.  Failures are captured in state["errors"]
so the pipeline continues as far as possible.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Annotated, Dict, List, Optional, Sequence

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict

from app.ai_modules.core.llm_client import LLMClient, LLMConfig, _extract_json
from app.ai_modules.core.rag_service import RAGService, get_rag_service
from app.ai_modules.core.prompt_templates import (
    PARSE_ARCHITECTURE_PROMPT,
    ANALYZE_COMPONENT_PROMPT,
    ANALYZE_INTERACTION_PROMPT,
    IDENTIFY_DESIGN_FLAWS_PROMPT,
    GENERATE_MITIGATIONS_PROMPT,
)
from app.ai_modules.threat_modeler.models import (
    ArchitectureComponent,
    ComponentInterface,
    ParsedArchitecture,
    ComponentAnalysisResult,
    InteractionAnalysisResult,
    DesignFlaw,
    Threat,
    SecurityControl,
    Mitigation,
    ThreatAnalysisReport,
    ThreatSummary,
    RiskMatrixEntry,
    StrideCategory,
    RiskLevel,
    ComponentType,
    DataSensitivity,
    SurfaceType,
    ExposureLevel,
    AccessVector,
    AssetType,
    ControlType,
    ImplementationStatus,
    FlawSeverity,
    Asset,
    AttackSurface,
    ExternalAccessVector,
)

logger = logging.getLogger("threat_analysis.graph")

# Maximum characters of architecture text embedded in any single LLM prompt.
# ~12 000 chars ≈ 3 000 tokens; leaves headroom for prompt template + output
# when running local 8B models with limited context windows.
ARCH_PROMPT_MAX_CHARS = 20_000


def _trunc_arch(text: str) -> str:
    """Truncate architecture text to ARCH_PROMPT_MAX_CHARS for prompt safety."""
    if len(text) <= ARCH_PROMPT_MAX_CHARS:
        return text
    cut = text[:ARCH_PROMPT_MAX_CHARS]
    # Trim to last newline to avoid cutting mid-word
    nl = cut.rfind("\n")
    if nl > ARCH_PROMPT_MAX_CHARS * 0.8:
        cut = cut[:nl]
    logger.warning(
        "[PROMPT] Architecture text truncated %d → %d chars for prompt",
        len(text), len(cut),
    )
    return cut + "\n\n[... content truncated for context window safety ...]"

# ─────────────────────────────────────────────────────────────────────────────
# Graph configuration (injected by the runner)
# ─────────────────────────────────────────────────────────────────────────────

class AnalysisConfig(TypedDict, total=False):
    """Runtime configuration injected into the graph via config["configurable"]."""
    llm_config: LLMConfig
    rag_service: Optional[RAGService]
    domain: Optional[str]
    compliance: List[str]
    job_id: Optional[str]
    progress_callback: Optional[Any]  # callable(pct: int, msg: str)
    project_id: Optional[int]  # when set, also query project-specific RAG


# ─────────────────────────────────────────────────────────────────────────────
# Graph state
# ─────────────────────────────────────────────────────────────────────────────

class ThreatAnalysisState(TypedDict):
    # Input
    architecture_text: str
    domain: Optional[str]
    compliance: List[str]

    # Stage 1 output
    parsed_architecture: Optional[ParsedArchitecture]

    # Stage 2 output — per-component context snippets
    rag_context: Dict[str, str]  # component_name -> formatted context text

    # Stage 3 output — one entry per component
    component_analyses: Dict[str, ComponentAnalysisResult]

    # Stage 4 output — one entry per interface
    interaction_analyses: List[InteractionAnalysisResult]

    # Stage 5 output — systemic design flaws
    systemic_design_flaws: List[DesignFlaw]

    # Stage 6 output
    all_controls: List[SecurityControl]
    all_mitigations: List[Mitigation]

    # Stage 7 — final report
    report: Optional[ThreatAnalysisReport]

    # Pipeline metadata
    errors: List[str]
    log: List[str]
    start_time: float


# ─────────────────────────────────────────────────────────────────────────────
# Helper: build domain & compliance context strings
# ─────────────────────────────────────────────────────────────────────────────

_DOMAINS = {
    "general": "General Purpose",
    "finance": "Financial Services",
    "healthcare": "Healthcare & Medical",
    "ecommerce": "E-Commerce & Retail",
    "government": "Government & Public Sector",
    "education": "Education",
    "manufacturing": "Manufacturing & Industrial",
    "technology": "Technology & SaaS",
    "energy": "Energy & Utilities",
    "cloud": "Cloud Infrastructure",
    "mobile": "Mobile Applications",
    "api": "API Services",
    "automotive": "Automotive & Mobility",
    "industrial": "Industrial Control Systems",
    "iot": "IoT & Edge",
}

_COMPLIANCE = {
    "pci-dss": "PCI-DSS",
    "hipaa": "HIPAA",
    "gdpr": "GDPR",
    "soc2": "SOC 2",
    "iso27001": "ISO 27001",
    "nist": "NIST CSF",
    "owasp": "OWASP",
    "fedramp": "FedRAMP",
    "iso21434": "ISO 21434",
    "iec62443": "IEC 62443",
}


def _domain_ctx(domain: Optional[str]) -> str:
    if not domain:
        return ""
    return f"**Domain:** {_DOMAINS.get(domain, domain)}\n"


def _compliance_ctx(compliance: List[str]) -> str:
    if not compliance or compliance == ["none"]:
        return ""
    labels = [_COMPLIANCE.get(c, c) for c in compliance if c != "none"]
    if not labels:
        return ""
    return f"**Compliance requirements:** {', '.join(labels)}\n"


# ─────────────────────────────────────────────────────────────────────────────
# Helper: safe Pydantic construction (handles partial/invalid LLM data)
# ─────────────────────────────────────────────────────────────────────────────

def _safe_enum(cls, val: Any, default: Any) -> Any:
    try:
        return cls(val)
    except Exception:
        return default


def _build_component(data: Dict) -> ArchitectureComponent:
    return ArchitectureComponent(
        name=str(data.get("name", "Unknown")),
        type=_safe_enum(ComponentType, data.get("type"), ComponentType.UNKNOWN),
        description=str(data.get("description", "")),
        technology=str(data.get("technology", "")),
        trust_zone=str(data.get("trust_zone", "")),
        data_classification=_safe_enum(DataSensitivity, data.get("data_classification"), DataSensitivity.INTERNAL),
        metadata=data.get("metadata", {}),
    )


def _build_interface(data: Dict) -> ComponentInterface:
    return ComponentInterface(
        source_component=str(data.get("source_component", "")),
        target_component=str(data.get("target_component", "")),
        protocol=str(data.get("protocol", "")),
        port=data.get("port"),
        data_types=data.get("data_types", []),
        authentication_method=str(data.get("authentication_method", "")),
        encryption=bool(data.get("encryption", True)),
        description=str(data.get("description", "")),
    )


def _build_threat(data: Dict, id_prefix: str = "T") -> Threat:
    tid = data.get("id") or f"{id_prefix}-{uuid.uuid4().hex[:6].upper()}"
    return Threat(
        id=str(tid),
        title=str(data.get("title", "Unnamed threat")),
        description=str(data.get("description", "")),
        stride_category=_safe_enum(StrideCategory, data.get("stride_category"), StrideCategory.TAMPERING),
        affected_components=data.get("affected_components", []),
        attack_vector=_safe_enum(AccessVector, data.get("attack_vector"), AccessVector.NETWORK),
        preconditions=data.get("preconditions", []),
        impact=str(data.get("impact", "")),
        likelihood=_safe_enum(RiskLevel, data.get("likelihood"), RiskLevel.MEDIUM),
        severity=_safe_enum(RiskLevel, data.get("severity"), RiskLevel.MEDIUM),
        risk_level=_safe_enum(RiskLevel, data.get("risk_level"), RiskLevel.MEDIUM),
        cwe_id=data.get("cwe_id"),
        mitre_technique_id=data.get("mitre_technique_id"),
        rag_references=data.get("rag_references", []),
    )


def _build_design_flaw(data: Dict, id_prefix: str = "DF") -> DesignFlaw:
    fid = data.get("id") or f"{id_prefix}-{uuid.uuid4().hex[:6].upper()}"
    return DesignFlaw(
        id=str(fid),
        title=str(data.get("title", "Unnamed flaw")),
        description=str(data.get("description", "")),
        affected_components=data.get("affected_components", []),
        severity=_safe_enum(FlawSeverity, data.get("severity"), FlawSeverity.MEDIUM),
        recommendation=str(data.get("recommendation", "")),
        category=str(data.get("category", "")),
    )


def _build_control(data: Dict, id_prefix: str = "C") -> SecurityControl:
    cid = data.get("id") or f"{id_prefix}-{uuid.uuid4().hex[:6].upper()}"
    return SecurityControl(
        id=str(cid),
        title=str(data.get("title", "Unnamed control")),
        control_type=_safe_enum(ControlType, data.get("control_type"), ControlType.PREVENTIVE),
        description=str(data.get("description", "")),
        addresses_threats=data.get("addresses_threats", []),
        implementation_status=_safe_enum(ImplementationStatus, data.get("implementation_status"), ImplementationStatus.RECOMMENDED),
        implementation_notes=str(data.get("implementation_notes", "")),
    )


def _build_mitigation(data: Dict) -> Mitigation:
    return Mitigation(
        threat_id=str(data.get("threat_id", "")),
        control_id=data.get("control_id"),
        title=str(data.get("title", "")),
        description=str(data.get("description", "")),
        residual_risk=_safe_enum(RiskLevel, data.get("residual_risk"), RiskLevel.LOW),
        priority=int(data.get("priority", 3)),
        effort=str(data.get("effort", "Medium")),
    )


def _build_external_access_vector(data: Dict) -> ExternalAccessVector:
    return ExternalAccessVector(
        component=str(data.get("component", "")),
        interface_type=str(data.get("interface_type", "")),
        protocol=str(data.get("protocol", "")),
        port=data.get("port"),
        direction=str(data.get("direction", "Bidirectional")),
        authenticated=bool(data.get("authenticated", False)),
        encrypted=bool(data.get("encrypted", False)),
        exposed_to=str(data.get("exposed_to", "")),
        description=str(data.get("description", "")),
    )


def _build_component_analysis(data: Dict, component: ArchitectureComponent) -> ComponentAnalysisResult:
    """Parse LLM JSON dict into a validated ComponentAnalysisResult."""
    threats = [_build_threat(t, id_prefix=f"T-{component.name[:3].upper()}") for t in data.get("threats", [])]
    flaws = [_build_design_flaw(f, id_prefix=f"DF-{component.name[:3].upper()}") for f in data.get("design_flaws", [])]
    controls = [_build_control(c, id_prefix=f"C-{component.name[:3].upper()}") for c in data.get("security_controls", [])]

    assets = []
    for a in data.get("assets", []):
        try:
            assets.append(Asset(
                name=str(a.get("name", "")),
                type=_safe_enum(AssetType, a.get("type"), AssetType.DATA),
                owner_component=str(a.get("owner_component", component.name)),
                sensitivity=_safe_enum(DataSensitivity, a.get("sensitivity"), DataSensitivity.INTERNAL),
                description=str(a.get("description", "")),
            ))
        except Exception:
            pass

    surfaces = []
    for s in data.get("attack_surfaces", []):
        try:
            surfaces.append(AttackSurface(
                component=str(s.get("component", component.name)),
                surface_type=_safe_enum(SurfaceType, s.get("surface_type"), SurfaceType.API),
                exposure=_safe_enum(ExposureLevel, s.get("exposure"), ExposureLevel.INTERNAL),
                authentication_required=bool(s.get("authentication_required", True)),
                description=str(s.get("description", "")),
                details=s.get("details", []),
            ))
        except Exception:
            pass

    return ComponentAnalysisResult(
        component=component,
        assets=assets,
        attack_surfaces=surfaces,
        threats=threats,
        design_flaws=flaws,
        security_controls=controls,
        rag_context_used=bool(data.get("rag_context_used", False)),
        analysis_notes=str(data.get("analysis_notes", "")),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Node 1: parse_architecture
# ─────────────────────────────────────────────────────────────────────────────

def parse_architecture(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """
    LLM call to extract structured components and interfaces from raw
    architecture text.
    """
    t0 = time.time()
    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    domain = state.get("domain") or cfg.get("domain")
    compliance = state.get("compliance") or cfg.get("compliance", [])

    logger.info("[PARSE] Starting architecture parsing")
    _progress(cfg, 5, "Parsing architecture structure…")

    client = LLMClient(llm_config)
    client.load_model()

    prompt = PARSE_ARCHITECTURE_PROMPT.render(
        architecture_text=_trunc_arch(state["architecture_text"]),
        domain_context=_domain_ctx(domain),
        compliance_context=_compliance_ctx(compliance),
    )

    logger.debug("[PARSE] Prompt length: %d chars", len(prompt))

    try:
        # JSON-only output — use max_tokens from LLMConfig (set via settings page /
        # pipeline_config.json / LLM_MAX_TOKENS env var).  Do NOT hardcode a limit
        # here; large architectures with many components and external_access_vectors
        # can easily produce 3 000+ token responses.
        parsed_data = client.complete_json(prompt)

        # Guard: some models return a bare list of components instead of the
        # expected wrapper dict.  Coerce gracefully so we don't crash on .get().
        if isinstance(parsed_data, list):
            logger.warning(
                "[PARSE] LLM returned a bare list — wrapping into expected dict shape"
            )
            parsed_data = {"components": parsed_data}
        elif not isinstance(parsed_data, dict):
            raise ValueError(
                f"Expected a JSON object from LLM, got {type(parsed_data).__name__}"
            )
        ext_vectors = [
            _build_external_access_vector(v)
            for v in parsed_data.get("external_access_vectors", [])
            if isinstance(v, dict)
        ]
        pa = ParsedArchitecture(
            components=[_build_component(c) for c in parsed_data.get("components", []) if isinstance(c, dict)],
            interfaces=[_build_interface(i) for i in parsed_data.get("interfaces", []) if isinstance(i, dict)],
            trust_boundaries=parsed_data.get("trust_boundaries", []),
            external_dependencies=parsed_data.get("external_dependencies", []),
            external_access_vectors=ext_vectors,
            summary=parsed_data.get("summary", ""),
        )
        n_comp = len(pa.components)
        n_iface = len(pa.interfaces)
        n_ext = len(ext_vectors)
        msg = f"[PARSE] Extracted {n_comp} components, {n_iface} interfaces, {n_ext} external access vectors in {time.time()-t0:.1f}s"
        logger.info(msg)
        _progress(cfg, 10, f"Architecture parsed — {n_comp} components · {n_iface} interfaces · {n_ext} external access vectors")
        return {
            "parsed_architecture": pa,
            "log": state.get("log", []) + [msg],
        }
    except Exception as exc:
        err = f"[PARSE] Architecture parsing failed: {exc}"
        logger.error(err)
        return {
            "parsed_architecture": ParsedArchitecture(summary="Parse failed"),
            "errors": state.get("errors", []) + [err],
            "log": state.get("log", []) + [err],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Node 2: retrieve_rag_context
# ─────────────────────────────────────────────────────────────────────────────

def retrieve_rag_context(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """
    For each component, query the Qdrant security knowledge base and
    project history.  Assembles per-component context snippets for injection
    into the analysis prompts.
    """
    cfg: AnalysisConfig = config.get("configurable", {})
    pa = state.get("parsed_architecture")
    if pa is None or not pa.components:
        logger.warning("[RAG] No parsed architecture — skipping RAG retrieval")
        return {"rag_context": {}}

    rag: RAGService = cfg.get("rag_service") or get_rag_service()

    if not rag.is_available():
        logger.warning("[RAG] Qdrant not available — analysis will proceed without RAG context")
        _progress(cfg, 20, "RAG unavailable — proceeding without security KB context")
        return {"rag_context": {}}

    logger.info("[RAG] Beginning context retrieval for %d components", len(pa.components))
    _progress(cfg, 15, "Retrieving security knowledge base context…")

    project_id: Optional[int] = cfg.get("project_id")

    context: Dict[str, str] = {}
    for comp in pa.components:
        queries = [
            f"{comp.type.value} security threats",
            f"{comp.technology} vulnerabilities" if comp.technology else f"{comp.name} attack vectors",
            f"{comp.trust_zone} trust boundary threats" if comp.trust_zone else "authentication bypass",
        ]
        # Shared security knowledge base
        docs = rag.query_multi(queries, top_k_per_query=3)

        # Project-specific RAG (approved analyses + uploaded docs)
        if project_id:
            for q in queries:
                project_docs = rag.query_project(q, project_id, top_k=2)
                for pd in project_docs:
                    if pd.id not in {d.id for d in docs}:
                        docs.append(pd)

        context[comp.name] = rag.format_context(docs, max_chars=2000)
        n = len(docs)
        logger.debug("[RAG] Component '%s' → %d docs retrieved (project_id=%s)", comp.name, n, project_id)
        if n < 3:
            logger.warning("[RAG] Only %d docs retrieved for component '%s'", n, comp.name)

    msg = f"[RAG] Context retrieved for {len(context)} components"
    if project_id:
        msg += f" (project {project_id})"
    logger.info(msg)
    _progress(cfg, 20, "Security knowledge base context loaded")
    return {
        "rag_context": context,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 3: analyze_components (parallel fan-out)
# ─────────────────────────────────────────────────────────────────────────────

def _analyze_single_component(
    comp: ArchitectureComponent,
    interfaces: List[ComponentInterface],
    rag_ctx: str,
    domain_ctx: str,
    compliance_ctx: str,
    architecture_summary: str,
    client: LLMClient,
    external_vectors: Optional[List] = None,
) -> ComponentAnalysisResult:
    """Analyse one component — runs in a thread pool for parallelism."""
    comp_prefix = re.sub(r"[^A-Z0-9]", "", comp.name.upper())[:4] or "COMP"

    # Summarise relevant interfaces
    if interfaces:
        iface_lines = []
        for iface in interfaces:
            direction = "→" if iface.source_component == comp.name else "←"
            peer = iface.target_component if iface.source_component == comp.name else iface.source_component
            iface_lines.append(
                f"  {direction} {peer}: {iface.protocol} port={iface.port} "
                f"auth={iface.authentication_method} encrypted={iface.encryption}"
            )
        interfaces_text = "\n".join(iface_lines)
    else:
        interfaces_text = "  (no explicit interfaces defined in architecture)"

    # Summarise external access vectors for this component
    if external_vectors:
        ev_lines = []
        for ev in external_vectors:
            ev_lines.append(
                f"  [{ev.interface_type}] {ev.protocol} port={ev.port} "
                f"auth={ev.authenticated} enc={ev.encrypted} "
                f"exposed_to={ev.exposed_to} dir={ev.direction} — {ev.description}"
            )
        external_vectors_text = ("\n## EXTERNAL ACCESS VECTORS (interfaces to the outside world)\n"
                                  + "\n".join(ev_lines))
    else:
        external_vectors_text = ""

    prompt = ANALYZE_COMPONENT_PROMPT.render(
        component_name=comp.name,
        component_type=comp.type.value,
        component_description=comp.description or "Not specified",
        component_technology=comp.technology or "Not specified",
        component_trust_zone=comp.trust_zone or "Not specified",
        component_data_classification=comp.data_classification.value,
        interfaces_text=interfaces_text + external_vectors_text,
        architecture_summary=architecture_summary[:800],
        domain_context=domain_ctx,
        compliance_context=compliance_ctx,
        rag_context=rag_ctx or "(No relevant security knowledge base entries available)",
        component_prefix=comp_prefix,
    )

    logger.info("[COMPONENT] Analyzing '%s' (%s)", comp.name, comp.type.value)
    logger.debug("[COMPONENT] Prompt length: %d chars", len(prompt))

    try:
        data = client.complete_json(prompt)
        result = _build_component_analysis(data, comp)
        result.rag_context_used = bool(rag_ctx)
        logger.info(
            "[COMPONENT] '%s' → %d threats, %d flaws, %d controls",
            comp.name, len(result.threats), len(result.design_flaws), len(result.security_controls),
        )
        return result
    except Exception as exc:
        logger.error("[COMPONENT] Analysis failed for '%s': %s", comp.name, exc)
        # Return minimal result so pipeline continues
        return ComponentAnalysisResult(
            component=comp,
            analysis_notes=f"Analysis failed: {exc}",
        )


def analyze_components(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """
    Fan-out: analyse each component independently.
    Uses a ThreadPoolExecutor for I/O-bound LLM calls so they run concurrently.
    """
    import concurrent.futures

    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    pa = state.get("parsed_architecture")
    domain = state.get("domain") or cfg.get("domain")
    compliance = state.get("compliance") or cfg.get("compliance", [])

    if pa is None or not pa.components:
        logger.warning("[COMPONENT] No components to analyze")
        return {"component_analyses": {}}

    rag_ctx_map = state.get("rag_context", {})
    domain_ctx = _domain_ctx(domain)
    compliance_ctx = _compliance_ctx(compliance)
    arch_summary = pa.summary

    logger.info("[COMPONENT] Analyzing %d components", len(pa.components))
    _progress(cfg, 25, f"Analyzing {len(pa.components)} components in parallel…")

    client = LLMClient(llm_config)
    client.load_model()

    # Build per-component interface list and external access vector list
    all_interfaces = pa.interfaces
    all_ext_vectors = pa.external_access_vectors if pa.external_access_vectors else []

    def _comp_interfaces(name: str) -> List[ComponentInterface]:
        return [i for i in all_interfaces if i.source_component == name or i.target_component == name]

    def _comp_ext_vectors(name: str):
        return [v for v in all_ext_vectors if v.component == name]

    results: Dict[str, ComponentAnalysisResult] = {}
    errors = list(state.get("errors", []))
    log_entries = list(state.get("log", []))

    n = len(pa.components)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(n, 6)) as executor:
        futures = {
            executor.submit(
                _analyze_single_component,
                comp,
                _comp_interfaces(comp.name),
                rag_ctx_map.get(comp.name, ""),
                domain_ctx,
                compliance_ctx,
                arch_summary,
                client,
                _comp_ext_vectors(comp.name),
            ): comp
            for comp in pa.components
        }
        completed = 0
        for future in concurrent.futures.as_completed(futures):
            comp = futures[future]
            completed += 1
            try:
                result = future.result()
                results[comp.name] = result
            except Exception as exc:
                err = f"[COMPONENT] Future failed for '{comp.name}': {exc}"
                logger.error(err)
                errors.append(err)
                results[comp.name] = ComponentAnalysisResult(component=comp, analysis_notes=str(exc))
            pct = 25 + int((completed / n) * 45)  # 25%→70%
            _progress(cfg, pct, f"Components: {completed}/{n} analyzed")

    total_threats = sum(len(r.threats) for r in results.values())
    msg = f"[COMPONENT] Analysis complete — {n} components, {total_threats} threats identified"
    logger.info(msg)
    log_entries.append(msg)
    _progress(cfg, 70, f"Component analysis done — {total_threats} threats")

    return {
        "component_analyses": results,
        "errors": errors,
        "log": log_entries,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 4: analyze_interactions
# ─────────────────────────────────────────────────────────────────────────────

def _analyze_single_interaction(
    iface: ComponentInterface,
    src_comp: Optional[ArchitectureComponent],
    tgt_comp: Optional[ArchitectureComponent],
    rag_ctx: str,
    domain_ctx: str,
    compliance_ctx: str,
    client: LLMClient,
) -> InteractionAnalysisResult:
    flow_prefix = (
        re.sub(r"[^A-Z0-9]", "", iface.source_component.upper())[:3] + "_"
        + re.sub(r"[^A-Z0-9]", "", iface.target_component.upper())[:3]
    )
    src_tz = src_comp.trust_zone if src_comp else ""
    tgt_tz = tgt_comp.trust_zone if tgt_comp else ""
    trust_boundary_crossed = bool(src_tz and tgt_tz and src_tz != tgt_tz)

    prompt = ANALYZE_INTERACTION_PROMPT.render(
        source_name=iface.source_component,
        source_type=(src_comp.type.value if src_comp else "Unknown"),
        source_trust_zone=src_tz or "Unknown",
        target_name=iface.target_component,
        target_type=(tgt_comp.type.value if tgt_comp else "Unknown"),
        target_trust_zone=tgt_tz or "Unknown",
        protocol=iface.protocol or "Unknown",
        port=str(iface.port) if iface.port else "Not specified",
        data_types=", ".join(iface.data_types) if iface.data_types else "Not specified",
        authentication_method=iface.authentication_method or "Not specified",
        encryption=str(iface.encryption),
        interface_description=iface.description or "",
        trust_boundary_crossed=str(trust_boundary_crossed),
        domain_context=domain_ctx,
        compliance_context=compliance_ctx,
        rag_context=rag_ctx or "(No relevant entries)",
        flow_prefix=flow_prefix,
    )

    logger.info("[INTERACTION] Analyzing '%s' → '%s' via %s",
                iface.source_component, iface.target_component, iface.protocol)
    logger.debug("[INTERACTION] Prompt length: %d chars", len(prompt))
    t0 = time.time()

    try:
        data = client.complete_json(prompt)
        threats = [_build_threat(t, id_prefix=f"IT-{flow_prefix}") for t in data.get("threats", [])]
        flaws = [_build_design_flaw(f, id_prefix=f"IDF-{flow_prefix}") for f in data.get("design_flaws", [])]
        result = InteractionAnalysisResult(
            source_component=iface.source_component,
            target_component=iface.target_component,
            interface=iface,
            threats=threats,
            design_flaws=flaws,
            trust_boundary_crossed=data.get("trust_boundary_crossed", trust_boundary_crossed),
            analysis_notes=str(data.get("analysis_notes", "")),
        )
        logger.info("[INTERACTION] '%s'→'%s' → %d threats, %d flaws in %.1fs",
                    iface.source_component, iface.target_component,
                    len(threats), len(flaws), time.time()-t0)
        return result
    except Exception as exc:
        logger.error("[INTERACTION] Analysis failed: %s", exc)
        return InteractionAnalysisResult(
            source_component=iface.source_component,
            target_component=iface.target_component,
            interface=iface,
            trust_boundary_crossed=trust_boundary_crossed,
            analysis_notes=f"Analysis failed: {exc}",
        )


def analyze_interactions(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """Analyse each component interface for interaction-level threats."""
    import concurrent.futures

    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    pa = state.get("parsed_architecture")
    domain = state.get("domain") or cfg.get("domain")
    compliance = state.get("compliance") or cfg.get("compliance", [])

    if pa is None or not pa.interfaces:
        logger.info("[INTERACTION] No interfaces to analyze")
        return {"interaction_analyses": []}

    domain_ctx = _domain_ctx(domain)
    compliance_ctx = _compliance_ctx(compliance)
    rag_ctx_map = state.get("rag_context", {})
    comp_map = {c.name: c for c in pa.components}

    logger.info("[INTERACTION] Analyzing %d interfaces", len(pa.interfaces))
    _progress(cfg, 72, f"Analyzing {len(pa.interfaces)} component interactions…")

    client = LLMClient(llm_config)
    client.load_model()

    results: List[InteractionAnalysisResult] = []
    errors = list(state.get("errors", []))
    log_entries = list(state.get("log", []))

    n = len(pa.interfaces)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(n, 4)) as executor:
        futures = {
            executor.submit(
                _analyze_single_interaction,
                iface,
                comp_map.get(iface.source_component),
                comp_map.get(iface.target_component),
                rag_ctx_map.get(iface.source_component, ""),
                domain_ctx,
                compliance_ctx,
                client,
            ): iface
            for iface in pa.interfaces
        }
        completed = 0
        for future in concurrent.futures.as_completed(futures):
            iface = futures[future]
            completed += 1
            try:
                results.append(future.result())
            except Exception as exc:
                err = f"[INTERACTION] Future failed '{iface.source_component}'→'{iface.target_component}': {exc}"
                logger.error(err)
                errors.append(err)
            pct = 72 + int((completed / n) * 12)  # 72%→84%
            _progress(cfg, pct, f"Interactions: {completed}/{n}")

    total_threats = sum(len(r.threats) for r in results)
    msg = f"[INTERACTION] Complete — {n} interfaces, {total_threats} interaction threats"
    logger.info(msg)
    log_entries.append(msg)
    _progress(cfg, 84, "Interaction analysis complete")

    return {
        "interaction_analyses": results,
        "errors": errors,
        "log": log_entries,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Node 5: identify_design_flaws
# ─────────────────────────────────────────────────────────────────────────────

def identify_design_flaws(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """Identify systemic architectural weaknesses from the full analysis so far."""
    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    pa = state.get("parsed_architecture")
    domain = state.get("domain") or cfg.get("domain")
    compliance = state.get("compliance") or cfg.get("compliance", [])

    if pa is None or not pa.components:
        return {"systemic_design_flaws": []}

    rag: RAGService = cfg.get("rag_service") or get_rag_service()
    rag_ctx = ""
    if rag.is_available():
        docs = rag.query("architectural security design flaws defense in depth", top_k=5)
        rag_ctx = rag.format_context(docs, max_chars=2000)

    comp_analyses = state.get("component_analyses", {})
    interaction_analyses = state.get("interaction_analyses", [])

    comp_summaries = []
    for name, ca in comp_analyses.items():
        t_count = len(ca.threats)
        high_threats = [t for t in ca.threats if t.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)]
        comp_summaries.append(
            f"  - {name} ({ca.component.type.value}): {t_count} threats, "
            f"{len(high_threats)} high/critical, {len(ca.design_flaws)} flaws"
        )

    interaction_summaries = []
    for ia in interaction_analyses:
        if ia.trust_boundary_crossed:
            interaction_summaries.append(
                f"  - {ia.source_component}→{ia.target_component} [TRUST BOUNDARY CROSSED]"
                f" {len(ia.threats)} threats"
            )

    all_threats_so_far = []
    for ca in comp_analyses.values():
        all_threats_so_far.extend(ca.threats)
    for ia in interaction_analyses:
        all_threats_so_far.extend(ia.threats)

    logger.info("[DESIGN] Identifying systemic design flaws (%d components, %d threats)",
                len(pa.components), len(all_threats_so_far))
    _progress(cfg, 85, "Identifying systemic design flaws…")

    client = LLMClient(llm_config)
    client.load_model()

    prompt = IDENTIFY_DESIGN_FLAWS_PROMPT.render(
        architecture_summary=pa.summary,
        component_count=len(pa.components),
        threat_count=len(all_threats_so_far),
        trust_boundaries=", ".join(pa.trust_boundaries) or "Not explicitly defined",
        component_summaries="\n".join(comp_summaries) or "  (none)",
        interaction_summaries="\n".join(interaction_summaries) or "  (no trust boundary crossings found)",
        domain_context=_domain_ctx(domain),
        compliance_context=_compliance_ctx(compliance),
        rag_context=rag_ctx or "(No relevant entries)",
    )

    logger.debug("[DESIGN] Prompt length: %d chars", len(prompt))
    errors = list(state.get("errors", []))
    log_entries = list(state.get("log", []))

    try:
        data = client.complete_json(prompt)
        flaws = [_build_design_flaw(f, id_prefix="SDF") for f in data.get("systemic_design_flaws", [])]
        msg = f"[DESIGN] Identified {len(flaws)} systemic design flaws"
        logger.info(msg)
        log_entries.append(msg)
        _progress(cfg, 88, f"Found {len(flaws)} systemic design flaws")
        return {
            "systemic_design_flaws": flaws,
            "log": log_entries,
        }
    except Exception as exc:
        err = f"[DESIGN] Design flaw identification failed: {exc}"
        logger.error(err)
        errors.append(err)
        return {
            "systemic_design_flaws": [],
            "errors": errors,
            "log": log_entries + [err],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Node 6: generate_mitigations
# ─────────────────────────────────────────────────────────────────────────────

def generate_mitigations(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """Generate prioritised mitigations for all threats and design flaws."""
    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    pa = state.get("parsed_architecture")
    domain = state.get("domain") or cfg.get("domain")
    compliance = state.get("compliance") or cfg.get("compliance", [])

    comp_analyses = state.get("component_analyses", {})
    interaction_analyses = state.get("interaction_analyses", [])
    systemic_flaws = state.get("systemic_design_flaws", [])

    # Collect all threats and flaws
    all_threats: List[Threat] = []
    for ca in comp_analyses.values():
        all_threats.extend(ca.threats)
    for ia in interaction_analyses:
        all_threats.extend(ia.threats)

    all_flaws: List[DesignFlaw] = []
    for ca in comp_analyses.values():
        all_flaws.extend(ca.design_flaws)
    for ia in interaction_analyses:
        all_flaws.extend(ia.design_flaws)
    all_flaws.extend(systemic_flaws)

    if not all_threats and not all_flaws:
        logger.warning("[MITIGATE] No threats or flaws to generate mitigations for")
        _progress(cfg, 95, "No threats found — skipping mitigation generation")
        return {"all_controls": [], "all_mitigations": []}

    rag: RAGService = cfg.get("rag_service") or get_rag_service()
    rag_ctx = ""
    if rag.is_available():
        docs = rag.query("security controls mitigations remediation", top_k=5)
        rag_ctx = rag.format_context(docs, max_chars=2000)

    # Truncate threat/flaw lists to avoid overly long prompts
    top_threats = sorted(
        all_threats, key=lambda t: {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Informational": 4}.get(t.risk_level.value, 4)
    )[:30]
    top_flaws = all_flaws[:15]

    threats_json = json.dumps(
        [{"id": t.id, "title": t.title, "stride_category": t.stride_category.value,
          "risk_level": t.risk_level.value, "affected_components": t.affected_components}
         for t in top_threats],
        indent=2
    )
    flaws_json = json.dumps(
        [{"id": f.id, "title": f.title, "severity": f.severity.value,
          "affected_components": f.affected_components}
         for f in top_flaws],
        indent=2
    )

    logger.info("[MITIGATE] Generating mitigations for %d threats, %d flaws",
                len(top_threats), len(top_flaws))
    _progress(cfg, 90, f"Generating mitigations for {len(top_threats)} threats…")

    client = LLMClient(llm_config)
    client.load_model()

    prompt = GENERATE_MITIGATIONS_PROMPT.render(
        architecture_summary=(pa.summary if pa else "")[:500],
        threat_count=len(top_threats),
        threats_json=threats_json,
        flaw_count=len(top_flaws),
        flaws_json=flaws_json,
        domain_context=_domain_ctx(domain),
        compliance_context=_compliance_ctx(compliance),
        rag_context=rag_ctx or "(No relevant entries)",
    )

    logger.debug("[MITIGATE] Prompt length: %d chars", len(prompt))
    errors = list(state.get("errors", []))
    log_entries = list(state.get("log", []))

    try:
        data = client.complete_json(prompt)
        # LLM may return a bare list instead of {"controls": [...], "mitigations": [...]}
        if isinstance(data, list):
            controls_raw = []
            mitigations_raw = data
        elif isinstance(data, dict):
            controls_raw = data.get("controls", data.get("security_controls", []))
            mitigations_raw = data.get("mitigations", data.get("prioritized_mitigations", []))
        else:
            controls_raw = []
            mitigations_raw = []
        controls = [_build_control(c) for c in controls_raw]
        mitigations = [_build_mitigation(m) for m in mitigations_raw]
        msg = f"[MITIGATE] Generated {len(controls)} controls, {len(mitigations)} mitigations"
        logger.info(msg)
        log_entries.append(msg)
        _progress(cfg, 95, f"Mitigation roadmap ready — {len(mitigations)} actions")
        return {
            "all_controls": controls,
            "all_mitigations": mitigations,
            "log": log_entries,
        }
    except Exception as exc:
        err = f"[MITIGATE] Mitigation generation failed: {exc}"
        logger.error(err)
        errors.append(err)
        return {
            "all_controls": [],
            "all_mitigations": [],
            "errors": errors,
            "log": log_entries + [err],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Node 7: aggregate_report
# ─────────────────────────────────────────────────────────────────────────────

def aggregate_report(state: ThreatAnalysisState, config: RunnableConfig) -> dict:
    """Assemble the final ThreatAnalysisReport from all pipeline outputs."""
    cfg: AnalysisConfig = config.get("configurable", {})
    llm_config: LLMConfig = cfg.get("llm_config", LLMConfig())
    pa = state.get("parsed_architecture")
    comp_analyses = state.get("component_analyses", {})
    interaction_analyses = state.get("interaction_analyses", [])
    systemic_flaws = state.get("systemic_design_flaws", [])
    controls = state.get("all_controls", [])
    mitigations = state.get("all_mitigations", [])

    logger.info("[REPORT] Assembling final threat analysis report")
    _progress(cfg, 97, "Assembling final report…")

    # Collect all threats
    all_threats: List[Threat] = []
    for ca in comp_analyses.values():
        all_threats.extend(ca.threats)
    for ia in interaction_analyses:
        all_threats.extend(ia.threats)

    # Build risk matrix
    risk_matrix = [
        RiskMatrixEntry(
            component=c,
            threat_id=t.id,
            stride_category=t.stride_category,
            risk_level=t.risk_level,
            mitigated=t.id in {m.threat_id for m in mitigations},
        )
        for t in all_threats
        for c in t.affected_components
    ]

    # Build summary stats
    risk_counts: Dict[str, int] = {}
    stride_counts: Dict[str, int] = {}
    for t in all_threats:
        risk_counts[t.risk_level.value] = risk_counts.get(t.risk_level.value, 0) + 1
        stride_counts[t.stride_category.value] = stride_counts.get(t.stride_category.value, 0) + 1

    # Top components by threat count
    comp_threat_counts = {
        name: len(ca.threats) for name, ca in comp_analyses.items()
    }
    top_components = sorted(comp_threat_counts, key=lambda k: comp_threat_counts[k], reverse=True)[:5]

    all_flaws_count = (
        sum(len(ca.design_flaws) for ca in comp_analyses.values())
        + sum(len(ia.design_flaws) for ia in interaction_analyses)
        + len(systemic_flaws)
    )
    missing_controls = sum(
        1 for c in controls if c.implementation_status.value in ("Missing", "Partial")
    )

    summary = ThreatSummary(
        total_threats=len(all_threats),
        by_risk_level=risk_counts,
        by_stride_category=stride_counts,
        top_components_by_risk=top_components,
        design_flaw_count=all_flaws_count,
        missing_controls_count=missing_controls,
    )

    elapsed = time.time() - state.get("start_time", time.time())
    report = ThreatAnalysisReport(
        architecture_text=state["architecture_text"],
        domain=state.get("domain") or cfg.get("domain"),
        compliance=state.get("compliance") or cfg.get("compliance", []),
        parsed_architecture=pa,
        component_analyses=list(comp_analyses.values()),
        interaction_analyses=interaction_analyses,
        systemic_design_flaws=systemic_flaws,
        all_threats=all_threats,
        all_controls=controls,
        prioritized_mitigations=sorted(mitigations, key=lambda m: m.priority),
        risk_matrix=risk_matrix,
        summary=summary,
        model_used=llm_config.model,
        backend_used=llm_config.backend,
        rag_enabled=bool(state.get("rag_context")),
        pipeline_log=state.get("log", []),
        errors=state.get("errors", []),
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    msg = (
        f"[REPORT] Done in {elapsed:.1f}s — "
        f"{len(pa.components if pa else [])} components, "
        f"{len(all_threats)} threats, "
        f"{all_flaws_count} design flaws, "
        f"{len(mitigations)} mitigations"
    )
    logger.info(msg)
    _progress(cfg, 100, "Analysis complete!")

    return {
        "report": report,
        "log": state.get("log", []) + [msg],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Progress helper
# ─────────────────────────────────────────────────────────────────────────────

def _progress(cfg: AnalysisConfig, pct: int, msg: str) -> None:
    """Post progress update to the callback if provided."""
    cb = cfg.get("progress_callback")
    if callable(cb):
        try:
            cb(pct, msg)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Graph construction
# ─────────────────────────────────────────────────────────────────────────────

def build_graph() -> Any:
    """Compile and return the LangGraph StateGraph."""
    graph = StateGraph(ThreatAnalysisState)

    graph.add_node("parse_architecture", parse_architecture)
    graph.add_node("retrieve_rag_context", retrieve_rag_context)
    graph.add_node("analyze_components", analyze_components)
    graph.add_node("analyze_interactions", analyze_interactions)
    graph.add_node("identify_design_flaws", identify_design_flaws)
    graph.add_node("generate_mitigations", generate_mitigations)
    graph.add_node("aggregate_report", aggregate_report)

    graph.set_entry_point("parse_architecture")
    graph.add_edge("parse_architecture", "retrieve_rag_context")
    graph.add_edge("retrieve_rag_context", "analyze_components")
    graph.add_edge("analyze_components", "analyze_interactions")
    graph.add_edge("analyze_interactions", "identify_design_flaws")
    graph.add_edge("identify_design_flaws", "generate_mitigations")
    graph.add_edge("generate_mitigations", "aggregate_report")
    graph.add_edge("aggregate_report", END)

    return graph.compile()


# Module-level compiled graph singleton
_compiled_graph: Any = None


def get_compiled_graph() -> Any:
    """Return the process-wide compiled graph (lazy-initialised)."""
    global _compiled_graph
    if _compiled_graph is None:
        logger.info("[GRAPH] Compiling LangGraph threat analysis pipeline")
        _compiled_graph = build_graph()
        logger.info("[GRAPH] Pipeline compiled successfully")
    return _compiled_graph
