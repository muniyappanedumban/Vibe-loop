"""#97 Glow Live: live_events gets room/status/audience/start/end/peak; live_comments

Revision ID: f5d7e9a1b3c6
Revises: e3b5c7d9f1a4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f5d7e9a1b3c6'
down_revision: Union[str, Sequence[str], None] = 'e3b5c7d9f1a4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("live_events", sa.Column("room", sa.String(60), nullable=True))
    op.add_column("live_events", sa.Column("status", sa.String(10), nullable=False, server_default="scheduled"))
    op.add_column("live_events", sa.Column("audience", sa.String(10), nullable=False, server_default="everyone"))
    op.add_column("live_events", sa.Column("started_at", sa.BigInteger, nullable=True))
    op.add_column("live_events", sa.Column("ended_at", sa.BigInteger, nullable=True))
    op.add_column("live_events", sa.Column("peak_viewers", sa.Integer, nullable=False, server_default="0"))
    op.create_index("ix_live_events_status", "live_events", ["status"])
    op.create_table("live_comments",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("live_id", sa.String(40), sa.ForeignKey("live_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text, nullable=False), sa.Column("at", sa.BigInteger, nullable=False))
    op.create_index("ix_live_comments_live_at", "live_comments", ["live_id", "at"])


def downgrade() -> None:
    op.drop_index("ix_live_comments_live_at", table_name="live_comments"); op.drop_table("live_comments")
    op.drop_index("ix_live_events_status", table_name="live_events")
    for c in ("peak_viewers", "ended_at", "started_at", "audience", "status", "room"): op.drop_column("live_events", c)
