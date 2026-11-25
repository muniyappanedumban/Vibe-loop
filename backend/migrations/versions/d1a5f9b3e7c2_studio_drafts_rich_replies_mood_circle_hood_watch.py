"""studio: drafts, rich replies, mood circle, hood watch

Revision ID: d1a5f9b3e7c2
Revises: c9e4a8b2d6f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd1a5f9b3e7c2'
# Chained after vibeloop3's Ledger stack (#34 → #36 → #37); merge after #37.
down_revision: Union[str, Sequence[str], None] = 'c9e4a8b2d6f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Draftbox
    op.create_table('drafts',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('user_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('body', sa.JSON(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('device', sa.String(length=80), nullable=False),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_drafts_user_id', 'drafts', ['user_id'])
    op.create_index('ix_drafts_updated_at', 'drafts', ['updated_at'])
    # Rich Replies
    op.add_column('comments', sa.Column('media_url', sa.String(length=200), nullable=True))
    op.add_column('comments', sa.Column('moji', sa.Integer(), nullable=True))
    # Mood Circle
    op.add_column('statuses', sa.Column('audience_ids', sa.JSON(), nullable=True))
    op.add_column('statuses', sa.Column('hide_ids', sa.JSON(), nullable=True))
    op.create_table('mood_mutes',
        sa.Column('user_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('muted_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'muted_id'))
    # Hood Watch
    op.add_column('towns', sa.Column('rules', sa.Text(), nullable=True))
    op.add_column('towns', sa.Column('approval', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table('town_join_requests',
        sa.Column('town_id', sa.String(length=40), sa.ForeignKey('towns.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('town_id', 'user_id'))


def downgrade() -> None:
    op.drop_table('town_join_requests')
    op.drop_column('towns', 'approval')
    op.drop_column('towns', 'rules')
    op.drop_table('mood_mutes')
    op.drop_column('statuses', 'hide_ids')
    op.drop_column('statuses', 'audience_ids')
    op.drop_column('comments', 'moji')
    op.drop_column('comments', 'media_url')
    op.drop_index('ix_drafts_updated_at', table_name='drafts')
    op.drop_index('ix_drafts_user_id', table_name='drafts')
    op.drop_table('drafts')
