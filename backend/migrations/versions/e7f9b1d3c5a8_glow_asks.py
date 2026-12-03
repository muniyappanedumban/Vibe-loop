"""V2 (vlq #349): F008 Questions + F012 Requests (glow_asks, glow_ask_votes); F003 LoopTrail + F011 Skill Journey
(glow_trails with kind trail|skill, glow_trail_progress).

Revision ID: e7f9b1d3c5a8
Revises: a44r44c0d1e2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e7f9b1d3c5a8'
down_revision: Union[str, Sequence[str], None] = 'a44r44c0d1e2'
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
    op.create_table('glow_trails',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('kind', sa.String(6), nullable=False), sa.Column('owner_id', sa.String(40), nullable=False),
        sa.Column('title', sa.String(80), nullable=False), sa.Column('about', sa.String(300), nullable=False), sa.Column('category', sa.String(30), nullable=False),
        sa.Column('items', sa.JSON(), nullable=False), sa.Column('visibility', sa.String(8), nullable=False), sa.Column('status', sa.String(8), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_glow_trails_owner', 'glow_trails', ['owner_id', 'kind'])
    op.create_table('glow_trail_progress',
        sa.Column('trail_id', sa.String(40), nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('done', sa.JSON(), nullable=False), sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('completed_at', sa.BigInteger(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('trail_id', 'user_id'))


def downgrade() -> None:
    op.drop_table('glow_trail_progress'); op.drop_index('ix_glow_trails_owner', table_name='glow_trails'); op.drop_table('glow_trails')
    op.drop_table('glow_ask_votes')
    op.drop_index('ix_glow_asks_author', table_name='glow_asks'); op.drop_index('ix_glow_asks_kind_creator', table_name='glow_asks'); op.drop_table('glow_asks')
