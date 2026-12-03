"""group calls (mesh, up to limits.groupCallMax people): group_calls

Revision ID: e8f2b6c0d4a7
Revises: d7e1a5b9c3f6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e8f2b6c0d4a7'
down_revision: Union[str, Sequence[str], None] = 'd7e1a5b9c3f6'  # ad bids (PR #64, merge that first)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('group_calls',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('conv_id', sa.String(length=40), sa.ForeignKey('convs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('started_by', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('media', sa.String(length=8), nullable=False, server_default='audio'),
        sa.Column('participants', sa.JSON(), nullable=False),
        sa.Column('started_at', sa.BigInteger(), nullable=False),
        sa.Column('ended_at', sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_group_calls_conv_ended', 'group_calls', ['conv_id', 'ended_at'])


def downgrade() -> None:
    op.drop_index('ix_group_calls_conv_ended', table_name='group_calls')
    op.drop_table('group_calls')
