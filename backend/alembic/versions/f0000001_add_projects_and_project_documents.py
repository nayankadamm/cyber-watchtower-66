"""add_projects_and_project_documents

Revision ID: f0000001
Revises: e0000003
Create Date: 2026-03-25

Create the projects and project_documents tables, and add project_id
(nullable FK) and approved columns to threat_analyses, threat_reports,
tc_reports, and scans.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f0000001"
down_revision: Union[str, None] = "e0000003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -- new tables --------------------------------------------------------
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "project_documents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("doc_type", sa.String(32), nullable=False),
        sa.Column("label", sa.String(256), nullable=False),
        sa.Column("filename", sa.String(512), nullable=True),
        sa.Column("source_id", sa.String(36), nullable=True),
        sa.Column("ingested", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("chunk_count", sa.Integer(), server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # -- add project_id + approved to existing tables ----------------------
    # threat_analyses
    op.add_column("threat_analyses", sa.Column("project_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_threat_analyses_project_id", "threat_analyses", "projects",
        ["project_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_threat_analyses_project_id", "threat_analyses", ["project_id"])
    op.add_column("threat_analyses", sa.Column("approved", sa.Boolean(), server_default=sa.text("false")))

    # threat_reports
    op.add_column("threat_reports", sa.Column("project_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_threat_reports_project_id", "threat_reports", "projects",
        ["project_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_threat_reports_project_id", "threat_reports", ["project_id"])
    op.add_column("threat_reports", sa.Column("approved", sa.Boolean(), server_default=sa.text("false")))

    # tc_reports
    op.add_column("tc_reports", sa.Column("project_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_tc_reports_project_id", "tc_reports", "projects",
        ["project_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_tc_reports_project_id", "tc_reports", ["project_id"])
    op.add_column("tc_reports", sa.Column("approved", sa.Boolean(), server_default=sa.text("false")))

    # scans
    op.add_column("scans", sa.Column("project_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_scans_project_id", "scans", "projects",
        ["project_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_scans_project_id", "scans", ["project_id"])


def downgrade() -> None:
    # scans
    op.drop_index("ix_scans_project_id", table_name="scans")
    op.drop_constraint("fk_scans_project_id", "scans", type_="foreignkey")
    op.drop_column("scans", "project_id")

    # tc_reports
    op.drop_column("tc_reports", "approved")
    op.drop_index("ix_tc_reports_project_id", table_name="tc_reports")
    op.drop_constraint("fk_tc_reports_project_id", "tc_reports", type_="foreignkey")
    op.drop_column("tc_reports", "project_id")

    # threat_reports
    op.drop_column("threat_reports", "approved")
    op.drop_index("ix_threat_reports_project_id", table_name="threat_reports")
    op.drop_constraint("fk_threat_reports_project_id", "threat_reports", type_="foreignkey")
    op.drop_column("threat_reports", "project_id")

    # threat_analyses
    op.drop_column("threat_analyses", "approved")
    op.drop_index("ix_threat_analyses_project_id", table_name="threat_analyses")
    op.drop_constraint("fk_threat_analyses_project_id", "threat_analyses", type_="foreignkey")
    op.drop_column("threat_analyses", "project_id")

    # tables
    op.drop_table("project_documents")
    op.drop_table("projects")
