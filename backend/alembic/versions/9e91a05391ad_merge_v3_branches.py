"""merge_v3_branches

Revision ID: 9e91a05391ad
Revises: 2a489693e558, a0caa8de4d2b
Create Date: 2026-01-12 11:40:48.631994

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9e91a05391ad'
down_revision: Union[str, None] = ('2a489693e558', 'a0caa8de4d2b')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
