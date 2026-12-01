"""R44: convs.module + pair_key (unique 1:1 pair, deduped first), convs.visibility/category (public groups), group_bans,
posts.likes_off/comments_off, game_sessions. Everything defaults to today's behaviour (private groups, likes/comments on).
Downgrade: chats and messages stay; group bans, game sessions, per-Drop likes/comments off and the chat badge/pair key are dropped.

Revision ID: a44r44c0d1e2
Revises: f4a6c8e0b2d3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a44r44c0d1e2'
down_revision: Union[str, Sequence[str], None] = 'f4a6c8e0b2d3'
branch_labels = None
depends_on = None


def pair_key(members) -> str | None:
    m = sorted({str(x) for x in (members or [])})
    return "|".join(m) if len(m) == 2 else None


def dedupe(bind) -> int:
    """Before the unique index: of several 1:1 chats for the same two people only the OLDEST gets the pair key; the others keep all their
    messages and stay readable, they just aren't 'the' chat for that pair any more. Nothing is deleted."""
    import json
    rows = bind.execute(sa.text('SELECT id, members, "group", at FROM convs ORDER BY at, id')).all()
    seen, n = set(), 0
    for cid, members, group, _at in rows:
        if group: continue
        if isinstance(members, str): members = json.loads(members)
        k = pair_key(members)
        if not k or k in seen: n += k in seen; continue
        seen.add(k); bind.execute(sa.text("UPDATE convs SET pair_key = :k WHERE id = :i"), {"k": k, "i": cid})
    return n


def upgrade() -> None:
    op.add_column("convs", sa.Column("module", sa.String(8), nullable=False, server_default="hush"))
    op.add_column("convs", sa.Column("pair_key", sa.String(90), nullable=True))
    op.add_column("convs", sa.Column("visibility", sa.String(10), nullable=False, server_default="private"))
    op.add_column("convs", sa.Column("category", sa.String(30), nullable=True))
    dedupe(op.get_bind())
    op.create_index("uq_convs_pair_key", "convs", ["pair_key"], unique=True)
    op.create_index("ix_convs_public_groups", "convs", ["visibility", "category"])
    op.add_column("posts", sa.Column("likes_off", sa.Boolean, nullable=False, server_default=sa.false()))
    op.add_column("posts", sa.Column("comments_off", sa.Boolean, nullable=False, server_default=sa.false()))
    op.create_table(
        "group_bans",
        sa.Column("conv_id", sa.String(40), primary_key=True),
        sa.Column("user_id", sa.String(40), primary_key=True),
        sa.Column("by", sa.String(40), nullable=False),
        sa.Column("reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "game_sessions",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("conv_id", sa.String(40), nullable=False, index=True),
        sa.Column("game", sa.String(30), nullable=False),
        sa.Column("players", sa.JSON, nullable=False),
        sa.Column("state", sa.JSON, nullable=False),
        sa.Column("turn", sa.String(40), nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="open"),
        sa.Column("created_by", sa.String(40), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False),
        sa.Column("expires_at", sa.BigInteger, nullable=False, index=True),
    )


def downgrade() -> None:
    op.drop_table("game_sessions")
    op.drop_table("group_bans")
    op.drop_column("posts", "comments_off")
    op.drop_column("posts", "likes_off")
    op.drop_index("ix_convs_public_groups", table_name="convs")
    op.drop_index("uq_convs_pair_key", table_name="convs")
    op.drop_column("convs", "category")
    op.drop_column("convs", "visibility")
    op.drop_column("convs", "pair_key")
    op.drop_column("convs", "module")
