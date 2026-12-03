"""R154 places and travel: public places from an imported file, and a person's own travel list. New tables only.

Revision ID: e9f1a3b5c7d0
Revises: c7d9e1f3a5b8 (ID from vibeloop1; goes after d8e0f2a4b6c9 once that one is in the base)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e9f1a3b5c7d0'
down_revision: Union[str, Sequence[str], None] = 'c7d9e1f3a5b8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("travel_places",
        sa.Column("id", sa.String(24), primary_key=True), sa.Column("area", sa.String(60), nullable=False), sa.Column("name", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False), sa.Column("cell", sa.String(16), nullable=False), sa.Column("lat", sa.Float(), nullable=False), sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("hours", sa.String(120), nullable=False), sa.Column("phone", sa.String(40), nullable=False), sa.Column("site", sa.String(200), nullable=False),
        sa.Column("about", sa.String(500), nullable=False), sa.Column("about_url", sa.String(200), nullable=False), sa.Column("at", sa.BigInteger(), nullable=False))
    op.create_index("ix_travel_places_area", "travel_places", ["area"])
    op.create_index("ix_travel_places_name", "travel_places", ["name"])
    op.create_index("ix_travel_places_cell_kind", "travel_places", ["cell", "kind"])
    op.create_index("ix_travel_places_begin", "travel_places", [sa.text("lower(name) text_pattern_ops")])
    op.create_table("travel_saves",
        sa.Column("id", sa.String(40), primary_key=True), sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("place", sa.String(120), nullable=False), sa.Column("area", sa.String(60), nullable=False), sa.Column("note", sa.String(300), nullable=False),
        sa.Column("budget", sa.Integer(), nullable=True), sa.Column("month", sa.String(7), nullable=True),
        sa.Column("visited", sa.Boolean(), nullable=False, server_default="false"), sa.Column("at", sa.BigInteger(), nullable=False))
    op.create_index("uq_travel_saves_user_place", "travel_saves", ["user_id", "place", "area"], unique=True)


def downgrade() -> None:
    op.drop_table("travel_saves")
    op.drop_table("travel_places")
