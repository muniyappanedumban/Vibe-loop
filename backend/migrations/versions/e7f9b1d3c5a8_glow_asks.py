"""V2 F008 Community Questions + F012 Creator Requests (vlq #349): one table for both, plus one vote per person.

Revision ID: e7f9b1d3c5a8
Revises: d2a4b6c8e0f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e7f9b1d3c5a8'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('glow_asks',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('author_id', sa.String(40), nullable=False), sa.Column('creator_id', sa.String(40), nullable=True),
        sa.Column('text', sa.String(500), nullable=False), sa.Column('status', sa.String(10), nullable=False),
        sa.Column('answer_post_id', sa.String(40), nullable=True), sa.Column('votes', sa.Integer(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_glow_asks_kind_creator', 'glow_asks', ['kind', 'creator_id', 'status'])
    op.create_index('ix_glow_asks_author', 'glow_asks', ['author_id', 'at'])
    op.create_table('glow_ask_votes',
        sa.Column('ask_id', sa.String(40), nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('ask_id', 'user_id'))


def downgrade() -> None:
    op.drop_table('glow_ask_votes')
    op.drop_index('ix_glow_asks_author', table_name='glow_asks'); op.drop_index('ix_glow_asks_kind_creator', table_name='glow_asks'); op.drop_table('glow_asks')
