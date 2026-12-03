"""chat_messages.meta: forwarded count and earlier texts (P02/P18). Nullable, no backfill; the small partial index (erasure) is built CONCURRENTLY.
Run it BEFORE the new code starts. To go back: the old code first, then the downgrade, which deletes the stored earlier texts.

Revision ID: e7a9c1d3f5b6
Revises: d6f8b0c2e4a5
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e7a9c1d3f5b6"
down_revision: Union[str, Sequence[str], None] = "d6f8b0c2e4a5"
branch_labels = None
depends_on = None
IX = "ix_chat_messages_meta_sender"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": op.add_column("chat_messages", sa.Column("meta", sa.JSON(), nullable=True)); return
    op.execute("SET LOCAL lock_timeout = '5s'")      # a waiting ALTER would hold up every chat: it gives up instead, and can be run again. LOCAL ends with the commit below
    op.execute("ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS meta JSON")
    with op.get_context().autocommit_block():
        bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (IX,)).first()
        if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {IX}")
        op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {IX} ON chat_messages (sender) WHERE meta IS NOT NULL")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block(): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {IX}")
        op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_column("chat_messages", "meta")
