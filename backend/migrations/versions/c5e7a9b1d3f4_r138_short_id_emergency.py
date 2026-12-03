"""R138: users.short_id (+ partial unique index), retired_short_ids, emergency_info, emergency_requests, emergency_access_log (append-only)

Revision ID: c5e7a9b1d3f4
Revises: b3d5f7a9c1e2 (R136; vibeloop1 re-points onto the single head when placing it)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c5e7a9b1d3f4"
down_revision: Union[str, Sequence[str], None] = "b3d5f7a9c1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SET LOCAL lock_timeout = '5s'")      # waiting for users would hold up every sign-in: it gives up instead, and can be run again
        op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS short_id VARCHAR(5)")
        with op.get_context().autocommit_block():      # reads all of users: outside the transaction, so nobody waits for it
            if op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = 'uq_users_short_id' AND NOT i.indisvalid").first():
                op.execute("DROP INDEX CONCURRENTLY IF EXISTS uq_users_short_id")
            op.execute("CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS uq_users_short_id ON users (short_id) WHERE short_id IS NOT NULL")
    else:
        op.add_column("users", sa.Column("short_id", sa.String(5), nullable=True))
        op.create_index("uq_users_short_id", "users", ["short_id"], unique=True, postgresql_where=sa.text("short_id IS NOT NULL"))
    op.create_table("retired_short_ids", sa.Column("short_id", sa.String(5), primary_key=True), sa.Column("user_id", sa.String(40), nullable=False),
                    sa.Column("reason", sa.String(300), nullable=False), sa.Column("at", sa.BigInteger(), nullable=False))
    op.create_table("emergency_info", sa.Column("user_id", sa.String(40), primary_key=True), sa.Column("data_enc", sa.Text(), nullable=False),
                    sa.Column("consent_version", sa.String(20), nullable=False), sa.Column("consented_at", sa.BigInteger(), nullable=False),
                    sa.Column("updated_at", sa.BigInteger(), nullable=False))
    op.create_table("emergency_requests", sa.Column("id", sa.String(40), primary_key=True), sa.Column("user_id", sa.String(40), nullable=False),
                    sa.Column("requester_id", sa.String(40), nullable=False), sa.Column("reason", sa.String(24), nullable=False),
                    sa.Column("proof_ref", sa.String(120), nullable=False), sa.Column("note", sa.String(300), nullable=False), sa.Column("status", sa.String(10), nullable=False),
                    sa.Column("approver_id", sa.String(40), nullable=True), sa.Column("decided_reason", sa.String(300), nullable=True),
                    sa.Column("requested_at", sa.BigInteger(), nullable=False), sa.Column("decided_at", sa.BigInteger(), nullable=True),
                    sa.Column("approved_until", sa.BigInteger(), nullable=True))
    op.create_index("ix_emergency_requests_status", "emergency_requests", ["status", "requested_at"])
    op.create_index("uq_emergency_requests_pending", "emergency_requests", ["user_id", "requester_id"], unique=True, postgresql_where=sa.text("status = 'pending'"))
    op.create_table("emergency_access_log", sa.Column("id", sa.String(40), primary_key=True), sa.Column("request_id", sa.String(40), nullable=False),
                    sa.Column("actor_id", sa.String(40), nullable=False), sa.Column("action", sa.String(20), nullable=False),
                    sa.Column("detail", sa.String(300), nullable=False), sa.Column("at", sa.BigInteger(), nullable=False))
    if op.get_bind().dialect.name == "postgresql":      # append-only, like audit_log (b3e5a7c9d1f2)
        op.execute("CREATE OR REPLACE FUNCTION emergency_access_log_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
                   "RAISE EXCEPTION 'emergency_access_log is append-only'; END $$;")
        op.execute("CREATE TRIGGER emergency_access_log_no_change BEFORE UPDATE OR DELETE ON emergency_access_log FOR EACH ROW EXECUTE FUNCTION emergency_access_log_append_only();")
        op.execute("CREATE TRIGGER emergency_access_log_no_truncate BEFORE TRUNCATE ON emergency_access_log FOR EACH STATEMENT EXECUTE FUNCTION emergency_access_log_append_only();")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")      # waiting for users would hold up every sign-in: it gives up instead, and can be run again
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS emergency_access_log_no_truncate ON emergency_access_log")
        op.execute("DROP TRIGGER IF EXISTS emergency_access_log_no_change ON emergency_access_log")
        op.execute("DROP FUNCTION IF EXISTS emergency_access_log_append_only()")
    op.drop_table("emergency_access_log"); op.drop_index("uq_emergency_requests_pending", table_name="emergency_requests"); op.drop_index("ix_emergency_requests_status", table_name="emergency_requests"); op.drop_table("emergency_requests")
    op.drop_table("emergency_info"); op.drop_table("retired_short_ids")
    op.drop_index("uq_users_short_id", table_name="users"); op.drop_column("users", "short_id")
