"""geo_pincodes: optional post-office latitude/longitude (India Post open directory, imported by the admin) so /places/reverse can
name a place without a paid maps key (gap L665). Two nullable columns, no data changes; the index is built CONCURRENTLY, so nobody
waits, and a cut-off build is dropped and built again: safe to run again.

Revision ID: b9d1f3a5c7e0
Revises: a8c0e2f4b6d9
"""
from typing import Sequence, Union
from alembic import op

revision: str = "b9d1f3a5c7e0"
down_revision: Union[str, Sequence[str], None] = "a8c0e2f4b6d9"
branch_labels = None
depends_on = None

NAME = "ix_geo_pincodes_lat_lng"


def upgrade() -> None:
    op.execute("ALTER TABLE geo_pincodes ADD COLUMN IF NOT EXISTS lat DOUBLE PRECISION")
    op.execute("ALTER TABLE geo_pincodes ADD COLUMN IF NOT EXISTS lng DOUBLE PRECISION")
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (NAME,)).first()
        if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {NAME}")
        op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {NAME} ON geo_pincodes (lat, lng) WHERE lat IS NOT NULL")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block(): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {NAME}")
    op.execute("ALTER TABLE geo_pincodes DROP COLUMN IF EXISTS lng")
    op.execute("ALTER TABLE geo_pincodes DROP COLUMN IF EXISTS lat")
