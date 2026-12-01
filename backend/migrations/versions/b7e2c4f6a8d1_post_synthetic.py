"""posts.synthetic: AI-made label on posts (ONE LIST 1507, owner R38, approved by vibeloop1). No backfill.

RE-POINT: vibeloop1 re-points it at integration so the chain stays one line (e9f1 → a1d3 → a1c3 → this).
Revision ID: b7e2c4f6a8d1
Revises: a1c3e5a7c9e2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b7e2c4f6a8d1"
down_revision: Union[str, Sequence[str], None] = "a1c3e5a7c9e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("posts", sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("posts", "synthetic")
