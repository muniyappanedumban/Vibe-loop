"""Blink audience: sparks.include_ids, sparks.hide_from (both nullable; no data job)

RE-POINT: the final parent is b7e1c9a4f2d6 (vibeloop1, 30 Nov).
Revision ID: e9f1b3d5a7c8
Revises: c8e0a2b4d6f9
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e9f1b3d5a7c8"
down_revision: Union[str, Sequence[str], None] = "c8e0a2b4d6f9"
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
