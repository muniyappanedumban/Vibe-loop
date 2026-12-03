"""R154 step 2, trips: the first day of a trip, and the friends asked to a trip of one's own. Nothing existing changes.

Revision ID: a1c3e5d7f9b2
Revises: e9f1a3b5c7d0 (ID from vibeloop1; goes after f0a2b4c6d8e1 once that one is in the base)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1c3e5d7f9b2'
down_revision: Union[str, Sequence[str], None] = 'e9f1a3b5c7d0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")      # waiting for the trips would hold up everybody's: it gives up instead, and can be run again
    op.add_column("b7_trips", sa.Column("starts", sa.String(10), nullable=True))
    op.create_table("travel_trip_people",
        sa.Column("trip_id", sa.String(40), sa.ForeignKey("b7_trips.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("state", sa.String(6), nullable=False), sa.Column("at", sa.BigInteger(), nullable=False))
    op.create_index("ix_travel_trip_people_user_id", "travel_trip_people", ["user_id"])


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_table("travel_trip_people")
    op.drop_column("b7_trips", "starts")
