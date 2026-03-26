"""
models.py — Pydantic domain models for component-wise threat analysis.

These models represent the *semantic* data structures produced by the
LangGraph analysis pipeline.  They are serialisable to/from JSON and used:
  - As structured outputs validated from LLM responses
  - As the source of truth written to the database
  - As response bodies in the REST API (via matching schema classes in
    app.schemas.threat_analysis)
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Enumerations
# ─────────────────────────────────────────────────────────────────────────────


class ComponentType(str, Enum):
    SERVICE = "Service"
    DATABASE = "Database"
    GATEWAY = "Gateway"
    EXTERNAL = "External"
    USER = "User"
    QUEUE = "Queue"
    CACHE = "Cache"
    STORAGE = "Storage"
    LOAD_BALANCER = "LoadBalancer"
    CDN = "CDN"
    AUTH = "Auth"
    SCHEDULER = "Scheduler"
    MONITOR = "Monitor"
    CI_CD = "CI/CD"
    UNKNOWN = "Unknown"


class AssetType(str, Enum):
    DATA = "Data"
    SYSTEM = "System"
    PERSON = "Person"
    INTANGIBLE = "Intangible"


class DataSensitivity(str, Enum):
    PUBLIC = "Public"
    INTERNAL = "Internal"
    CONFIDENTIAL = "Confidential"
    RESTRICTED = "Restricted"
    SECRET = "Secret"


class SurfaceType(str, Enum):
    NETWORK_ENDPOINT = "NetworkEndpoint"
    API = "API"
    UI = "UI"
    FILE_SYSTEM = "FileSystem"
    DATABASE_CONN = "DatabaseConnection"
    MESSAGE_QUEUE = "MessageQueue"
    ADMIN_INTERFACE = "AdminInterface"
    INTER_PROCESS = "InterProcess"
    # Physical / wireless / industrial
    PHYSICAL_PORT = "PhysicalPort"           # USB, Ethernet jack, RS-232
    WIRELESS_INTERFACE = "WirelessInterface"  # WiFi, Bluetooth, Zigbee, GSM/LTE
    INDUSTRIAL_PROTOCOL = "IndustrialProtocol" # Modbus, OPC-UA, BACnet, PROFINET
    FIELD_BUS = "FieldBus"                    # CAN bus, PROFIBUS, EtherCAT


class ExposureLevel(str, Enum):
    INTERNET = "Internet"
    DMZ = "DMZ"
    INTERNAL = "Internal"
    PRIVATE = "Private"


class ExternalAccessVector(BaseModel):
    """
    A physical or logical interface that exposes this system to the outside world
    (e.g. Ethernet port, WiFi, Bluetooth, USB, REST-API, WebSocket, MQTT, OCPP,
    Modbus/TCP, OPC-UA, serial/RS-232, GSM/LTE, CAN bus).
    """

    component: str = Field("", description="Component that exposes this access vector")
    interface_type: str = Field(
        "",
        description=(
            "Physical or logical interface category: Ethernet|WiFi|Bluetooth|USB|"
            "Serial|GSM-LTE|REST-API|WebSocket|MQTT|OCPP|Modbus|OPC-UA|BACnet|"
            "CAN-Bus|PROFINET|ZigBee|NFC|OTA-Update|Cloud-API|Payment-Gateway|VPN"
        ),
    )
    protocol: str = Field("", description="Specific protocol: TCP/IP, HTTPS, Modbus-TCP ...")
    port: Optional[int] = Field(None)
    direction: str = Field("Bidirectional", description="Inbound|Outbound|Bidirectional")
    authenticated: bool = Field(False, description="Whether access requires authentication")
    encrypted: bool = Field(False, description="Whether the channel is encrypted")
    exposed_to: str = Field(
        "",
        description="Who/what is on the other side: Internet|Partner-Network|Local-LAN|Field-Devices|Physical-Access|Cloud",
    )
    description: str = Field("", description="What is accessible via this vector")


class AccessVector(str, Enum):
    NETWORK = "Network"       # remotely exploitable
    ADJACENT = "Adjacent"     # local network / same subnet
    LOCAL = "Local"           # requires local access
    PHYSICAL = "Physical"     # requires physical access


class StrideCategory(str, Enum):
    SPOOFING = "Spoofing"
    TAMPERING = "Tampering"
    REPUDIATION = "Repudiation"
    INFORMATION_DISCLOSURE = "InformationDisclosure"
    DENIAL_OF_SERVICE = "DenialOfService"
    ELEVATION_OF_PRIVILEGE = "ElevationOfPrivilege"


class RiskLevel(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"


class ControlType(str, Enum):
    PREVENTIVE = "Preventive"
    DETECTIVE = "Detective"
    CORRECTIVE = "Corrective"
    DETERRENT = "Deterrent"
    COMPENSATING = "Compensating"


class ImplementationStatus(str, Enum):
    EXISTING = "Existing"
    MISSING = "Missing"
    PARTIAL = "Partial"
    RECOMMENDED = "Recommended"


class FlawSeverity(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


# ─────────────────────────────────────────────────────────────────────────────
# Architecture extraction models
# ─────────────────────────────────────────────────────────────────────────────


class ArchitectureComponent(BaseModel):
    """A single node in the architecture graph."""

    name: str = Field(..., description="Human-readable component name, e.g. 'API Gateway'")
    type: ComponentType = Field(ComponentType.UNKNOWN)
    description: str = Field("", description="Role and responsibility within the system")
    technology: str = Field("", description="Technology / framework, e.g. 'Kong', 'PostgreSQL 15'")
    trust_zone: str = Field("", description="Trust boundary label: 'Internet', 'DMZ', 'Internal', 'Data Tier'")
    data_classification: DataSensitivity = Field(
        DataSensitivity.INTERNAL,
        description="Highest sensitivity of data handled by this component",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Any extra key/value pairs extracted from the architecture",
    )


class ComponentInterface(BaseModel):
    """A directed data-flow edge between two components."""

    source_component: str = Field(..., description="Name of the originating component")
    target_component: str = Field(..., description="Name of the receiving component")
    protocol: str = Field("", description="e.g. 'HTTPS', 'gRPC', 'AMQP'")
    port: Optional[int] = Field(None)
    data_types: List[str] = Field(default_factory=list, description="Types of data in transit")
    authentication_method: str = Field("", description="e.g. 'JWT', 'mTLS', 'API Key', 'None'")
    encryption: bool = Field(True, description="Whether the channel is encrypted in transit")
    description: str = Field("")


class ParsedArchitecture(BaseModel):
    """Structured representation extracted from raw architecture text by the LLM."""

    components: List[ArchitectureComponent] = Field(default_factory=list)
    interfaces: List[ComponentInterface] = Field(default_factory=list)
    trust_boundaries: List[str] = Field(default_factory=list)
    external_dependencies: List[str] = Field(default_factory=list)
    external_access_vectors: List[ExternalAccessVector] = Field(
        default_factory=list,
        description="Physical and logical interfaces exposing the system to the outside world",
    )
    summary: str = Field("")


# ─────────────────────────────────────────────────────────────────────────────
# Threat analysis models
# ─────────────────────────────────────────────────────────────────────────────


class Asset(BaseModel):
    """A data or system resource owned / processed by a component."""

    name: str
    type: AssetType = AssetType.DATA
    owner_component: str = ""
    sensitivity: DataSensitivity = DataSensitivity.INTERNAL
    description: str = ""


class AttackSurface(BaseModel):
    """An exposed surface that an attacker could potentially abuse."""

    component: str
    surface_type: SurfaceType
    exposure: ExposureLevel = ExposureLevel.INTERNAL
    authentication_required: bool = True
    description: str = ""
    details: List[str] = Field(default_factory=list, description="Specific endpoints / paths / ports")


class Threat(BaseModel):
    """A single, concrete threat identified for one or more components."""

    id: str = Field(..., description="Unique ID, e.g. 'T-001'")
    title: str
    description: str = ""
    stride_category: StrideCategory
    affected_components: List[str] = Field(default_factory=list)
    attack_vector: AccessVector = AccessVector.NETWORK
    preconditions: List[str] = Field(default_factory=list)
    impact: str = ""
    likelihood: RiskLevel = RiskLevel.MEDIUM
    severity: RiskLevel = RiskLevel.MEDIUM
    risk_level: RiskLevel = RiskLevel.MEDIUM
    cwe_id: Optional[str] = Field(None, description="e.g. 'CWE-89'")
    mitre_technique_id: Optional[str] = Field(None, description="e.g. 'T1190'")
    rag_references: List[str] = Field(default_factory=list, description="Source KB entries used")


class SecurityControl(BaseModel):
    """An existing or recommended security control."""

    id: str = Field(..., description="Unique ID, e.g. 'C-001'")
    title: str
    control_type: ControlType = ControlType.PREVENTIVE
    description: str = ""
    addresses_threats: List[str] = Field(default_factory=list, description="Threat IDs this control mitigates")
    implementation_status: ImplementationStatus = ImplementationStatus.MISSING
    implementation_notes: str = ""


class DesignFlaw(BaseModel):
    """An architectural-level design weakness (not a specific exploitation path)."""

    id: str = Field(..., description="Unique ID, e.g. 'DF-001'")
    title: str
    description: str = ""
    affected_components: List[str] = Field(default_factory=list)
    severity: FlawSeverity = FlawSeverity.MEDIUM
    recommendation: str = ""
    category: str = Field("", description="e.g. 'Missing Defense-in-Depth', 'Trust Boundary Violation'")


class Mitigation(BaseModel):
    """Mapping of a threat to a concrete remediation action."""

    threat_id: str
    control_id: Optional[str] = None
    title: str = ""
    description: str = ""
    residual_risk: RiskLevel = RiskLevel.LOW
    priority: int = Field(1, ge=1, le=5, description="1 = highest priority")
    effort: str = Field("Medium", description="Low / Medium / High / Very High")


# ─────────────────────────────────────────────────────────────────────────────
# Per-component & per-interaction analysis results
# ─────────────────────────────────────────────────────────────────────────────


class ComponentAnalysisResult(BaseModel):
    """Complete threat analysis output for a single architecture component."""

    component: ArchitectureComponent
    assets: List[Asset] = Field(default_factory=list)
    attack_surfaces: List[AttackSurface] = Field(default_factory=list)
    threats: List[Threat] = Field(default_factory=list)
    design_flaws: List[DesignFlaw] = Field(default_factory=list)
    security_controls: List[SecurityControl] = Field(default_factory=list)
    rag_context_used: bool = False
    analysis_notes: str = ""


class InteractionAnalysisResult(BaseModel):
    """Threat analysis for the data flow between two components."""

    source_component: str
    target_component: str
    interface: ComponentInterface
    threats: List[Threat] = Field(default_factory=list)
    design_flaws: List[DesignFlaw] = Field(default_factory=list)
    trust_boundary_crossed: bool = False
    analysis_notes: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# Aggregate report
# ─────────────────────────────────────────────────────────────────────────────


class RiskMatrixEntry(BaseModel):
    component: str
    threat_id: str
    stride_category: StrideCategory
    risk_level: RiskLevel
    mitigated: bool = False


class ThreatSummary(BaseModel):
    total_threats: int = 0
    by_risk_level: Dict[str, int] = Field(default_factory=dict)
    by_stride_category: Dict[str, int] = Field(default_factory=dict)
    top_components_by_risk: List[str] = Field(default_factory=list)
    design_flaw_count: int = 0
    missing_controls_count: int = 0


class ThreatAnalysisReport(BaseModel):
    """
    Top-level output of the LangGraph threat analysis pipeline.
    Stored as a JSON snapshot in the database + normalised into
    individual DB rows by the persistence layer.
    """

    # Source
    architecture_text: str = Field("", description="Raw input architecture text")
    domain: Optional[str] = None
    compliance: List[str] = Field(default_factory=list)

    # Parsed structure
    parsed_architecture: Optional[ParsedArchitecture] = None

    # Per-component results
    component_analyses: List[ComponentAnalysisResult] = Field(default_factory=list)

    # Interaction results
    interaction_analyses: List[InteractionAnalysisResult] = Field(default_factory=list)

    # Systemic design flaws (cross-cutting)
    systemic_design_flaws: List[DesignFlaw] = Field(default_factory=list)

    # All threats de-duplicated across components
    all_threats: List[Threat] = Field(default_factory=list)

    # All controls (existing + recommended)
    all_controls: List[SecurityControl] = Field(default_factory=list)

    # Prioritised mitigation roadmap
    prioritized_mitigations: List[Mitigation] = Field(default_factory=list)

    # Risk matrix (one row per threat × component)
    risk_matrix: List[RiskMatrixEntry] = Field(default_factory=list)

    # Summary statistics
    summary: ThreatSummary = Field(default_factory=ThreatSummary)

    # Pipeline metadata
    model_used: str = ""
    backend_used: str = ""
    rag_enabled: bool = False
    pipeline_log: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    created_at: str = ""
