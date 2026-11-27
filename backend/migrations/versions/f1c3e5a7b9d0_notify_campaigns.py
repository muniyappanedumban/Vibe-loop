"""ADMIN-7 notification campaigns

Revision ID: f1c3e5a7b9d0
Revises: e7a1c5d9f3b6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f1c3e5a7b9d0'
down_revision: Union[str, Sequence[str], None] = 'e7a1c5d9f3b6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('notify_campaigns',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('body', sa.String(length=500), nullable=False), sa.Column('route', sa.String(length=40), nullable=True),
        sa.Column('segment', sa.JSON(), nullable=False), sa.Column('push', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False), sa.Column('send_at', sa.BigInteger(), nullable=True),
        sa.Column('created_by', sa.String(length=40), nullable=False), sa.Column('created_handle', sa.String(length=120), nullable=False),
        sa.Column('approved_by', sa.String(length=120), nullable=True), sa.Column('sent_at', sa.BigInteger(), nullable=True),
        sa.Column('targeted', sa.Integer(), nullable=False), sa.Column('note', sa.String(length=300), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_notify_campaigns_status', 'notify_campaigns', ['status'])


def downgrade() -> None:
    op.drop_index('ix_notify_campaigns_status', table_name='notify_campaigns')
    op.drop_table('notify_campaigns')
