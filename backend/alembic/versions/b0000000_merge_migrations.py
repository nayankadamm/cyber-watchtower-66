"""merge migrations

Revision ID: b0000000
Revises: 76746df905f2, a3950a0caff1
Create Date: 2026-02-05 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b0000000'
down_revision: Union[str, Sequence[str], None] = ('76746df905f2', 'a3950a0caff1')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
