"""add sqlmap results table

Revision ID: a3950a0caff1
Revises: d2b469276391
Create Date: 2025-11-25 15:58:58.115183

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a3950a0caff1'
down_revision: Union[str, None] = 'd2b469276391'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create sqlmap_results table
    op.create_table(
        'sqlmap_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('scan_id', sa.Integer(), nullable=False),
        sa.Column('target_url', sa.String(), nullable=False),
        sa.Column('vulnerable', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('database_type', sa.String(length=100), nullable=True),
        sa.Column('database_version', sa.String(length=100), nullable=True),
        sa.Column('total_injection_points', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('injection_points', sa.JSON(), nullable=True),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('scanner_version', sa.String(length=50), nullable=True),
        sa.Column('raw_output', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['scan_id'], ['scans.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('scan_id')
    )
    op.create_index(op.f('ix_sqlmap_results_id'), 'sqlmap_results', ['id'], unique=False)
    op.create_index(op.f('ix_sqlmap_results_scan_id'), 'sqlmap_results', ['scan_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_sqlmap_results_scan_id'), table_name='sqlmap_results')
    op.drop_index(op.f('ix_sqlmap_results_id'), table_name='sqlmap_results')
    op.drop_table('sqlmap_results')
