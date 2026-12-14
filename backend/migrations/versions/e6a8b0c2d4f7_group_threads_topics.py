"""R164 group threads and topics: chat_messages.thread_root and chat_messages.topic, both nullable with no default (no table rewrite, no backfill),
and two partial indexes built CONCURRENTLY (a build that was cut off is dropped and built again, so this is safe to run again).
The column adds wait at most 5 s for their lock, so a busy chat_messages never queues everybody behind this.

Revision ID: e6a8b0c2d4f7
Revises: d5f7a9b1c3e6
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "e6a8b0c2d4f7"
down_revision: Union[str, Sequence[str], None] = "d5f7a9b1c3e6"
branch_labels = None
depends_on = None

INDEXES = [      # the same as in models.py
    ("ix_chat_messages_thread", "chat_messages (conv_id, thread_root, at) WHERE thread_root IS NOT NULL"),
    ("ix_chat_messages_topic", "chat_messages (conv_id, topic, at) WHERE topic IS NOT NULL"),
]


def upgrade() -> None:
    pg = op.get_bind().dialect.name == "postgresql"
    if pg: op.execute("SET LOCAL lock_timeout = '5s'")
    have = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("chat_messages")}
    if "thread_root" not in have: op.add_column("chat_messages", sa.Column("thread_root", sa.String(40), nullable=True))
    if "topic" not in have: op.add_column("chat_messages", sa.Column("topic", sa.String(24), nullable=True))
    if not pg: return
    with op.get_context().autocommit_block():
        for name, what in INDEXES:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for name, _ in reversed(INDEXES): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
        op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_column("chat_messages", "topic"); op.drop_column("chat_messages", "thread_root")
