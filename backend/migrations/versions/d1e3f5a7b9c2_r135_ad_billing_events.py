"""R135 §8: ad_billing_events (pay per lead / install / download; one charge per advertiser per outcome). Table only.

Revision ID: d1e3f5a7b9c2
Revises: b2d4f6a8c0e1 (vibeloop8; vibeloop1 to approve)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd1e3f5a7b9c2'
down_revision: Union[str, Sequence[str], None] = 'b2d4f6a8c0e1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('ad_billing_events',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('advertiser_id', sa.String(40), nullable=False), sa.Column('campaign_id', sa.String(40), nullable=False),
        sa.Column('kind', sa.String(10), nullable=False), sa.Column('ref', sa.String(40), nullable=False), sa.Column('dedup_key', sa.String(60), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False), sa.Column('status', sa.String(10), nullable=False), sa.Column('reason', sa.String(300), nullable=False),
        sa.Column('decided_by', sa.String(120), nullable=True), sa.Column('decided_at', sa.BigInteger(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.UniqueConstraint('advertiser_id', 'dedup_key', name='uq_ad_billing_once'))
    op.create_index('ix_ad_billing_events_campaign_id', 'ad_billing_events', ['campaign_id']); op.create_index('ix_ad_billing_status_at', 'ad_billing_events', ['status', 'at'])


def downgrade() -> None:
    op.drop_table('ad_billing_events')
