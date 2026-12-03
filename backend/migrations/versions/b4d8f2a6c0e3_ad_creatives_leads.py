"""ADS-2 ad creatives + leads; widen ad_campaigns.type (profile_promotion is 17 chars)

Revision ID: b4d8f2a6c0e3
Revises: a9c3e7f1b5d8
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b4d8f2a6c0e3'
down_revision: Union[str, Sequence[str], None] = 'a9c3e7f1b5d8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('ad_campaigns', 'type', type_=sa.String(length=20), existing_type=sa.String(length=16), existing_nullable=False)
    op.create_table('ad_creatives',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('campaign_id', sa.String(length=40), nullable=False),
        sa.Column('advertiser_id', sa.String(length=40), nullable=False), sa.Column('format', sa.String(length=14), nullable=False),
        sa.Column('title', sa.String(length=80), nullable=False), sa.Column('body', sa.String(length=500), nullable=False),
        sa.Column('cta', sa.String(length=20), nullable=False), sa.Column('url', sa.String(length=300), nullable=False),
        sa.Column('media', sa.JSON(), nullable=False), sa.Column('lead_form', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False), sa.Column('safety', sa.JSON(), nullable=False),
        sa.Column('review_note', sa.String(length=300), nullable=False), sa.Column('reviewed_by', sa.String(length=120), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_ad_creatives_campaign_id', 'ad_creatives', ['campaign_id'])
    op.create_index('ix_ad_creatives_advertiser_id', 'ad_creatives', ['advertiser_id'])
    op.create_index('ix_ad_creatives_status', 'ad_creatives', ['status'])
    op.create_table('ad_leads',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('creative_id', sa.String(length=40), nullable=False),
        sa.Column('campaign_id', sa.String(length=40), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=False),
        sa.Column('user_id', sa.String(length=40), nullable=False), sa.Column('data', sa.String(length=2000), nullable=False),
        sa.Column('consent', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('creative_id', 'user_id', name='uq_ad_leads_creative_user'))
    for c in ('creative_id', 'campaign_id', 'advertiser_id', 'at'): op.create_index(f'ix_ad_leads_{c}', 'ad_leads', [c])


def downgrade() -> None:
    op.drop_table('ad_leads')
    op.drop_table('ad_creatives')
    op.alter_column('ad_campaigns', 'type', type_=sa.String(length=16), existing_type=sa.String(length=20), existing_nullable=False)
