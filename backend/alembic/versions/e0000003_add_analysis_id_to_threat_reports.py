"""add_analysis_id_to_threat_reports

Revision ID: e0000003
Revises: e0000002
Create Date: 2026-03-22

Add an analysis_id column to threat_reports so that component_wise reports
can link back to the structured threat_analyses data for rich rendering.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e0000003"
down_revision: Union[str, None] = "e0000002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("threat_reports", sa.Column("analysis_id", sa.String(), nullable=True))
    op.create_index(op.f("ix_threat_reports_analysis_id"), "threat_reports", ["analysis_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_threat_reports_analysis_id"), table_name="threat_reports")
    op.drop_column("threat_reports", "analysis_id")
