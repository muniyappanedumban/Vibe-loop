"""LS-5 deferral schedules (subscription deferred revenue)

Revision ID: e7a1c5d9f3b6
Revises: c7e1a3f5b9d2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e7a1c5d9f3b6'
down_revision: Union[str, Sequence[str], None] = 'c7e1a3f5b9d2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('deferral_schedules',
        sa.Column('order_id', sa.String(length=40), nullable=False), sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('unreleased', sa.Integer(), nullable=False), sa.Column('start_at', sa.BigInteger(), nullable=False),
        sa.Column('end_at', sa.BigInteger(), nullable=False), sa.Column('last_at', sa.BigInteger(), nullable=False),
        sa.Column('test_mode', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('order_id'))


def downgrade() -> None:
    op.drop_table('deferral_schedules')
