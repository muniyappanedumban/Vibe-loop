"""ADS-3 ad measurement: conversions + A/B experiments

Revision ID: c5e9a3b7d1f4
Revises: b4d8f2a6c0e3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c5e9a3b7d1f4'
down_revision: Union[str, Sequence[str], None] = 'b4d8f2a6c0e3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('ad_conversions',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=False),
        sa.Column('event', sa.String(length=14), nullable=False), sa.Column('event_id', sa.String(length=80), nullable=False),
        sa.Column('value', sa.Integer(), nullable=False), sa.Column('source', sa.String(length=6), nullable=False),
        sa.Column('user_id', sa.String(length=40), nullable=True), sa.Column('campaign_id', sa.String(length=40), nullable=True),
        sa.Column('attribution', sa.String(length=5), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('advertiser_id', 'event_id', name='uq_ad_conversions_adv_event'))
    for c in ('advertiser_id', 'campaign_id', 'at'): op.create_index(f'ix_ad_conversions_{c}', 'ad_conversions', [c])
    op.create_table('ad_experiments',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=False),
        sa.Column('name', sa.String(length=80), nullable=False), sa.Column('campaign_ids', sa.JSON(), nullable=False),
        sa.Column('metric', sa.String(length=14), nullable=False), sa.Column('status', sa.String(length=8), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_ad_experiments_advertiser_id', 'ad_experiments', ['advertiser_id'])
    op.create_index('ix_ad_experiments_status', 'ad_experiments', ['status'])


def downgrade() -> None:
    op.drop_table('ad_experiments')
    op.drop_table('ad_conversions')
