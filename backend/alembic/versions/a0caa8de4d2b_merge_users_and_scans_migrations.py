"""merge_users_and_scans_migrations

Revision ID: a0caa8de4d2b
Revises: 000_create_users, a3950a0caff1
Create Date: 2025-11-27 03:24:44.939780

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a0caa8de4d2b'
down_revision: Union[str, Sequence[str], None] = ('a3950a0caff1', '76746df905f2')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
