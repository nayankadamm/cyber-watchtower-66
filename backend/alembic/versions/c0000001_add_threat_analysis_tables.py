"""add_threat_analysis_tables

Revision ID: c0000001
Revises: b0000000
Create Date: 2025-01-01 00:00:00.000000

Creates 5 new tables for the component-wise threat analysis module:
  - threat_analyses        — parent analysis record (JSON snapshot + metadata)
  - analyzed_components    — per-component normalised rows
  - analyzed_interfaces    — inter-component interfaces
  - analyzed_threats       — all threats (cross-referencing components)
  - analyzed_controls      — security controls identified / recommended
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON, ARRAY

# revision identifiers, used by Alembic
revision = "c0000001"
down_revision = "b0000000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = inspector.get_table_names()

    # ── 1. threat_analyses ────────────────────────────────────────────────────
    if "threat_analyses" not in existing_tables:
        op.create_table(
            "threat_analyses",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("status", sa.String(20), nullable=False, default="running"),
            sa.Column("domain", sa.String(100), nullable=True),
            sa.Column("compliance", JSON, nullable=True),
            sa.Column("model", sa.String(200), nullable=True),
            sa.Column("backend", sa.String(50), nullable=True),
            sa.Column("rag_enabled", sa.Boolean(), nullable=False, default=False),
            sa.Column("architecture_text", sa.Text(), nullable=True),
            sa.Column("report_json", JSON, nullable=True),
            sa.Column("total_components", sa.Integer(), nullable=False, default=0),
            sa.Column("total_threats", sa.Integer(), nullable=False, default=0),
            sa.Column("total_design_flaws", sa.Integer(), nullable=False, default=0),
            sa.Column("job_id", sa.String(36), nullable=True),
            sa.Column("errors", JSON, nullable=True),
            sa.Column("created_at", sa.String(50), nullable=True),
            sa.Column(
                "db_created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "db_updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
                onupdate=sa.func.now(),
            ),
        )
    op.create_index(
        "ix_threat_analyses_user_id", "threat_analyses", ["user_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_threat_analyses_status", "threat_analyses", ["status"],
        if_not_exists=True,
    )

    # ── 2. analyzed_components ────────────────────────────────────────────────
    if "analyzed_components" not in existing_tables:
        op.create_table(
            "analyzed_components",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "analysis_id",
                sa.String(36),
                sa.ForeignKey("threat_analyses.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("comp_type", sa.String(50), nullable=True),
            sa.Column("trust_zone", sa.String(100), nullable=True),
            sa.Column("data_classification", sa.String(50), nullable=True),
            sa.Column("threat_count", sa.Integer(), nullable=False, default=0),
            sa.Column("flaw_count", sa.Integer(), nullable=False, default=0),
            sa.Column("control_count", sa.Integer(), nullable=False, default=0),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    op.create_index(
        "ix_analyzed_components_analysis_id", "analyzed_components", ["analysis_id"],
        if_not_exists=True,
    )

    # ── 3. analyzed_interfaces ────────────────────────────────────────────────
    if "analyzed_interfaces" not in existing_tables:
        op.create_table(
            "analyzed_interfaces",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "analysis_id",
                sa.String(36),
                sa.ForeignKey("threat_analyses.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("source_component", sa.String(200), nullable=False),
            sa.Column("target_component", sa.String(200), nullable=False),
            sa.Column("protocol", sa.String(100), nullable=True),
            sa.Column("encryption", sa.Boolean(), nullable=False, default=False),
            sa.Column("trust_boundary_crossed", sa.Boolean(), nullable=False, default=False),
            sa.Column("threat_count", sa.Integer(), nullable=False, default=0),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    op.create_index(
        "ix_analyzed_interfaces_analysis_id", "analyzed_interfaces", ["analysis_id"],
        if_not_exists=True,
    )

    # ── 4. analyzed_threats ───────────────────────────────────────────────────
    if "analyzed_threats" not in existing_tables:
        op.create_table(
            "analyzed_threats",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "analysis_id",
                sa.String(36),
                sa.ForeignKey("threat_analyses.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("threat_id", sa.String(100), nullable=False),
            sa.Column("title", sa.String(500), nullable=False),
            sa.Column("stride_category", sa.String(50), nullable=True),
            sa.Column("risk_level", sa.String(20), nullable=True),
            sa.Column("affected_components", JSON, nullable=True),
            sa.Column("cwe_id", sa.String(20), nullable=True),
            sa.Column("mitre_technique_id", sa.String(20), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    op.create_index(
        "ix_analyzed_threats_analysis_id", "analyzed_threats", ["analysis_id"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_analyzed_threats_risk_level", "analyzed_threats", ["risk_level"],
        if_not_exists=True,
    )
    op.create_index(
        "ix_analyzed_threats_stride", "analyzed_threats", ["stride_category"],
        if_not_exists=True,
    )

    # ── 5. analyzed_controls ──────────────────────────────────────────────────
    if "analyzed_controls" not in existing_tables:
        op.create_table(
            "analyzed_controls",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "analysis_id",
                sa.String(36),
                sa.ForeignKey("threat_analyses.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("control_id", sa.String(100), nullable=False),
            sa.Column("title", sa.String(500), nullable=False),
            sa.Column("control_type", sa.String(50), nullable=True),
            sa.Column("implementation_status", sa.String(50), nullable=True),
            sa.Column("addresses_threats", JSON, nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
    op.create_index(
        "ix_analyzed_controls_analysis_id", "analyzed_controls", ["analysis_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("analyzed_controls")
    op.drop_table("analyzed_threats")
    op.drop_table("analyzed_interfaces")
    op.drop_table("analyzed_components")
    op.drop_table("threat_analyses")
