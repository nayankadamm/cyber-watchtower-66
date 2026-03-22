"""merge_threat_reports_and_threat_analysis_heads

Revision ID: d0000000
Revises: 4c38cda03a1c, c0000001
Create Date: 2026-03-22 00:00:00.000000

Merges the two heads that both branched from b0000000:
  - 4c38cda03a1c  (add_threat_reports_and_tc_reports_tables)
  - c0000001      (add_threat_analysis_tables)
"""
from typing import Sequence, Union

revision: str = "d0000000"
down_revision: Union[str, Sequence[str], None] = ("4c38cda03a1c", "c0000001")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
