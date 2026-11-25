"""LS-3 GST snapshots + ADS-4 ad billing (billing profiles, invoices)

Revision ID: a9c3e7f1b5d8
Revises: e8f2b6c0d4a7
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a9c3e7f1b5d8'
down_revision: Union[str, Sequence[str], None] = 'e8f2b6c0d4a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('tax_snapshots',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('source', sa.String(length=14), nullable=False),
        sa.Column('ref', sa.String(length=80), nullable=False), sa.Column('party_id', sa.String(length=40), nullable=True),
        sa.Column('buyer_gstin', sa.String(length=15), nullable=True), sa.Column('place_of_supply', sa.String(length=2), nullable=False),
        sa.Column('gross', sa.Integer(), nullable=False), sa.Column('taxable', sa.Integer(), nullable=False), sa.Column('rate_bps', sa.Integer(), nullable=False),
        sa.Column('cgst', sa.Integer(), nullable=False), sa.Column('sgst', sa.Integer(), nullable=False), sa.Column('igst', sa.Integer(), nullable=False),
        sa.Column('test_mode', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('ref'))
    op.create_index('ix_tax_snapshots_source', 'tax_snapshots', ['source'])
    op.create_index('ix_tax_snapshots_party_id', 'tax_snapshots', ['party_id'])
    op.create_index('ix_tax_snapshots_at', 'tax_snapshots', ['at'])
    op.create_table('ad_billing',
        sa.Column('advertiser_id', sa.String(length=40), nullable=False), sa.Column('gstin', sa.String(length=15), nullable=False),
        sa.Column('state_code', sa.String(length=2), nullable=False), sa.Column('spend_limit_month', sa.Integer(), nullable=True),
        sa.Column('credit_limit', sa.Integer(), nullable=False), sa.Column('credit_terms_days', sa.Integer(), nullable=False),
        sa.Column('recharge_on', sa.Boolean(), nullable=False), sa.Column('recharge_below', sa.Integer(), nullable=False),
        sa.Column('recharge_amount', sa.Integer(), nullable=False), sa.Column('alerted_at', sa.BigInteger(), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('advertiser_id'))
    op.create_table('ad_invoices',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('number', sa.String(length=32), nullable=False),
        sa.Column('fy', sa.String(length=7), nullable=False), sa.Column('seq', sa.Integer(), nullable=False), sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('advertiser_id', sa.String(length=40), nullable=False), sa.Column('month', sa.String(length=7), nullable=False),
        sa.Column('gross', sa.Integer(), nullable=False), sa.Column('taxable', sa.Integer(), nullable=False),
        sa.Column('cgst', sa.Integer(), nullable=False), sa.Column('sgst', sa.Integer(), nullable=False), sa.Column('igst', sa.Integer(), nullable=False),
        sa.Column('buyer_gstin', sa.String(length=15), nullable=False), sa.Column('place_of_supply', sa.String(length=2), nullable=False),
        sa.Column('tax_invoice', sa.Boolean(), nullable=False), sa.Column('due_at', sa.BigInteger(), nullable=True),
        sa.Column('by', sa.String(length=120), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('number'), sa.UniqueConstraint('advertiser_id', 'month', name='uq_ad_invoices_adv_month'))
    op.create_index('ix_ad_invoices_fy', 'ad_invoices', ['fy'])
    op.create_index('ix_ad_invoices_advertiser_id', 'ad_invoices', ['advertiser_id'])


def downgrade() -> None:
    op.drop_table('ad_invoices')
    op.drop_table('ad_billing')
    op.drop_table('tax_snapshots')
