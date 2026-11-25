"""comments v2 (edit, pin), mood viewers + reactions, town bans

Revision ID: c7e1a2b3d4f5
Revises: b5d2e8f1a9c3
"""
from alembic import op
import sqlalchemy as sa

revision = 'c7e1a2b3d4f5'
down_revision = 'b5d2e8f1a9c3'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('comments', sa.Column('edited_at', sa.BigInteger(), nullable=True))
    op.add_column('comments', sa.Column('pinned', sa.Boolean(), nullable=False, server_default='false'))
    op.create_table('status_views',
        sa.Column('status_id', sa.String(40), sa.ForeignKey('statuses.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('viewer_id', sa.String(40), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('moji', sa.Integer(), nullable=True))
    op.create_table('town_bans',
        sa.Column('town_id', sa.String(40), sa.ForeignKey('towns.id'), primary_key=True),
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('by', sa.String(40), nullable=False), sa.Column('reason', sa.String(200), nullable=False, server_default=''),
        sa.Column('at', sa.BigInteger(), nullable=False))

def downgrade() -> None:
    op.drop_table('town_bans'); op.drop_table('status_views')
    op.drop_column('comments', 'pinned'); op.drop_column('comments', 'edited_at')
