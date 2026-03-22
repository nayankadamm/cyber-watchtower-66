"""add_missing_columns_to_analyzed_components

Revision ID: e0000001
Revises: d0000000
Create Date: 2026-03-22

Adds description (Text) and technology (String) columns that exist in the ORM
model but were missing from the original migration.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e0000001"
down_revision: Union[str, None] = "d0000000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    existing_cols = {c["name"] for c in inspector.get_columns("analyzed_components")}

    if "description" not in existing_cols:
        op.add_column(
            "analyzed_components",
            sa.Column("description", sa.Text(), nullable=True),
        )

    if "technology" not in existing_cols:
        op.add_column(
            "analyzed_components",
            sa.Column("technology", sa.String(256), nullable=True),
        )


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_cols = {c["name"] for c in inspector.get_columns("analyzed_components")}

    if "technology" in existing_cols:
        op.drop_column("analyzed_components", "technology")

    if "description" in existing_cols:
        op.drop_column("analyzed_components", "description")
