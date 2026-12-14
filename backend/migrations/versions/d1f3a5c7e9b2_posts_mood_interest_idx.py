"""scale (vl9 12 Dec): Mood / Interests feeds read posts by lower(mood|interest) newest first: ix_posts_mood_at, ix_posts_interest_at.
Without them a rare tag walked ix_posts_at over every post (200k posts: 792 ms -> 0.15 ms).

Revision ID: d1f3a5c7e9b2
Revises: a9c1e3f5b7d2
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "d1f3a5c7e9b2"
down_revision: Union[str, Sequence[str], None] = "a9c1e3f5b7d2"
branch_labels = None
depends_on = None

IDX = (("ix_posts_mood_at", "lower(mood)"), ("ix_posts_interest_at", "lower(interest)"))


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        have = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("posts")}
        for name, expr in IDX:
            if name not in have: op.create_index(name, "posts", [sa.text(expr), "at"])
        return
    with op.get_context().autocommit_block():   # posts is large: build without blocking writes; a cut-off build is dropped and built again
        for name, expr in IDX:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON posts ({expr}, at)")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for name, _ in IDX: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    else:
        for name, _ in IDX: op.drop_index(name, table_name="posts")
