"""analytics active_days + Blink highlights

Revision ID: a1c5e9b3d7f2
Revises: f4b8c2d6e1a7
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1c5e9b3d7f2'
down_revision: Union[str, Sequence[str], None] = 'f4b8c2d6e1a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('active_days',
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('first_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'day'))
    op.create_index('ix_active_days_day', 'active_days', ['day'])
    op.create_table('highlights',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('owner_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(length=40), nullable=False),
        sa.Column('hue', sa.Integer(), nullable=False),
        sa.Column('spark_ids', sa.JSON(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_highlights_owner_id', 'highlights', ['owner_id'])


def downgrade() -> None:
    op.drop_index('ix_highlights_owner_id', 'highlights'); op.drop_table('highlights')
    op.drop_index('ix_active_days_day', 'active_days'); op.drop_table('active_days')
