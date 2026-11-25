"""echoes: 10-second voice reactions on posts

Revision ID: d8f2b3c4e5a6
Revises: c7e1a2b3d4f5
"""
from alembic import op
import sqlalchemy as sa

revision = 'd8f2b3c4e5a6'
down_revision = 'c7e1a2b3d4f5'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table('echoes',
        sa.Column('id', sa.String(40), primary_key=True),
        sa.Column('post_id', sa.String(40), sa.ForeignKey('posts.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('by', sa.String(40), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('url', sa.String(200), nullable=False), sa.Column('duration_sec', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('at', sa.BigInteger(), nullable=False))

def downgrade() -> None:
    op.drop_table('echoes')
