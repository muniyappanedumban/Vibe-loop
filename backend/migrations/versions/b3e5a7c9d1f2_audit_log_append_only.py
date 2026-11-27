"""ENT-01 audit_log append-only (DB triggers refuse UPDATE / DELETE / TRUNCATE)

Revision ID: b3e5a7c9d1f2
Revises: a2d4f6b8c0e1
"""
from typing import Sequence, Union
from alembic import op

revision: str = 'b3e5a7c9d1f2'
down_revision: Union[str, Sequence[str], None] = 'a2d4f6b8c0e1'
branch_labels = None
depends_on = None


SQL = [  # same statements as app.models.AUDIT_LOCK_SQL (kept inline so the migration never changes)
    "CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'audit_log is append-only'; END $$",
    "DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log",
    "CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()",
    "DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log",
    "CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log FOR EACH STATEMENT EXECUTE FUNCTION audit_log_append_only()",
]


def upgrade() -> None:
    for sql in SQL: op.execute(sql)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log")
    op.execute("DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log")
    op.execute("DROP FUNCTION IF EXISTS audit_log_append_only()")
