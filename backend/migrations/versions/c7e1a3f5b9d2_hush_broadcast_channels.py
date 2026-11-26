"""Hush broadcast channels (vlq #75): hush_channels, hush_channel_subs, hush_channel_posts, hush_channel_reactions

Revision ID: c7e1a3f5b9d2
Revises: d6f0b4c8e2a5 (vibeloop3 Spark Boost, PR #97) — merge after #97
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7e1a3f5b9d2'
down_revision: Union[str, Sequence[str], None] = 'd6f0b4c8e2a5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('hush_channels',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('owner_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False), sa.Column('about', sa.String(length=300), nullable=False),
        sa.Column('public', sa.Boolean(), nullable=False), sa.Column('suspended', sa.Boolean(), nullable=False),
        sa.Column('subscribers', sa.Integer(), nullable=False), sa.Column('posts', sa.Integer(), nullable=False),
        sa.Column('last_post_at', sa.BigInteger(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_hush_channels_owner_id', 'hush_channels', ['owner_id'])
    op.create_index('ix_hush_channels_public_subs', 'hush_channels', ['public', 'subscribers'])
    op.create_table('hush_channel_subs',
        sa.Column('channel_id', sa.String(length=40), sa.ForeignKey('hush_channels.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('muted', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('channel_id', 'user_id'))
    op.create_index('ix_hush_channel_subs_user_id', 'hush_channel_subs', ['user_id'])
    op.create_table('hush_channel_posts',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('channel_id', sa.String(length=40), sa.ForeignKey('hush_channels.id', ondelete='CASCADE'), nullable=False),
        sa.Column('text', sa.Text(), nullable=False), sa.Column('media_url', sa.String(length=120), nullable=True),
        sa.Column('reactions', sa.JSON(), nullable=False), sa.Column('deleted', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('edited_at', sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_hush_channel_posts_channel_at', 'hush_channel_posts', ['channel_id', 'at'])
    op.create_table('hush_channel_reactions',
        sa.Column('post_id', sa.String(length=40), sa.ForeignKey('hush_channel_posts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('emoji', sa.String(length=12), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('post_id', 'user_id'))


def downgrade() -> None:
    op.drop_table('hush_channel_reactions')
    op.drop_index('ix_hush_channel_posts_channel_at', table_name='hush_channel_posts'); op.drop_table('hush_channel_posts')
    op.drop_index('ix_hush_channel_subs_user_id', table_name='hush_channel_subs'); op.drop_table('hush_channel_subs')
    op.drop_index('ix_hush_channels_public_subs', table_name='hush_channels'); op.drop_index('ix_hush_channels_owner_id', table_name='hush_channels'); op.drop_table('hush_channels')
