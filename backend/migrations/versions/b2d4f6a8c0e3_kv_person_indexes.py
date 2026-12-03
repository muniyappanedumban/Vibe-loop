"""Indexes on kv for rows that belong to a person or thing named inside the value (assistant chats, enquiries, collab requests, duets, codes, GIFs...):
one person's page read everybody's rows. Indexes only, built CONCURRENTLY outside the transaction (no table lock); partial, so other kv rows cost nothing.
Postgres only. An INVALID index from a cut-off build is dropped and built again (like d6f8b0c2e4a5). Same list as models.KV_BY, KV_MS and KV_PREFIX (test_kv_person_indexes.py).

Revision ID: b2d4f6a8c0e3
Revises: c7d9e1f3a5b8
"""
from typing import Sequence, Union
from alembic import op

revision: str = "b2d4f6a8c0e3"
down_revision: Union[str, Sequence[str], None] = "c7d9e1f3a5b8"
branch_labels = None
depends_on = None

BY = [("assistantConv", "user"), ("enq", "from"), ("enq", "to"), ("collab", "partner"), ("duet", "of"), ("scoped_code", "issuer"), ("gifs", "owner"), ("gifs", "media"),
      ("gifs", "shared"), ("ctool", "author"), ("ctool", "from"), ("adMeasure", "keySha"), ("leadinv", "form"), ("org_invite", "userId")]
MS = [("assistantConv", "at"), ("enq", "at"), ("premiere", "startAt")]
PREFIX = ("acadone", "badgeReq", "config_hist", "hoodevent", "hoodrsvp", "hoodrules", "intapp", "leadinv", "mediaent", "org_invite", "r78grant", "r78winner")
SAFE = r"CAST(replace(CAST(value AS TEXT), '\u', '/u') AS JSON)"      # one unreadable character anywhere in a value would fail the build, and later the saving
text = lambda f: f"({SAFE} ->> '{f}')"   # noqa: E731
ms = lambda f: f"(CASE WHEN {text(f)} ~ '^[0-9]{{1,18}}$' THEN CAST({text(f)} AS BIGINT) END)"   # noqa: E731
INDEXES = [(f"ix_kv_{n.lower()}_{f.lower()}", f"kv ({text(f)}) WHERE ns = '{n}'") for n, f in BY] + \
          [(f"ix_kv_{n.lower()}_{f.lower()}", f"kv ({ms(f)}) WHERE ns = '{n}'") for n, f in MS] + \
          [("ix_kv_plans_seats", f"kv USING gin ((CASE WHEN left(key, 6) = 'seats:' THEN CAST({SAFE} AS JSONB) END)) WHERE ns = 'plans'"),
           ("ix_kv_key_prefix", f"kv (ns, key varchar_pattern_ops) WHERE ns IN {PREFIX}")]      # keys that start with an id: the primary key can't do this unless the database sorts by bytes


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
