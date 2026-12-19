"""Shop price history and price alerts (gap part 11, features.priceHistory OFF): one new table (alerts), nothing changed; the history is the existing shop_prices.

Revision ID: e2a4c6b8d0f1
Revises: d8f1b3c5e7a9
"""
from alembic import op
import sqlalchemy as sa

revision = "e2a4c6b8d0f1"
down_revision = "d8f1b3c5e7a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("shop_price_watch", sa.Column("id", sa.String(40), primary_key=True), sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("product_id", sa.String(40), sa.ForeignKey("store_products.id"), nullable=False), sa.Column("below", sa.Integer(), nullable=False),
                    sa.Column("at", sa.BigInteger(), nullable=False), sa.UniqueConstraint("user_id", "product_id", name="uq_shop_price_watch"))
    op.create_index("ix_shop_price_watch_user_id", "shop_price_watch", ["user_id"]); op.create_index("ix_shop_price_watch_product_id", "shop_price_watch", ["product_id"])


def downgrade() -> None:
    op.drop_table("shop_price_watch")
