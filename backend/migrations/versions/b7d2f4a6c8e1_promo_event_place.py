"""Where a promotion was shown and on what, for the report by place (two empty columns, nothing existing changes).

Revision ID: b7d2f4a6c8e1
Revises: a31da1cbca06
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b7d2f4a6c8e1"
down_revision: Union[str, Sequence[str], None] = "a31da1cbca06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("promotion_events", sa.Column("place", sa.String(16), nullable=True))
    op.add_column("promotion_events", sa.Column("platform", sa.String(16), nullable=True))


def downgrade() -> None:
    op.drop_column("promotion_events", "platform")
    op.drop_column("promotion_events", "place")
