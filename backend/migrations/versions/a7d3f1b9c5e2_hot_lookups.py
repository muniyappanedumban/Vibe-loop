"""Indexes for what is asked all the time: the reactions of a post (every feed page), chat messages due to be sent or to fade, payments by day, reports about somebody.
No data changes. Built CONCURRENTLY, so nobody waits; a build that was cut off is dropped and built again, so this is safe to run again.

Revision ID: a7d3f1b9c5e2
Revises: c4e6f8a0b2d5
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a7d3f1b9c5e2"
down_revision: Union[str, Sequence[str], None] = "c4e6f8a0b2d5"
branch_labels = None
depends_on = None

INDEXES = [      # the same as in models.py, models_earn.py and models_ads.py
    ("ix_post_reactions_post_key", "post_reactions (post_id, key)"), ("ix_post_reactions_at", "post_reactions USING brin (at)"), ("ix_notices_at", "notices USING brin (at)"),
    ("ix_spark_views_viewer_at", "spark_views (viewer_id, at)"), ("ix_chat_messages_send_at", "chat_messages (send_at) WHERE send_at IS NOT NULL"),
    ("ix_chat_messages_expires_at", "chat_messages (expires_at) WHERE expires_at IS NOT NULL"), ("ix_media_uses_ref_place", "media_uses (ref_id, place)"),
    ("ix_users_created_at", "users (created_at)"), ("ix_orders_paid_at", "orders (paid_at) WHERE paid_at IS NOT NULL"), ("ix_subscriptions_order_id", "subscriptions (order_id)"),
    ("ix_subscriptions_status_renews", "subscriptions (status, renews_at)"), ("ix_speakup_tickets_target_id", "speakup_tickets (target_id)"),
    ("ix_memberships_order_id", "memberships (order_id)"), ("ix_memberships_tier_id", "memberships (tier_id)"),
    ("ix_ad_campaigns_post_id", "ad_campaigns (post_id)"), ("ix_ad_wallet_entries_order_id", "ad_wallet_entries (order_id)"),
]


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
