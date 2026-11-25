"""ADS-1 ad bids

Revision ID: d7e1a5b9c3f6
Revises: c6d0f4a8b2e5
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd7e1a5b9c3f6'
down_revision: Union[str, Sequence[str], None] = 'c6d0f4a8b2e5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('ad_bids',
        sa.Column('campaign_id', sa.String(length=40), nullable=False), sa.Column('bid_type', sa.String(length=4), nullable=False),
        sa.Column('max_bid', sa.Integer(), nullable=False), sa.Column('freq_cap_per_day', sa.Integer(), nullable=True),
        sa.Column('pacing', sa.String(length=6), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('campaign_id'))


def downgrade() -> None:
    op.drop_table('ad_bids')
