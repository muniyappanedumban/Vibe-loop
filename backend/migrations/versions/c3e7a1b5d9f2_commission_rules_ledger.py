"""commission rules, money ledger, payout holds

Revision ID: c3e7a1b5d9f2
Revises: b2d6f0a4c8e1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c3e7a1b5d9f2'
down_revision: Union[str, Sequence[str], None] = 'b2d6f0a4c8e1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('commission_rules',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('scope', sa.String(length=10), nullable=False),
        sa.Column('product', sa.String(length=12), nullable=False),
        sa.Column('subject_id', sa.String(length=40), nullable=True),
        sa.Column('creator_share_bps', sa.Integer(), nullable=False),
        sa.Column('effective_from', sa.BigInteger(), nullable=False),
        sa.Column('effective_to', sa.BigInteger(), nullable=True),
        sa.Column('supersedes', sa.String(length=40), nullable=True),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_commission_rules_subject_id', 'commission_rules', ['subject_id'])
    op.create_index('ix_commission_rules_effective_from', 'commission_rules', ['effective_from'])
    op.create_table('ledger_entries',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('account', sa.String(length=10), nullable=False),
        sa.Column('creator_id', sa.String(length=40), nullable=True),
        sa.Column('kind', sa.String(length=14), nullable=False),
        sa.Column('order_id', sa.String(length=40), nullable=True),
        sa.Column('gross', sa.Integer(), nullable=False),
        sa.Column('commission', sa.Integer(), nullable=False),
        sa.Column('tax', sa.Integer(), nullable=False),
        sa.Column('net', sa.Integer(), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('rule_id', sa.String(length=40), nullable=True),
        sa.Column('available_at', sa.BigInteger(), nullable=True),
        sa.Column('payout_id', sa.String(length=40), nullable=True),
        sa.Column('settlement_id', sa.String(length=80), nullable=True),
        sa.Column('idem', sa.String(length=120), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('idem'))
    op.create_index('ix_ledger_entries_order_id', 'ledger_entries', ['order_id'])
    op.create_index('ix_ledger_entries_payout_id', 'ledger_entries', ['payout_id'])
    op.create_index('ix_ledger_entries_at', 'ledger_entries', ['at'])
    op.create_index('ix_ledger_creator_status', 'ledger_entries', ['creator_id', 'status'])
    op.create_table('payout_holds',
        sa.Column('creator_id', sa.String(length=40), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('by', sa.String(length=120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('creator_id'))


def downgrade() -> None:
    op.drop_table('payout_holds')
    for ix in ('ix_ledger_creator_status', 'ix_ledger_entries_at', 'ix_ledger_entries_payout_id', 'ix_ledger_entries_order_id'):
        op.drop_index(ix, 'ledger_entries')
    op.drop_table('ledger_entries')
    op.drop_index('ix_commission_rules_effective_from', 'commission_rules'); op.drop_index('ix_commission_rules_subject_id', 'commission_rules')
    op.drop_table('commission_rules')
