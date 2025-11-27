"""add sqlmap results table

Revision ID: a3950a0caff1
Revises: 76746df905f2
Create Date: 2025-11-25 15:58:58.115183

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a3950a0caff1'
down_revision: Union[str, None] = '76746df905f2'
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
        sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['scan_id'], ['scans.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('scan_id')
    )
    op.create_index(op.f('ix_sqlmap_results_id'), 'sqlmap_results', ['id'], unique=False)
    op.create_index(op.f('ix_sqlmap_results_scan_id'), 'sqlmap_results', ['scan_id'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_sqlmap_results_scan_id'), table_name='sqlmap_results')
    op.drop_index(op.f('ix_sqlmap_results_id'), table_name='sqlmap_results')
    op.drop_table('sqlmap_results')
    op.alter_column('sqlmap_results', 'created_at',
               existing_type=postgresql.TIMESTAMP(timezone=True),
               nullable=True,
               existing_server_default=sa.text('now()'))
    op.alter_column('sqlmap_results', 'database_type',
               existing_type=sa.String(length=100),
               type_=sa.VARCHAR(length=50),
               existing_nullable=True)
    op.drop_column('sqlmap_results', 'raw_output')
    op.drop_column('sqlmap_results', 'scanner_version')
    op.drop_column('sqlmap_results', 'duration_seconds')
    op.drop_column('sqlmap_results', 'injection_points')
    op.drop_column('sqlmap_results', 'total_injection_points')
    op.drop_column('sqlmap_results', 'vulnerable')
    op.drop_column('sqlmap_results', 'target_url')
    # ### end Alembic commands ###
