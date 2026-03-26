"""
threat_analysis.py — Pydantic request/response schemas for the threat analysis API.

These mirror the domain models (app.ai_modules.threat_modeler.models) but are
separated to allow independent API versioning and lightweight response shapes.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Request schemas
# ─────────────────────────────────────────────────────────────────────────────


class ThreatAnalysisRequest(BaseModel):
    """Body for POST /api/v1/threat-analysis/run and /stream."""

    architecture_text: str = Field(
        ...,
        min_length=50,
        description="Raw architecture description (Markdown or plain text)",
    )
    project_id: Optional[int] = Field(None, description="Project to scope this analysis to")
    domain: Optional[str] = Field(
        None,
        description="Industry domain key, e.g. 'finance', 'healthcare', 'ecommerce'",
    )
    compliance: List[str] = Field(
        default_factory=list,
        description="Compliance framework keys, e.g. ['pci-dss', 'gdpr']",
    )
    backend: str = Field("ollama", description="LLM backend: ollama|lmstudio|openai|anthropic|gemini|azure|openrouter|copilot")
    model: str = Field("llama3.2:1b", description="Model name / ID")
    api_key: Optional[str] = Field(None, description="API key for cloud backends")
    ollama_url: str = Field("http://localhost:11434")
    lmstudio_url: str = Field("http://localhost:1234")
    enable_rag: bool = Field(True, description="Whether to use Qdrant RAG context enrichment")

    # LLM generation parameters (optional overrides)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0, description="LLM temperature (0=deterministic, 2=creative). Default: 0.3")
    max_tokens: Optional[int] = Field(None, ge=128, le=32768, description="Max output tokens. Default: 4096")
    top_p: Optional[float] = Field(None, ge=0.0, le=1.0, description="Nucleus sampling top-p. Default: 0.9")
    repeat_penalty: Optional[float] = Field(None, ge=0.0, le=3.0, description="Repeat/frequency penalty. Default: 1.2")


# ─────────────────────────────────────────────────────────────────────────────
# Response sub-schemas (lightweight API shapes)
# ─────────────────────────────────────────────────────────────────────────────


class ComponentSummary(BaseModel):
    name: str
    comp_type: str
    trust_zone: str
    data_classification: str
    threat_count: int
    flaw_count: int
    control_count: int


class ThreatItem(BaseModel):
    id: str
    title: str
    description: str
    stride_category: str
    risk_level: str
    affected_components: List[str]
    cwe_id: Optional[str]
    mitre_technique_id: Optional[str]
    attack_vector: str
    impact: str
    likelihood: str


class AttackSurfaceItem(BaseModel):
    surface_type: str
    exposure: str
    authentication_required: bool
    description: str
    details: List[str]


class AssetItem(BaseModel):
    name: str
    type: str
    sensitivity: str
    description: str


class DesignFlawItem(BaseModel):
    id: str
    title: str
    description: str
    severity: str
    recommendation: str
    category: str
    affected_components: List[str]


class ControlItem(BaseModel):
    id: str
    title: str
    control_type: str
    implementation_status: str
    description: str
    addresses_threats: List[str]
    implementation_notes: str


class MitigationItem(BaseModel):
    threat_id: str
    control_id: Optional[str]
    title: str
    description: str
    residual_risk: str
    priority: int
    effort: str


class InteractionSummary(BaseModel):
    source_component: str
    target_component: str
    protocol: str
    encryption: bool
    trust_boundary_crossed: bool
    threat_count: int
    threats: List[ThreatItem] = []
    design_flaws: List[DesignFlawItem] = []


class ComponentDetailResponse(BaseModel):
    """Detailed response for GET /threat-analysis/{id}/components/{component_id}."""

    name: str
    comp_type: str
    description: str
    technology: str
    trust_zone: str
    data_classification: str
    assets: List[AssetItem]
    attack_surfaces: List[AttackSurfaceItem]
    threats: List[ThreatItem]
    design_flaws: List[DesignFlawItem]
    security_controls: List[ControlItem]
    rag_context_used: bool
    analysis_notes: str


class ThreatSummaryResponse(BaseModel):
    total_threats: int
    by_risk_level: Dict[str, int]
    by_stride_category: Dict[str, int]
    top_components_by_risk: List[str]
    design_flaw_count: int
    missing_controls_count: int


class ThreatAnalysisListItem(BaseModel):
    """Lightweight item for GET /threat-analysis list."""

    id: str
    status: str
    project_id: Optional[int] = None
    approved: bool = False
    domain: Optional[str]
    compliance: List[str]
    model: str
    backend: str
    total_components: int
    total_threats: int
    total_design_flaws: int
    rag_enabled: bool
    created_at: Optional[str]
    db_created_at: Optional[str] = None


class ThreatAnalysisResponse(BaseModel):
    """Full response for GET /threat-analysis/{id}."""

    id: str
    status: str
    project_id: Optional[int] = None
    approved: bool = False
    domain: Optional[str]
    compliance: List[str]
    model: str
    backend: str
    rag_enabled: bool
    total_components: int
    total_threats: int
    total_design_flaws: int
    architecture_text: str
    components: List[ComponentSummary]
    summary: ThreatSummaryResponse
    errors: List[str]
    created_at: Optional[str]
    report_json: Optional[Dict[str, Any]] = None   # only when ?full=true


class AsyncJobResponse(BaseModel):
    """Response for async trigger endpoints."""

    job_id: str
    analysis_id: str
    status: str = "running"
    message: str = "Analysis started"


class RAGStatusResponse(BaseModel):
    """Response for GET /threat-analysis/rag/status."""

    qdrant_available: bool
    sentence_transformers_available: bool
    security_knowledge_count: int
    project_history_count: int
    message: str
