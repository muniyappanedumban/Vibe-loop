"""FSI-2 interest catalogue + per-module user interests

Revision ID: b6c8e0a2d4f5
Revises: e3b5c7d9f1a2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b6c8e0a2d4f5'
down_revision: Union[str, Sequence[str], None] = 'e3b5c7d9f1a2'
branch_labels = None
depends_on = None

SEED = ["Food", "Travel", "Comedy", "Music", "Art", "Finance", "Tech", "Sports", "Fitness", "Fashion", "Gaming", "Movies", "Books", "Education", "Nature", "Life"]


def upgrade() -> None:
    cat = op.create_table(
        "interest_catalog",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("module", sa.String(5), nullable=False, server_default="both"),
        sa.Column("parent", sa.String(40), nullable=True, index=True),
        sa.Column("names", sa.JSON, nullable=False),
        sa.Column("icon", sa.String(30), nullable=False, server_default=""),
        sa.Column("order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("default", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("states", sa.JSON, nullable=False),
        sa.Column("merged_into", sa.String(40), nullable=True),
        sa.Column("updated_by", sa.String(120), nullable=False, server_default=""),
        sa.Column("updated_at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "user_interests",
        sa.Column("user_id", sa.String(40), primary_key=True),
        sa.Column("module", sa.String(5), primary_key=True),
        sa.Column("interest_id", sa.String(40), primary_key=True, index=True),
        sa.Column("level", sa.String(9), nullable=False, server_default="primary"),
        sa.Column("until", sa.BigInteger, nullable=True),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    import time
    now = int(time.time() * 1000)
    op.bulk_insert(cat, [{"id": n.lower(), "module": "both", "parent": None, "names": {"en": n}, "icon": "", "order": i, "active": True,
                          "default": True, "states": [], "merged_into": None, "updated_by": "migration", "updated_at": now} for i, n in enumerate(SEED)])
    # existing Glow picks (users.social.interests) become rows, so nobody loses what they chose
    op.execute("""
        INSERT INTO user_interests (user_id, module, interest_id, level, until, at)
        SELECT DISTINCT u.id, 'glow', lower(x.v), 'primary', CAST(NULL AS BIGINT), CAST(%d AS BIGINT)
        FROM users u, json_array_elements_text(CASE WHEN json_typeof(u.social::json -> 'interests') = 'array' THEN u.social::json -> 'interests' ELSE '[]'::json END) AS x(v)
        WHERE lower(x.v) IN (SELECT id FROM interest_catalog)
        ON CONFLICT DO NOTHING
    """ % now)


def downgrade() -> None:
    op.drop_table("user_interests"); op.drop_table("interest_catalog")
