"""RJI AI: the separate RJI AI plan periods (rji_subscriptions). Everything else of RJI AI lives in KV (ns "rji").

Revision ID: a9c1e3f5b7d2
Revises: c0e2f4a6b8d1
Create Date: 2026-12-12
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a9c1e3f5b7d2'
down_revision: Union[str, Sequence[str], None] = 'c0e2f4a6b8d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('rji_subscriptions',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('tier', sa.String(length=12), nullable=False),
        sa.Column('period', sa.String(length=8), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('source', sa.String(length=8), nullable=False),
        sa.Column('starts_at', sa.BigInteger(), nullable=False),
        sa.Column('ends_at', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.String(length=40), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index(op.f('ix_rji_subscriptions_user_id'), 'rji_subscriptions', ['user_id'], unique=False)
    op.create_index(op.f('ix_rji_subscriptions_ends_at'), 'rji_subscriptions', ['ends_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_rji_subscriptions_ends_at'), table_name='rji_subscriptions')
    op.drop_index(op.f('ix_rji_subscriptions_user_id'), table_name='rji_subscriptions')
    op.drop_table('rji_subscriptions')
