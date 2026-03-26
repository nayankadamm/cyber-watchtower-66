"""
threat_analysis.py — SQLAlchemy ORM models for component-wise threat analysis.

Table hierarchy:
  threat_analyses           — top-level analysis record (parent)
    analyzed_components     — one row per extracted component
    analyzed_interfaces     — one row per component data-flow
    analyzed_threats        — one row per identified threat
    analyzed_controls       — one row per security control (existing or recommended)

The full structured report is also stored as a JSON snapshot in
`threat_analyses.report_json` for fast end-to-end retrieval without
reconstructing from normalised tables.
"""

from __future__ import annotations

import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class AnalysisStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"        # completed with some errors
    FAILED = "failed"


class ThreatAnalysis(Base):
    """
    Top-level threat analysis record.

    Contains both the raw architecture text, pipeline metadata, and
    the full ThreatAnalysisReport as a JSON snapshot for efficient reads.
    """

    __tablename__ = "threat_analyses"

    # Primary key — UUID string for external references
    id = Column(String(36), primary_key=True, index=True)

    # Ownership
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    approved = Column(Boolean, nullable=False, default=False)

    # Input
    architecture_text = Column(Text, nullable=False)
    domain = Column(String(64), nullable=True)
    compliance = Column(JSON, nullable=False, default=list)

    # LLM metadata
    model = Column(String(128), nullable=False, default="")
    backend = Column(String(64), nullable=False, default="")
    rag_enabled = Column(Boolean, nullable=False, default=False)

    # Summary counts (denormalised for fast list queries)
    total_components = Column(Integer, nullable=False, default=0)
    total_threats = Column(Integer, nullable=False, default=0)
    total_design_flaws = Column(Integer, nullable=False, default=0)

    # Full JSON snapshot for complete report retrieval
    report_json = Column(JSON, nullable=True)

    # Status
    status = Column(String(16), nullable=False, default=AnalysisStatus.RUNNING)
    errors = Column(JSON, nullable=False, default=list)

    # Timestamps
    created_at = Column(String(40), nullable=True)  # ISO-8601 string from the pipeline
    db_created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    db_updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Job tracking (links to AIJobManager)
    job_id = Column(String(36), nullable=True, index=True)

    # Relationships
    owner = relationship("User", foreign_keys=[user_id])
    project = relationship("Project", back_populates="threat_analyses")
    components = relationship(
        "AnalyzedComponent", back_populates="analysis", cascade="all, delete-orphan"
    )
    interfaces = relationship(
        "AnalyzedInterface", back_populates="analysis", cascade="all, delete-orphan"
    )
    threats = relationship(
        "AnalyzedThreat", back_populates="analysis", cascade="all, delete-orphan"
    )
    controls = relationship(
        "AnalyzedControl", back_populates="analysis", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<ThreatAnalysis id={self.id!r} status={self.status!r} "
            f"threats={self.total_threats}>"
        )


class AnalyzedComponent(Base):
    """
    One row per architecture component extracted by the parse_architecture node.
    """

    __tablename__ = "analyzed_components"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(
        String(36),
        ForeignKey("threat_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name = Column(String(256), nullable=False)
    comp_type = Column(String(64), nullable=False, default="Unknown")
    description = Column(Text, nullable=True)
    technology = Column(String(256), nullable=True)
    trust_zone = Column(String(128), nullable=True)
    data_classification = Column(String(64), nullable=False, default="Internal")

    # Denormalised counts
    threat_count = Column(Integer, nullable=False, default=0)
    flaw_count = Column(Integer, nullable=False, default=0)
    control_count = Column(Integer, nullable=False, default=0)

    analysis = relationship("ThreatAnalysis", back_populates="components")

    def __repr__(self) -> str:
        return f"<AnalyzedComponent name={self.name!r} type={self.comp_type!r}>"


class AnalyzedInterface(Base):
    """
    One row per data-flow / interface between two components.
    """

    __tablename__ = "analyzed_interfaces"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(
        String(36),
        ForeignKey("threat_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    source_component = Column(String(256), nullable=False)
    target_component = Column(String(256), nullable=False)
    protocol = Column(String(64), nullable=True)
    encryption = Column(Boolean, nullable=False, default=True)
    trust_boundary_crossed = Column(Boolean, nullable=False, default=False)
    threat_count = Column(Integer, nullable=False, default=0)

    analysis = relationship("ThreatAnalysis", back_populates="interfaces")

    def __repr__(self) -> str:
        return (
            f"<AnalyzedInterface {self.source_component!r}→{self.target_component!r}"
            f" boundary={self.trust_boundary_crossed}>"
        )


class AnalyzedThreat(Base):
    """
    One row per identified threat.  Many-to-many with components is captured
    via the `affected_components` JSON list (denormalised for simplicity).
    """

    __tablename__ = "analyzed_threats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(
        String(36),
        ForeignKey("threat_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    threat_id = Column(String(64), nullable=False)   # e.g. "T-API-001"
    title = Column(String(512), nullable=False)
    stride_category = Column(String(64), nullable=False)
    risk_level = Column(String(32), nullable=False)  # Critical/High/Medium/Low
    affected_components = Column(JSON, nullable=False, default=list)
    cwe_id = Column(String(128), nullable=True)
    mitre_technique_id = Column(String(128), nullable=True)

    analysis = relationship("ThreatAnalysis", back_populates="threats")

    def __repr__(self) -> str:
        return (
            f"<AnalyzedThreat id={self.threat_id!r} risk={self.risk_level!r}"
            f" stride={self.stride_category!r}>"
        )


class AnalyzedControl(Base):
    """
    One row per security control (existing or recommended).
    """

    __tablename__ = "analyzed_controls"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(
        String(36),
        ForeignKey("threat_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    control_id = Column(String(64), nullable=False)   # e.g. "C-001"
    title = Column(String(512), nullable=False)
    control_type = Column(String(32), nullable=False, default="Preventive")
    implementation_status = Column(String(32), nullable=False, default="Recommended")
    addresses_threats = Column(JSON, nullable=False, default=list)

    analysis = relationship("ThreatAnalysis", back_populates="controls")

    def __repr__(self) -> str:
        return (
            f"<AnalyzedControl id={self.control_id!r} status={self.implementation_status!r}>"
        )
