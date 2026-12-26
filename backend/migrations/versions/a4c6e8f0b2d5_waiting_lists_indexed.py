"""speed with many people (vibeloop1, 26 Dec): questions that are asked every minute or on every visit and walked a whole growing table.
orders (at) where the payment is still open: the payment sweep asks each minute, also when millions of orders are paid.
payouts (status, at), refunds (status, at): what waits for staff, and "is anything stuck".
friend_requests (at), follow_requests (at): the connections page of the last days.
group_calls (started_at): calls of the last day and the media costs of a day.
spark_boosts (advertiser_id): the boosts of one business.
b8_emergency_cards (who may see it): "shared with me" on the safety page.

Revision ID: a4c6e8f0b2d5
Revises: f3b5d7a9c1e4
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "a4c6e8f0b2d5"
down_revision: Union[str, Sequence[str], None] = "f3b5d7a9c1e4"
branch_labels = None
depends_on = None

IDX = (("ix_orders_open_at", "orders (at) WHERE status IN ('created', 'creating', 'unknown')"), ("ix_payouts_status_at", "payouts (status, at)"), ("ix_refunds_status_at", "refunds (status, at)"),
       ("ix_friend_requests_at", "friend_requests (at)"), ("ix_follow_requests_at", "follow_requests (at)"), ("ix_group_calls_started_at", "group_calls (started_at)"),
       ("ix_spark_boosts_advertiser", "spark_boosts (advertiser_id)"), ("ix_b8_emergency_shared_gin", "b8_emergency_cards USING gin (CAST(shared_with AS JSONB))"))


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return      # the tables of a small test file have few rows
    with op.get_context().autocommit_block():   # built without blocking writes; a cut-off build is dropped and built again
        for name, what in IDX:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name, _ in IDX: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
