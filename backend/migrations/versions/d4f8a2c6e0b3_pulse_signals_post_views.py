"""pulse signals: post_views (per viewer per day views + watch time)

Revision ID: d4f8a2c6e0b3
Revises: c3e7a1b5d9f2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd4f8a2c6e0b3'
down_revision: Union[str, Sequence[str], None] = 'c3e7a1b5d9f2'  # Ledger L1 (merge that first)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('post_views',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('post_id', sa.String(length=40), sa.ForeignKey('posts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('viewer_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('watch_ms', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('completed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('pings', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('source', sa.String(length=16), nullable=False, server_default='feed'),
        sa.Column('first_at', sa.BigInteger(), nullable=False),
        sa.Column('last_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('post_id', 'viewer_id', 'day', name='uq_post_views_post_viewer_day'))
    op.create_index('ix_post_views_post_day', 'post_views', ['post_id', 'day'])
    op.create_index('ix_post_views_viewer_id', 'post_views', ['viewer_id'])


def downgrade() -> None:
    op.drop_index('ix_post_views_viewer_id', table_name='post_views')
    op.drop_index('ix_post_views_post_day', table_name='post_views')
    op.drop_table('post_views')
