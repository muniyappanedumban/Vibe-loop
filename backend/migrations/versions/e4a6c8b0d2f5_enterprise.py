"""LoopVib for Enterprise: companies, branches, scopes, budgets, campaigns, approvals, prices, deals, payments, activity (14 new ent_* tables; nothing existing changes).

Revision ID: e4a6c8b0d2f5
Revises: b8d0f2a4c6e9
Create Date: 2026-12-13
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "e4a6c8b0d2f5"
down_revision: Union[str, Sequence[str], None] = "b8d0f2a4c6e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('ent_activity',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('who', sa.String(length=120), nullable=False),
    sa.Column('action', sa.String(length=40), nullable=False),
    sa.Column('target', sa.String(length=60), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_ent_activity_company', 'ent_activity', ['company_id', 'id'], unique=False)
    op.create_table('ent_approvals',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=12), nullable=False),
    sa.Column('ref', sa.String(length=40), nullable=False),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=8), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('decided_by', sa.String(length=40), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_approvals_company_id'), 'ent_approvals', ['company_id'], unique=False)
    op.create_table('ent_batches',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('idem', sa.String(length=60), nullable=False),
    sa.Column('rows', sa.Integer(), nullable=False),
    sa.Column('saved', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('undone_at', sa.BigInteger(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('company_id', 'idem', name='uq_ent_batches_idem')
    )
    op.create_table('ent_branches',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('brand_id', sa.String(length=40), nullable=False),
    sa.Column('code', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('zone', sa.String(length=60), nullable=False),
    sa.Column('address', sa.String(length=300), nullable=False),
    sa.Column('city', sa.String(length=80), nullable=False),
    sa.Column('state', sa.String(length=60), nullable=False),
    sa.Column('pincode', sa.String(length=6), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('radius_m', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=8), nullable=False),
    sa.Column('batch_id', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('company_id', 'code', name='uq_ent_branches_code')
    )
    op.create_index(op.f('ix_ent_branches_batch_id'), 'ent_branches', ['batch_id'], unique=False)
    op.create_index(op.f('ix_ent_branches_brand_id'), 'ent_branches', ['brand_id'], unique=False)
    op.create_index('ix_ent_branches_list', 'ent_branches', ['company_id', 'name', 'id'], unique=False)
    op.create_table('ent_budgets',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('level', sa.String(length=8), nullable=False),
    sa.Column('ref', sa.String(length=60), nullable=False),
    sa.Column('total', sa.BigInteger(), nullable=True),
    sa.Column('daily', sa.BigInteger(), nullable=True),
    sa.Column('monthly', sa.BigInteger(), nullable=True),
    sa.Column('spent', sa.BigInteger(), nullable=False),
    sa.Column('day', sa.String(length=10), nullable=False),
    sa.Column('spent_day', sa.BigInteger(), nullable=False),
    sa.Column('month', sa.String(length=7), nullable=False),
    sa.Column('spent_month', sa.BigInteger(), nullable=False),
    sa.Column('alert', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('company_id', 'level', 'ref', name='uq_ent_budgets_ref')
    )
    op.create_table('ent_campaign_items',
    sa.Column('campaign_id', sa.String(length=40), nullable=False),
    sa.Column('ent_id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('brand_id', sa.String(length=40), nullable=False),
    sa.Column('branch_id', sa.String(length=40), nullable=False),
    sa.Column('zone', sa.String(length=60), nullable=False),
    sa.PrimaryKeyConstraint('campaign_id')
    )
    op.create_index(op.f('ix_ent_campaign_items_company_id'), 'ent_campaign_items', ['company_id'], unique=False)
    op.create_index(op.f('ix_ent_campaign_items_ent_id'), 'ent_campaign_items', ['ent_id'], unique=False)
    op.create_table('ent_campaigns',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('scope', sa.JSON(), nullable=False),
    sa.Column('split', sa.String(length=8), nullable=False),
    sa.Column('modules', sa.JSON(), nullable=False),
    sa.Column('plan', sa.JSON(), nullable=False),
    sa.Column('budget', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('approved_by', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_campaigns_company_id'), 'ent_campaigns', ['company_id'], unique=False)
    op.create_table('ent_charges',
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('idem', sa.String(length=160), nullable=False),
    sa.Column('budget_id', sa.String(length=40), nullable=False),
    sa.Column('refunded', sa.BigInteger(), nullable=False),
    sa.Column('campaign_id', sa.String(length=40), nullable=True),
    sa.Column('amount', sa.BigInteger(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('company_id', 'idem', 'budget_id')
    )
    op.create_index('ix_ent_charges_campaign', 'ent_charges', ['campaign_id', 'at'], unique=False)
    op.create_table('ent_companies',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('type', sa.String(length=12), nullable=False),
    sa.Column('status', sa.String(length=8), nullable=False),
    sa.Column('features', sa.JSON(), nullable=False),
    sa.Column('limits', sa.JSON(), nullable=False),
    sa.Column('settings', sa.JSON(), nullable=False),
    sa.Column('contract', sa.JSON(), nullable=False),
    sa.Column('support_user', sa.String(length=40), nullable=True),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_companies_status'), 'ent_companies', ['status'], unique=False)
    op.create_table('ent_deals',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('scope', sa.JSON(), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('text', sa.String(length=500), nullable=False),
    sa.Column('start_at', sa.BigInteger(), nullable=False),
    sa.Column('end_at', sa.BigInteger(), nullable=False),
    sa.Column('cap', sa.BigInteger(), nullable=False),
    sa.Column('used', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_deals_company_id'), 'ent_deals', ['company_id'], unique=False)
    op.create_table('ent_payments',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('order_id', sa.String(length=40), nullable=True),
    sa.Column('total', sa.BigInteger(), nullable=False),
    sa.Column('split', sa.JSON(), nullable=False),
    sa.Column('po', sa.String(length=40), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('idem', sa.String(length=60), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('company_id', 'idem', name='uq_ent_payments_idem')
    )
    op.create_index(op.f('ix_ent_payments_order_id'), 'ent_payments', ['order_id'], unique=False)
    op.create_table('ent_prices',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=True),
    sa.Column('brand_id', sa.String(length=40), nullable=False),
    sa.Column('module', sa.String(length=5), nullable=False),
    sa.Column('zone', sa.String(length=60), nullable=False),
    sa.Column('charge', sa.String(length=8), nullable=False),
    sa.Column('model', sa.JSON(), nullable=False),
    sa.Column('on', sa.Boolean(), nullable=False),
    sa.Column('start_at', sa.BigInteger(), nullable=True),
    sa.Column('end_at', sa.BigInteger(), nullable=True),
    sa.Column('by', sa.String(length=120), nullable=False),
    sa.Column('approved_by', sa.String(length=120), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_prices_company_id'), 'ent_prices', ['company_id'], unique=False)
    op.create_table('ent_requests',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('company_name', sa.String(length=120), nullable=False),
    sa.Column('type', sa.String(length=12), nullable=False),
    sa.Column('brands', sa.Integer(), nullable=False),
    sa.Column('branches', sa.Integer(), nullable=False),
    sa.Column('gstin', sa.String(length=15), nullable=False),
    sa.Column('email', sa.String(length=200), nullable=False),
    sa.Column('need', sa.Text(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=False),
    sa.Column('company_id', sa.String(length=40), nullable=True),
    sa.Column('by', sa.String(length=120), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ent_requests_status'), 'ent_requests', ['status'], unique=False)
    op.create_index(op.f('ix_ent_requests_user_id'), 'ent_requests', ['user_id'], unique=False)
    op.create_table('ent_scopes',
    sa.Column('company_id', sa.String(length=40), nullable=False),
    sa.Column('user_id', sa.String(length=40), nullable=False),
    sa.Column('all', sa.Boolean(), nullable=False),
    sa.Column('brand_ids', sa.JSON(), nullable=False),
    sa.Column('branch_ids', sa.JSON(), nullable=False),
    sa.Column('zones', sa.JSON(), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint('company_id', 'user_id')
    )
    op.create_index(op.f('ix_ent_scopes_user_id'), 'ent_scopes', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('ent_scopes')
    op.drop_table('ent_requests')
    op.drop_table('ent_prices')
    op.drop_table('ent_payments')
    op.drop_table('ent_deals')
    op.drop_table('ent_companies')
    op.drop_table('ent_charges')
    op.drop_table('ent_campaigns')
    op.drop_table('ent_campaign_items')
    op.drop_table('ent_budgets')
    op.drop_table('ent_branches')
    op.drop_table('ent_batches')
    op.drop_table('ent_approvals')
    op.drop_table('ent_activity')
