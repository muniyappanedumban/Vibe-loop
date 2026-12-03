"""R136 item 5: marketing_plans, marketing_spends. New tables only.

Revision ID: b6c8d0e2f4a7
Revises: f4a6b8c0d2e5 (vibeloop8; approved by vibeloop1)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b6c8d0e2f4a7'
down_revision: Union[str, Sequence[str], None] = 'f4a6b8c0d2e5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    S, B, I = sa.String, sa.BigInteger, sa.Integer
    op.create_table('marketing_plans',
        sa.Column('id', S(40), primary_key=True), sa.Column('title', S(120), nullable=False), sa.Column('day', S(10), nullable=False), sa.Column('channel', S(20), nullable=False), sa.Column('zone', S(60), nullable=False),
        sa.Column('status', S(10), nullable=False), sa.Column('budget_cap', I(), nullable=False), sa.Column('by', S(40), nullable=False), sa.Column('edited_by', S(40), nullable=False), sa.Column('approved_by', S(40), nullable=True), sa.Column('at', B(), nullable=False))
    op.create_index('ix_marketing_plans_status', 'marketing_plans', ['status'])
    op.create_table('marketing_spends',
        sa.Column('id', S(40), primary_key=True), sa.Column('plan_id', S(40), sa.ForeignKey('marketing_plans.id', ondelete='RESTRICT'), nullable=False), sa.Column('amount', I(), nullable=False),
        sa.Column('note', S(300), nullable=False), sa.Column('key', S(60), nullable=False), sa.Column('by', S(40), nullable=False), sa.Column('day', S(10), nullable=False), sa.Column('at', B(), nullable=False),
        sa.UniqueConstraint('plan_id', 'key', name='uq_marketing_spends_once'))
    op.create_index('ix_marketing_spends_plan_id', 'marketing_spends', ['plan_id'])
    op.create_index('ix_marketing_spends_day', 'marketing_spends', ['day'])


def downgrade() -> None:
    op.drop_table('marketing_spends'); op.drop_table('marketing_plans')
