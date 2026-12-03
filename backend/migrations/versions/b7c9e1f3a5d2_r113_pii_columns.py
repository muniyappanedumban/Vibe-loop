"""R113: users' email/phone encrypted at rest + keyed blind index (pii.py). 10M-row safe: four NULLABLE columns with NO default (a catalog
change only, instant) and the two indexes built CONCURRENTLY outside the transaction (no table lock), IF NOT EXISTS. A build cut off midway
leaves an INVALID index: it is found through pg_index.indisvalid, dropped CONCURRENTLY and built again. The plain columns are untouched.

Revision ID: b7c9e1f3a5d2
Revises: a1c3e5f7b9d2   (vibeloop1 places it on the single head)
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = 'b7c9e1f3a5d2'
down_revision: Union[str, Sequence[str], None] = 'a1c3e5f7b9d2'
branch_labels = None
depends_on = None

COLS = (("email_enc", sa.Text()), ("email_bidx", sa.String(64)), ("phone_enc", sa.Text()), ("phone_bidx", sa.String(64)))
INDEXES = (("ix_users_email_bidx", "users (email_bidx)"),
           ("uq_users_phone_bidx", "users (phone_bidx) WHERE phone_bidx IS NOT NULL"))   # unique, like uq_users_phone


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        for name, typ in COLS: op.add_column("users", sa.Column(name, typ, nullable=True))
        op.create_index("ix_users_email_bidx", "users", ["email_bidx"])
        op.create_index("uq_users_phone_bidx", "users", ["phone_bidx"], unique=True)
        return
    op.execute("SET LOCAL lock_timeout = '5s'")      # waiting for users would hold up every sign-in: it gives up instead, and can be run again
    for name, typ in COLS: op.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {name} {typ.compile(bind.dialect)}")      # already there when an index below was cut off
    with op.get_context().autocommit_block():
        for name, what in INDEXES:
            if bind.exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first():
                op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            unique = "UNIQUE " if name.startswith("uq_") else ""
            op.execute(f"CREATE {unique}INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for name, _ in reversed(INDEXES): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    else:
        for name, _ in reversed(INDEXES): op.drop_index(name, table_name="users")
    if bind.dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")
    for name, _ in reversed(COLS): op.drop_column("users", name)
