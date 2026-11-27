"""EM-13-072 custom Blink audience: sparks.audience, include_ids, hide_from

Revision ID: e9f1b3d5a7c8
Revises: d2a4b6c8e0f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e9f1b3d5a7c8'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sparks", sa.Column("audience", sa.String(8), nullable=False, server_default="everyone"))
    op.add_column("sparks", sa.Column("include_ids", sa.JSON, nullable=False, server_default="[]"))
    op.add_column("sparks", sa.Column("hide_from", sa.JSON, nullable=False, server_default="[]"))
    op.execute("UPDATE sparks SET audience = 'close' WHERE close")


def downgrade() -> None:
    for c in ("hide_from", "include_ids", "audience"): op.drop_column("sparks", c)
