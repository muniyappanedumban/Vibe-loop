"""subscription lifecycle + events

Revision ID: a7c2e6f0b4d8
Revises: e5a9b3d7f1c4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a7c2e6f0b4d8'
down_revision: Union[str, Sequence[str], None] = 'e5a9b3d7f1c4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('subscription_lifecycle',
        sa.Column('sub_id', sa.String(length=40), sa.ForeignKey('subscriptions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('cancel_at_period_end', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('cancelled_at', sa.BigInteger(), nullable=True),
        sa.Column('grace_until', sa.BigInteger(), nullable=True),
        sa.Column('pending_plan_id', sa.String(length=40), nullable=True),
        sa.Column('renewal_order_id', sa.String(length=40), nullable=True),
        sa.Column('notified_at', sa.BigInteger(), nullable=True),
        sa.Column('failed_renewals', sa.Integer(), nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('sub_id'))
    op.create_table('subscription_events',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('sub_id', sa.String(length=40), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('detail', sa.String(length=300), nullable=False),
        sa.Column('by', sa.String(length=120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_subscription_events_sub_id', 'subscription_events', ['sub_id'])
    op.create_index('ix_subscription_events_at', 'subscription_events', ['at'])


def downgrade() -> None:
    op.drop_index('ix_subscription_events_at', 'subscription_events'); op.drop_index('ix_subscription_events_sub_id', 'subscription_events')
    op.drop_table('subscription_events'); op.drop_table('subscription_lifecycle')
