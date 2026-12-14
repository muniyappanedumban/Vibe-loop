"""Places: what the open data says about vehicles, fuel, plugs and rent (one new column; nothing existing changes).

Revision ID: c2e4a6b8d0f1
Revises: a7c1e3f5b9d2
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c2e4a6b8d0f1"
down_revision: Union[str, Sequence[str], None] = "a7c1e3f5b9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('travel_places', sa.Column('more', sa.JSON(), server_default='{}', nullable=False))


def downgrade() -> None:
    op.drop_column('travel_places', 'more')
