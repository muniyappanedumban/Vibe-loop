"""HGV2-23 paid files: product preview + rights declaration, access history, revocations

Revision ID: c7d9f1b3e5a6
Revises: d2a4b6c8e0f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7d9f1b3e5a6'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("store_products", sa.Column("preview_url", sa.String(200), nullable=True))
    op.add_column("store_products", sa.Column("rights_declared_at", sa.BigInteger, nullable=True))
    op.create_table(
        "product_access",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("product_id", sa.String(40), nullable=False, index=True),
        sa.Column("user_id", sa.String(40), nullable=False, index=True),
        sa.Column("mode", sa.String(8), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "product_revocations",
        sa.Column("product_id", sa.String(40), primary_key=True),
        sa.Column("user_id", sa.String(40), primary_key=True),
        sa.Column("by", sa.String(120), nullable=False),
        sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("product_revocations"); op.drop_table("product_access")
    op.drop_column("store_products", "rights_declared_at"); op.drop_column("store_products", "preview_url")
