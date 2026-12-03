"""R135 §3 Studio: indexes for a person's jobs and for the queue, needed before features.studioJobs goes ON. Indexes only, built CONCURRENTLY
outside the transaction (no table lock); partial, so other kv rows cost nothing. Postgres only. An INVALID index from a cut-off build is
dropped and built again (like d5e7a9c1b3f4).

Revision ID: d6f8b0c2e4a5
Revises: c5e7a9b1d3f4
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d6f8b0c2e4a5"
down_revision: Union[str, Sequence[str], None] = "c5e7a9b1d3f4"
branch_labels = None
depends_on = None

INDEXES = [
    ("ix_kv_studiojob_owner", "kv ((value ->> 'owner')) WHERE ns = 'studiojob'"),       # my jobs, the daily limit, erasure
    ("ix_kv_studiojob_status", "kv ((value ->> 'status')) WHERE ns = 'studiojob'"),     # the worker: queued and running
]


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
