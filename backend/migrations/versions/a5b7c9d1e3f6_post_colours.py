"""G16: post_colours, the main colour of a photo post, for finding posts by colour (agreed by vibeloop1, 3 Dec). Empty at first; the job fills it.

The foreign key takes a short lock on posts: run it at a quiet time, with no long transaction open. It gives up after 5 s and can be run again.

Revision ID: a5b7c9d1e3f6
Revises: e7a9c1d3f5b6 (vibeloop1: f4a6b8c0d2e5 when placing it)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a5b7c9d1e3f6"
down_revision: Union[str, Sequence[str], None] = "e7a9c1d3f5b6"
branch_labels = None
depends_on = None

def _wait() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")

def upgrade() -> None:
    _wait()
    op.create_table("post_colours", sa.Column("post_id", sa.String(40), sa.ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("colour", sa.String(8), nullable=True), sa.Column("pending", sa.Boolean(), nullable=False, server_default=sa.text("true")),
                    sa.Column("at", sa.BigInteger(), nullable=False))
    op.create_index("ix_post_colours_colour_at", "post_colours", ["colour", "at"])
    op.create_index("ix_post_colours_pending", "post_colours", ["at"], postgresql_where=sa.text("pending"))

def downgrade() -> None:
    _wait(); op.drop_table("post_colours")
