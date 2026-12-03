"""blink chains (sparks.chain_id/chain_open) + canvas posts (posts.canvas)

Revision ID: e9a3c4d5f6b7
Revises: d8f2b3c4e5a6
"""
from alembic import op
import sqlalchemy as sa

revision = 'e9a3c4d5f6b7'
down_revision = 'd8f2b3c4e5a6'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('sparks', sa.Column('chain_id', sa.String(40), nullable=True))
    op.create_index('ix_sparks_chain_id', 'sparks', ['chain_id'])
    op.add_column('sparks', sa.Column('chain_open', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('posts', sa.Column('canvas', sa.JSON(), nullable=True))

def downgrade() -> None:
    op.drop_column('posts', 'canvas'); op.drop_column('sparks', 'chain_open')
    op.drop_index('ix_sparks_chain_id', 'sparks'); op.drop_column('sparks', 'chain_id')
