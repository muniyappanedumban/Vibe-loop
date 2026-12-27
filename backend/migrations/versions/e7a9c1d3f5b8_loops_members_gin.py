"""An index on the members of a Loop, so that /bootstrap finds the Loops a person joined without reading every Loop (27 Dec).
Postgres only, like ix_chats_members_gin (f903c71a3f8e).

Revision ID: e7a9c1d3f5b8
Revises: c6e8a0b2d4f7
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e7a9c1d3f5b8"
down_revision: Union[str, Sequence[str], None] = "c6e8a0b2d4f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.create_index("ix_loops_members_gin", "loops", [sa.literal_column("CAST(members AS JSONB)")], unique=False, postgresql_using="gin")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.drop_index("ix_loops_members_gin", table_name="loops")
