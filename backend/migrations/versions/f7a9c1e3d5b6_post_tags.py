"""R104 (vibeloop2; approved by vibeloop1): post_tags (tag, post_id) for hashtag suggestions and tag search, filled from posts.tags in
id-ordered batches, each its own transaction; resumable (insert-ignore: a re-run adds only what is missing). Downgrade drops the table.

Revision ID: f7a9c1e3d5b6
Revises: e6f8b0d2c4a5
"""
import json
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f7a9c1e3d5b6'
down_revision: Union[str, Sequence[str], None] = 'e6f8b0d2c4a5'
branch_labels = None
depends_on = None
BATCH = 5000


def _norm(t):
    s = str(t or "").replace("\x00", "").strip().lstrip("#").lower()[:40]      # a JSON column keeps a zero character, a text column refuses it
    return s if s and not s.startswith("@") else None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")      # the foreign key locks posts: it gives up instead of holding up every post, and can be run again
    op.create_table("post_tags",
        sa.Column("tag", sa.String(40), nullable=False),
        sa.Column("post_id", sa.String(40), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.String(40), nullable=False),
        sa.Column("at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("tag", "post_id"), if_not_exists=True)      # already there when the filling below was cut off
    op.create_index("ix_post_tags_tag_at", "post_tags", ["tag", "at"], if_not_exists=True)
    op.create_index("ix_post_tags_post", "post_tags", ["post_id"], if_not_exists=True)
    bind = op.get_bind(); pg = bind.dialect.name == "postgresql"
    ins = ("INSERT INTO post_tags (tag, post_id, author_id, at) VALUES (:tag, :post_id, :author_id, :at) ON CONFLICT DO NOTHING" if pg
           else "INSERT OR IGNORE INTO post_tags (tag, post_id, author_id, at) VALUES (:tag, :post_id, :author_id, :at)")
    with op.get_context().autocommit_block():
        after = ""
        while True:
            rows = bind.execute(sa.text("SELECT id, author_id, at, tags FROM posts WHERE id > :a ORDER BY id LIMIT :n"), {"a": after, "n": BATCH}).fetchall()
            if not rows: break
            out = []
            for pid, author, at, tags in rows:
                try: tags = json.loads(tags) if isinstance(tags, str) else tags
                except ValueError: tags = []
                tags = tags if isinstance(tags, list) else []          # null, a dict or a bare string is no list of tags (vibeloop5)
                for t in dict.fromkeys(x for x in (_norm(y) for y in tags if isinstance(y, str)) if x):
                    out.append({"tag": t, "post_id": pid, "author_id": author, "at": at or 0})
            if out: bind.execute(sa.text(ins), out)
            after = rows[-1][0]
    if pg:
        op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN CREATE INDEX IF NOT EXISTS ix_post_tags_tag_trgm ON post_tags USING gin (tag gin_trgm_ops); END IF; END $$;")


def downgrade() -> None:
    op.drop_table("post_tags")
