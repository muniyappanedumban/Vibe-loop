"""Blink audience: sparks.include_ids, sparks.hide_from (both nullable; no data job)

RE-POINT: the final parent is the release head at the final merge (vibeloop1, 30 Nov).
Revision ID: e9f1b3d5a7c8
Revises: d4f6a8c0e2b5
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e9f1b3d5a7c8"
down_revision: Union[str, Sequence[str], None] = "d4f6a8c0e2b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sparks", sa.Column("include_ids", sa.JSON(), nullable=True))
    op.add_column("sparks", sa.Column("hide_from", sa.JSON(), nullable=True))


def downgrade() -> None:
    # The choice is lost with the columns. A Blink for some must not become one for everybody by that: it ends.
    op.execute("UPDATE sparks SET expires_at = 1 WHERE include_ids IS NOT NULL OR hide_from IS NOT NULL")
    op.drop_column("sparks", "hide_from")
    op.drop_column("sparks", "include_ids")
