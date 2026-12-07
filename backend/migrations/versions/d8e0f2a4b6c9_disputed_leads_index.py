"""Staff list of disputed leads: the reason in its own (empty) column, and a small partial index built CONCURRENTLY so lead forms keep taking answers. No data changes.

Revision ID: d8e0f2a4b6c9
Revises: c7d9e1f3a5b8
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d8e0f2a4b6c9"
down_revision: Union[str, Sequence[str], None] = "c7d9e1f3a5b8"
branch_labels = None
depends_on = None
IX = "ix_lead_responses_disputed"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.execute("ALTER TABLE lead_responses ADD COLUMN IF NOT EXISTS dispute TEXT")      # IF NOT EXISTS: the index build below may be cut off and run again
    with op.get_context().autocommit_block():
        bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (IX,)).first()
        if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {IX}")      # a build that was cut off
        op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {IX} ON lead_responses (at, id) WHERE status = 'disputed'")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block(): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {IX}")
    op.execute("ALTER TABLE lead_responses DROP COLUMN IF EXISTS dispute")
