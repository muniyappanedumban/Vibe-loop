"""L1151 Language Pulse: posts.lang (nullable, set at create time from the text's script) + ix_posts_lang_at (lang, at).
No backfill: older posts simply have no language and do not show in Language Pulse.

Revision ID: b9d1f3a5c7e2
Revises: a8c0e2f4b6d9
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "b9d1f3a5c7e2"
down_revision: Union[str, Sequence[str], None] = "a8c0e2f4b6d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pg = op.get_bind().dialect.name == "postgresql"
    if pg: op.execute("SET LOCAL lock_timeout = '5s'")   # a nullable column with no default is a catalog-only change
    if "lang" not in {c["name"] for c in sa.inspect(op.get_bind()).get_columns("posts")}: op.add_column("posts", sa.Column("lang", sa.String(8), nullable=True))
    if not pg:
        if "ix_posts_lang_at" not in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("posts")}: op.create_index("ix_posts_lang_at", "posts", ["lang", "at"])
        return
    with op.get_context().autocommit_block():   # posts is large: build without blocking writes; a cut-off build is dropped and built again
        bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", ("ix_posts_lang_at",)).first()
        if bad: op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_posts_lang_at")
        op.execute("CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_posts_lang_at ON posts (lang, at)")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block(): op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_posts_lang_at")
    else: op.drop_index("ix_posts_lang_at", table_name="posts")
    op.drop_column("posts", "lang")
