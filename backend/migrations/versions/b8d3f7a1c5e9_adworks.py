"""adworks: advertisers, ad wallet, campaigns, ad events

Revision ID: b8d3f7a1c5e9
Revises: a7c2e6f0b4d8
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b8d3f7a1c5e9'
down_revision: Union[str, Sequence[str], None] = 'a7c2e6f0b4d8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('advertisers',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('owner_id', sa.String(length=40), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('business_name', sa.String(length=120), nullable=False), sa.Column('legal_name', sa.String(length=160), nullable=False),
        sa.Column('email', sa.String(length=200), nullable=False), sa.Column('phone', sa.String(length=30), nullable=False),
        sa.Column('category', sa.String(length=40), nullable=False), sa.Column('website', sa.String(length=300), nullable=False),
        sa.Column('address', sa.String(length=300), nullable=False), sa.Column('tax_id', sa.String(length=40), nullable=False),
        sa.Column('representative', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False), sa.Column('review_note', sa.String(length=300), nullable=False),
        sa.Column('reviewed_by', sa.String(length=120), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('owner_id'))
    op.create_index('ix_advertisers_status', 'advertisers', ['status'])
    op.create_table('ad_wallet_entries',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False), sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.String(length=40), nullable=True), sa.Column('campaign_id', sa.String(length=40), nullable=True),
        sa.Column('idem', sa.String(length=120), nullable=False), sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('idem'))
    for c in ('advertiser_id', 'campaign_id', 'at'): op.create_index(f'ix_ad_wallet_entries_{c}', 'ad_wallet_entries', [c])
    op.create_table('ad_campaigns',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False), sa.Column('type', sa.String(length=16), nullable=False),
        sa.Column('objective', sa.String(length=16), nullable=False), sa.Column('post_id', sa.String(length=40), nullable=True),
        sa.Column('creative', sa.JSON(), nullable=False), sa.Column('pricing', sa.String(length=8), nullable=False),
        sa.Column('budget', sa.Integer(), nullable=False), sa.Column('daily_cap', sa.Integer(), nullable=True),
        sa.Column('start_at', sa.BigInteger(), nullable=False), sa.Column('end_at', sa.BigInteger(), nullable=False),
        sa.Column('targeting', sa.JSON(), nullable=False), sa.Column('placements', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False), sa.Column('review_note', sa.String(length=300), nullable=False),
        sa.Column('reviewed_by', sa.String(length=120), nullable=True), sa.Column('spent', sa.Integer(), nullable=False),
        sa.Column('impressions', sa.Integer(), nullable=False), sa.Column('clicks', sa.Integer(), nullable=False),
        sa.Column('cpm_rate', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_ad_campaigns_advertiser_id', 'ad_campaigns', ['advertiser_id']); op.create_index('ix_ad_campaigns_status', 'ad_campaigns', ['status'])
    op.create_table('ad_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('campaign_id', sa.String(length=40), nullable=False),
        sa.Column('user_id', sa.String(length=40), nullable=False), sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('session', sa.String(length=40), nullable=False), sa.Column('dedupe', sa.String(length=140), nullable=False),
        sa.Column('cost', sa.Integer(), nullable=False), sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('dedupe'))
    op.create_index('ix_ad_events_campaign_day', 'ad_events', ['campaign_id', 'day']); op.create_index('ix_ad_events_user_day', 'ad_events', ['user_id', 'day'])
    # No ads or promos in Hush: drop the chat_list placement from existing rows.
    op.execute("UPDATE promos SET placement = (SELECT COALESCE(json_agg(x), '[]'::json) FROM json_array_elements_text(placement::json) x WHERE x <> 'chat_list') WHERE placement::text LIKE '%chat_list%'")
    op.execute("UPDATE ads SET places = (SELECT COALESCE(json_agg(x), '[]'::json) FROM json_array_elements_text(places::json) x WHERE x <> 'chat_list') WHERE places::text LIKE '%chat_list%'")


def downgrade() -> None:
    op.drop_index('ix_ad_events_user_day', 'ad_events'); op.drop_index('ix_ad_events_campaign_day', 'ad_events'); op.drop_table('ad_events')
    op.drop_index('ix_ad_campaigns_status', 'ad_campaigns'); op.drop_index('ix_ad_campaigns_advertiser_id', 'ad_campaigns'); op.drop_table('ad_campaigns')
    for c in ('at', 'campaign_id', 'advertiser_id'): op.drop_index(f'ix_ad_wallet_entries_{c}', 'ad_wallet_entries')
    op.drop_table('ad_wallet_entries')
    op.drop_index('ix_advertisers_status', 'advertisers'); op.drop_table('advertisers')
