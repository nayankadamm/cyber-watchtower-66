"""add_threat_reports_and_tc_reports_tables

Revision ID: 4c38cda03a1c
Revises: b0000000
Create Date: 2026-03-22 06:20:56.313183

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '4c38cda03a1c'
down_revision: Union[str, None] = 'b0000000'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = inspector.get_table_names()

    # ── tc_reports ────────────────────────────────────────────────────────────
    if 'tc_reports' not in existing_tables:
        op.create_table('tc_reports',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('source_label', sa.String(), nullable=False),
            sa.Column('model', sa.String(), nullable=False),
            sa.Column('service', sa.String(), nullable=False),
            sa.Column('timestamp', sa.String(), nullable=False),
            sa.Column('total_tests', sa.Integer(), nullable=False),
            sa.Column('by_risk', sa.JSON(), nullable=False),
            sa.Column('coverage', sa.JSON(), nullable=False),
            sa.Column('test_cases', sa.JSON(), nullable=False),
            sa.Column('summary', sa.JSON(), nullable=True),
            sa.Column('meta', sa.JSON(), nullable=True),
            sa.Column('content', sa.Text(), nullable=False),
            sa.Column('job_id', sa.String(), nullable=True),
            sa.Column('status', sa.String(), nullable=False),
            sa.Column('error', sa.Text(), nullable=True),
            sa.Column('raw_output', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
        )
    op.create_index(op.f('ix_tc_reports_id'), 'tc_reports', ['id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_tc_reports_job_id'), 'tc_reports', ['job_id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_tc_reports_user_id'), 'tc_reports', ['user_id'], unique=False, if_not_exists=True)

    # ── threat_reports ────────────────────────────────────────────────────────
    if 'threat_reports' not in existing_tables:
        op.create_table('threat_reports',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('filename', sa.String(), nullable=False),
            sa.Column('framework', sa.String(), nullable=False),
            sa.Column('framework_label', sa.String(), nullable=False),
            sa.Column('analysis_mode', sa.String(), nullable=False),
            sa.Column('domain', sa.String(), nullable=True),
            sa.Column('compliance', sa.JSON(), nullable=False),
            sa.Column('model', sa.String(), nullable=False),
            sa.Column('service', sa.String(), nullable=False),
            sa.Column('timestamp', sa.String(), nullable=False),
            sa.Column('content', sa.Text(), nullable=False),
            sa.Column('job_id', sa.String(), nullable=True),
            sa.Column('status', sa.String(), nullable=False),
            sa.Column('error', sa.Text(), nullable=True),
            sa.Column('source_architecture', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
        )
    op.create_index(op.f('ix_threat_reports_id'), 'threat_reports', ['id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_threat_reports_job_id'), 'threat_reports', ['job_id'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_threat_reports_user_id'), 'threat_reports', ['user_id'], unique=False, if_not_exists=True)

    # ── sqlmap_results constraint / index fixup ───────────────────────────────
    existing_indexes = {idx['name'] for idx in inspector.get_indexes('sqlmap_results')}
    existing_unique = {c['name'] for c in inspector.get_unique_constraints('sqlmap_results')}
    if 'sqlmap_results_scan_id_key' in existing_unique:
        op.drop_constraint('sqlmap_results_scan_id_key', 'sqlmap_results', type_='unique')
    if 'ix_sqlmap_results_scan_id' in existing_indexes:
        op.drop_index('ix_sqlmap_results_scan_id', table_name='sqlmap_results')
    op.create_index(op.f('ix_sqlmap_results_scan_id'), 'sqlmap_results', ['scan_id'], unique=True, if_not_exists=True)

    # ── users column fixup ────────────────────────────────────────────────────
    users_columns = {col['name'] for col in inspector.get_columns('users')}
    op.alter_column('users', 'created_at',
                    existing_type=postgresql.TIMESTAMP(timezone=True),
                    nullable=True,
                    existing_server_default=sa.text('now()'))
    if 'is_active' in users_columns:
        op.drop_column('users', 'is_active')


def downgrade() -> None:
    op.add_column('users', sa.Column('is_active', sa.BOOLEAN(), server_default=sa.text('true'), autoincrement=False, nullable=False))
    op.alter_column('users', 'created_at',
                    existing_type=postgresql.TIMESTAMP(timezone=True),
                    nullable=False,
                    existing_server_default=sa.text('now()'))
    op.drop_index(op.f('ix_sqlmap_results_scan_id'), table_name='sqlmap_results')
    op.create_index('ix_sqlmap_results_scan_id', 'sqlmap_results', ['scan_id'], unique=False)
    op.create_unique_constraint('sqlmap_results_scan_id_key', 'sqlmap_results', ['scan_id'])
    op.drop_index(op.f('ix_threat_reports_user_id'), table_name='threat_reports')
    op.drop_index(op.f('ix_threat_reports_job_id'), table_name='threat_reports')
    op.drop_index(op.f('ix_threat_reports_id'), table_name='threat_reports')
    op.drop_table('threat_reports')
    op.drop_index(op.f('ix_tc_reports_user_id'), table_name='tc_reports')
    op.drop_index(op.f('ix_tc_reports_job_id'), table_name='tc_reports')
    op.drop_index(op.f('ix_tc_reports_id'), table_name='tc_reports')
    op.drop_table('tc_reports')
