"""fix_varchar_length_analyzed_threats_columns

Revision ID: e0000002
Revises: e0000001
Create Date: 2026-03-22

The LLM returns verbose strings like 'CWE-319 (Improper Input Validation)'
and 'InformationDisclosure' (21 chars) that exceed the original VARCHAR sizes.
Widen stride_category, risk_level, cwe_id, and mitre_technique_id.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e0000002"
down_revision: Union[str, None] = "e0000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("analyzed_threats", "stride_category", type_=sa.String(64), existing_nullable=True)
    op.alter_column("analyzed_threats", "risk_level",      type_=sa.String(32),  existing_nullable=True)
    op.alter_column("analyzed_threats", "cwe_id",          type_=sa.String(128), existing_nullable=True)
    op.alter_column("analyzed_threats", "mitre_technique_id", type_=sa.String(128), existing_nullable=True)


def downgrade() -> None:
    op.alter_column("analyzed_threats", "stride_category",    type_=sa.String(20), existing_nullable=True)
    op.alter_column("analyzed_threats", "risk_level",         type_=sa.String(20), existing_nullable=True)
    op.alter_column("analyzed_threats", "cwe_id",             type_=sa.String(32), existing_nullable=True)
    op.alter_column("analyzed_threats", "mitre_technique_id", type_=sa.String(16), existing_nullable=True)
