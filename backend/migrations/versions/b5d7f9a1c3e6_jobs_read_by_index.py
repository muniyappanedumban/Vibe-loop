"""speed with many people (vibeloop1, 26 Dec): what the background jobs and the lists of posts ask no longer walks a whole table.
users: who is suspended or erased (every list of posts leaves them out), and whose account has an end date.
incidents (kind, status), lead_responses (purge_at), onetap_orders (purge_at), shop_prints (still kept), game_sessions (at), shop_problems (state), lift_trips (state, leave_at),
deferral_schedules (something left to release).

Revision ID: b5d7f9a1c3e6
Revises: a4c6e8f0b2d5
"""
from typing import Sequence, Union
from alembic import op

revision: str = "b5d7f9a1c3e6"
down_revision: Union[str, Sequence[str], None] = "a4c6e8f0b2d5"
branch_labels = None
depends_on = None

IDX = (("ix_users_gone", "users (id) WHERE suspended OR CAST(settings ->> 'deletedAt' AS VARCHAR) IS NOT NULL"),
       ("ix_users_life_until", "users (id) WHERE CAST((settings -> 'life') ->> 'until' AS VARCHAR) IS NOT NULL"),
       ("ix_incidents_kind_status", "incidents (kind, status)"), ("ix_lead_responses_purge_at", "lead_responses (purge_at)"),
       ("ix_onetap_orders_purge_at", "onetap_orders (purge_at) WHERE purge_at IS NOT NULL"), ("ix_shop_prints_kept_at", "shop_prints (at) WHERE gone_at IS NULL"),
       ("ix_game_sessions_at", "game_sessions (at)"), ("ix_shop_problems_state", "shop_problems (state)"), ("ix_lift_trips_state_leave", "lift_trips (state, leave_at)"),
       ("ix_deferral_schedules_left", "deferral_schedules (last_at) WHERE unreleased > 0"))


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return      # the tables of a small test file have few rows
    # an old NUL escape in somebody's settings can't be read by ->> (and would stop the index): it goes; new ones never get in (readable.dumps)
    op.execute(r"UPDATE users SET settings = CAST(replace(CAST(settings AS TEXT), '\u0000', '') AS JSON) WHERE CAST(settings AS TEXT) LIKE '%\\u0000%'")
    with op.get_context().autocommit_block():   # built without blocking writes; a cut-off build is dropped and built again
        for name, what in IDX:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name, _ in IDX: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
