"""chat_messages by who sent them: the spam check asks for a person's messages of the last hour and day each time they write to somebody new, and their storage page and
yearly look back ask for all of them. Without it each reads every message of everybody in that time. No data changes. Built CONCURRENTLY, so nobody waits; safe to run again.

Revision ID: d5f7a9b1c3e6
Revises: a7d3f1b9c5e2
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d5f7a9b1c3e6"
down_revision: Union[str, Sequence[str], None] = "a7d3f1b9c5e2"
branch_labels = None
depends_on = None

INDEXES = [("ix_chat_messages_sender_at", "chat_messages (sender, at)")]      # the same as in models.py


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name, what in INDEXES:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name, _ in reversed(INDEXES): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
