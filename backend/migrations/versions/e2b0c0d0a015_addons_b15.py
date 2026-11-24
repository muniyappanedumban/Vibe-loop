"""addons batch 15 (Hush): Expense Cards, House Rules, Place Note Drop, Countdown Together, Wake-up Buddy, Gratitude Round

Revision ID: e2b0c0d0a015
Revises: e2b0c0d0a014
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a015'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a014'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _u(col='user_id'): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
def _conv(unique=False): return sa.Column('conv_id', sa.String(40), nullable=False, index=True, unique=unique)
def _at(): return sa.Column('at', sa.BigInteger(), nullable=False, index=True)

def upgrade() -> None:
    op.create_table('b15_pay_cards', _id(), _u('owner_id'), sa.Column('name', sa.String(60), nullable=False), sa.Column('upi', sa.String(80), nullable=False),
                    sa.Column('note', sa.String(80), nullable=False, server_default=''), _at())
    op.create_table('b15_card_shares', _id(), sa.Column('card_id', sa.String(40), sa.ForeignKey('b15_pay_cards.id', ondelete='CASCADE'), nullable=False, index=True),
                    _conv(), _u('shared_by'), _at(), sa.UniqueConstraint('card_id', 'conv_id', name='uq_b15_card_conv'))
    op.create_table('b15_rule_books', _id(), _conv(unique=True), sa.Column('rules', sa.JSON(), nullable=False), sa.Column('keepers', sa.JSON(), nullable=False),
                    sa.Column('acks', sa.JSON(), nullable=False), sa.Column('version', sa.Integer(), nullable=False, server_default='0'),
                    sa.Column('updated_by', sa.String(40), nullable=False, server_default=''), _at())
    op.create_table('b15_place_notes', _id(), _conv(), _u(), sa.Column('place', sa.String(80), nullable=False), sa.Column('note', sa.String(140), nullable=False, server_default=''),
                    sa.Column('until_at', sa.BigInteger(), nullable=False, index=True), _at())
    op.create_table('b15_countdowns', _id(), _conv(), _u('created_by'), sa.Column('title', sa.String(80), nullable=False),
                    sa.Column('target_at', sa.BigInteger(), nullable=False, index=True), sa.Column('reactions', sa.JSON(), nullable=False),
                    sa.Column('fired', sa.Boolean(), nullable=False, server_default=sa.false(), index=True), _at())
    op.create_table('b15_wake_calls', _id(), _u('from_id'), _u('to_id'), sa.Column('due_at', sa.BigInteger(), nullable=False, index=True),
                    sa.Column('note', sa.String(120), nullable=False, server_default=''), sa.Column('status', sa.String(10), nullable=False, server_default='pending', index=True),
                    sa.Column('on_time', sa.Boolean(), nullable=False, server_default=sa.false()), sa.Column('rung_at', sa.BigInteger(), nullable=True),
                    sa.Column('woke_at', sa.BigInteger(), nullable=True), _at())
    op.create_table('b15_appreciations', _id(), _conv(), sa.Column('week', sa.String(8), nullable=False, index=True), _u('from_id'), _u('to_id'),
                    sa.Column('text', sa.String(200), nullable=False), _at(), sa.UniqueConstraint('conv_id', 'week', 'from_id', name='uq_b15_appr_week_from'))

def downgrade() -> None:
    for t in ('b15_appreciations', 'b15_wake_calls', 'b15_countdowns', 'b15_place_notes', 'b15_rule_books', 'b15_card_shares', 'b15_pay_cards'):
        op.drop_table(t)
