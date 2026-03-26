"""
Project models — Database tables for project-level resource organization.

Table hierarchy:
  projects              — top-level project owned by a user
  project_documents     — tracks uploaded files and approved analyses/TCs in project RAG
"""

from __future__ import annotations

import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class ProjectDocumentType(str, enum.Enum):
    UPLOAD = "upload"
    APPROVED_ANALYSIS = "approved_analysis"
    APPROVED_TC = "approved_tc"


class Project(Base):
    """
    A project groups threat analyses, test cases, scans, and RAG documents
    into a single workspace scoped to one user.
    """

    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    owner = relationship("User", foreign_keys=[user_id])
    documents = relationship(
        "ProjectDocument",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    threat_analyses = relationship("ThreatAnalysis", back_populates="project")
    threat_reports = relationship("ThreatReportModel", back_populates="project")
    tc_reports = relationship("TCReportModel", back_populates="project")
    scans = relationship("Scan", back_populates="project")

    def __repr__(self) -> str:
        return f"<Project id={self.id} name={self.name!r}>"


class ProjectDocument(Base):
    """
    Tracks files uploaded to a project's RAG and analyses/TCs approved for
    inclusion in project-specific RAG context.
    """

    __tablename__ = "project_documents"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doc_type = Column(String(32), nullable=False)  # ProjectDocumentType values
    label = Column(String(256), nullable=False)
    filename = Column(String(512), nullable=True)   # disk path for uploads
    source_id = Column(String(36), nullable=True)   # analysis_id or tc_report_id
    ingested = Column(Boolean, default=False)
    chunk_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    project = relationship("Project", back_populates="documents")

    def __repr__(self) -> str:
        return (
            f"<ProjectDocument id={self.id} type={self.doc_type!r} "
            f"label={self.label!r}>"
        )
