"""Stays, tours, parking and one travel request: two new tables, two new columns on shop_vehicles. Made from app/models_mobility.py and app/shop_vehicles.py.

Revision ID: e4b6d8f1a2c7
Revises: a1c3e5f7b9d2
"""
from alembic import op
import sqlalchemy as sa

revision = "e4b6d8f1a2c7"
down_revision = "f2a8c4e6b1d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shop_vehicles", sa.Column("papers", sa.JSON(), nullable=False, server_default="{}"))
    op.add_column("shop_vehicles", sa.Column("terms", sa.String(length=1500), nullable=False, server_default=""))
    S, I, B, J, F = (lambda n: sa.String(length=n)), sa.Integer(), sa.BigInteger(), sa.JSON(), sa.Float()
    need = lambda n, t: sa.Column(n, t, nullable=False)      # noqa: E731
    may = lambda n, t: sa.Column(n, t, nullable=True)      # noqa: E731
    op.create_table("travel_listings",
    need("id", S(40)), need("org_id", S(40)), need("kind", S(8)), need("name", S(80)), need("about", S(1000)), need("unit", S(8)), need("price_paise", B), need("many", I), need("guests", I), need("days", I),
    need("starts", J), need("closed", J), need("includes", J), need("pictures", J), need("licence", S(60)), need("terms", S(1500)), need("cancel_hours", I), may("offer_pct", I), may("offer_until", S(10)),
    need("area", S(120)), need("lat", F), need("lng", F), need("paused", sa.Boolean()), need("state", S(8)), need("reason", S(200)), need("at", B), may("decided_at", B),
    sa.CheckConstraint("price_paise > 0 AND many > 0", name="ck_travel_listings"),
    sa.ForeignKeyConstraint(["org_id"], ["advertisers.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    op.create_index(op.f("ix_travel_listings_org_id"), "travel_listings", ["org_id"], unique=False)
    op.create_index("ix_travel_listings_state", "travel_listings", ["state", "at"], unique=False)
    op.create_index("ix_travel_listings_place", "travel_listings", ["state", "kind", "lat", "lng"], unique=False)
    op.create_table("travel_requests",
    need("id", S(40)), need("number", S(20)), may("user_id", S(40)), need("key", S(60)), need("org_id", S(40)), need("kind", S(8)), need("item_id", S(40)), need("what", S(80)), need("from_at", B), need("until_at", B), need("many", I), need("people", I),
    need("total_paise", B), need("deposit_paise", B), need("terms", S(1500)), need("cancel_hours", I), need("state", S(10)), need("state_at", B), need("why", S(300)), need("note", S(300)), may("code", sa.Text()), need("tries", I),
    need("record", J), need("steps", J), need("at", B),
    sa.CheckConstraint("until_at > from_at AND many > 0", name="ck_travel_requests"),
    sa.ForeignKeyConstraint(["org_id"], ["advertisers.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("number"),
    sa.UniqueConstraint("user_id", "key", name="uq_travel_requests_once")
    )
    op.create_index("ix_travel_requests_item", "travel_requests", ["item_id", "state", "from_at"], unique=False)
    op.create_index("ix_travel_requests_org", "travel_requests", ["org_id", "state", "from_at"], unique=False)
    op.create_index("ix_travel_requests_clock", "travel_requests", ["state", "from_at"], unique=False)


def downgrade() -> None:
    op.drop_table("travel_requests")
    op.drop_table("travel_listings")
    op.drop_column("shop_vehicles", "terms")
    op.drop_column("shop_vehicles", "papers")
