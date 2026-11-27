"""HGV2-29 creator marketplace: briefs + applications

Revision ID: d8e0a2c4f6b7
Revises: a3c5e7f9b1d2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd8e0a2c4f6b7'
down_revision: Union[str, Sequence[str], None] = 'a3c5e7f9b1d2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "marketplace_briefs",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("owner_id", sa.String(40), nullable=False, index=True),
        sa.Column("advertiser_id", sa.String(40), nullable=False, index=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text, nullable=False, server_default=""),
        sa.Column("deliverable", sa.String(10), nullable=False, server_default="post"),
        sa.Column("fee", sa.Integer, nullable=False),
        sa.Column("slots", sa.Integer, nullable=False, server_default="1"),
        sa.Column("deadline", sa.BigInteger, nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="draft", index=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "marketplace_applications",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("brief_id", sa.String(40), nullable=False, index=True),
        sa.Column("creator_id", sa.String(40), nullable=False, index=True),
        sa.Column("pitch", sa.String(1000), nullable=False, server_default=""),
        sa.Column("status", sa.String(10), nullable=False, server_default="applied", index=True),
        sa.Column("post_id", sa.String(40), nullable=True),
        sa.Column("order_id", sa.String(40), nullable=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("at", sa.BigInteger, nullable=False),
        sa.Column("updated_at", sa.BigInteger, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("marketplace_applications"); op.drop_table("marketplace_briefs")
