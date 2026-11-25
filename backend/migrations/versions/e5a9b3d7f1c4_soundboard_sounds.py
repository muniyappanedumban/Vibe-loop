"""soundboard: sounds catalogue + post_sounds

Revision ID: e5a9b3d7f1c4
Revises: d4f8a2c6e0b3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e5a9b3d7f1c4'
down_revision: Union[str, Sequence[str], None] = 'd4f8a2c6e0b3'  # Pulse Signals
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('sounds',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('title', sa.String(length=80), nullable=False),
        sa.Column('artist', sa.String(length=80), nullable=False, server_default=''),
        sa.Column('url', sa.String(length=120), nullable=False),
        sa.Column('duration_sec', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('cover_url', sa.String(length=120), nullable=True),
        sa.Column('genre', sa.String(length=30), nullable=False, server_default=''),
        sa.Column('source', sa.String(length=12), nullable=False, server_default='original'),
        sa.Column('status', sa.String(length=10), nullable=False, server_default='active'),
        sa.Column('uses', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_by', sa.String(length=40), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_sounds_status_uses', 'sounds', ['status', 'uses'])
    op.create_index('ix_sounds_created_by', 'sounds', ['created_by'])
    op.create_table('post_sounds',
        sa.Column('post_id', sa.String(length=40), sa.ForeignKey('posts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sound_id', sa.String(length=40), sa.ForeignKey('sounds.id'), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('post_id'))
    op.create_index('ix_post_sounds_sound_id', 'post_sounds', ['sound_id'])


def downgrade() -> None:
    op.drop_index('ix_post_sounds_sound_id', table_name='post_sounds')
    op.drop_table('post_sounds')
    op.drop_index('ix_sounds_created_by', table_name='sounds')
    op.drop_index('ix_sounds_status_uses', table_name='sounds')
    op.drop_table('sounds')
