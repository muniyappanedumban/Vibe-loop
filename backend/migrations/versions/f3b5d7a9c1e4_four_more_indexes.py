"""speed with many people (vibeloop1, 26 Dec): four questions that walked a whole growing table get an index.
otp_requests (identifier, expires_at): asking for a sign-in or sign-up code looks up the last code of that number or e-mail, several times for each sign-up.
orders (ref_id): the payments of one thing (a bill in a chat, a mandate, an item somebody recommended).
reports (target): who reported this ad, post or person; asked each time an ad is chosen.
shop_jobs (state, from_pin): deliveries that wait in one PIN code, asked with each cart.

Revision ID: f3b5d7a9c1e4
Revises: e2a4c6b8d0f1
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "f3b5d7a9c1e4"
down_revision: Union[str, Sequence[str], None] = "e2a4c6b8d0f1"
branch_labels = None
depends_on = None

IDX = (("ix_otp_requests_identifier", "otp_requests", ["identifier", "expires_at"]), ("ix_orders_ref", "orders", ["ref_id"]),
       ("ix_reports_target", "reports", ["target"]), ("ix_shop_jobs_state_pin", "shop_jobs", ["state", "from_pin"]))


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        for name, table, cols in IDX:
            if name not in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(table)}: op.create_index(name, table, cols)
        return
    with op.get_context().autocommit_block():   # built without blocking writes; a cut-off build is dropped and built again
        for name, table, cols in IDX:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {table} ({', '.join(cols)})")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for name, _, _ in IDX: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    else:
        for name, table, _ in IDX: op.drop_index(name, table_name=table)
