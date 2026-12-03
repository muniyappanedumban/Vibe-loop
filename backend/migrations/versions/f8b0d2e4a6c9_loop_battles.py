"""Loop Battles (owner doc A/L3): loop_battles and loop_battle_votes. New tables only.

Revision ID: f8b0d2e4a6c9
Revises: d1e3f5a7b9c2 (vibeloop1 approved; vibeloop6 sets the final parent when folding)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f8b0d2e4a6c9'
down_revision: Union[str, Sequence[str], None] = 'd1e3f5a7b9c2'
branch_labels = None
depends_on = None

SIDES = (('a_user', 'users.id'), ('b_user', 'users.id'), ('a_post', 'posts.id'), ('b_post', 'posts.id'), ('a_loop', 'loops.id'), ('b_loop', 'loops.id'))


def upgrade() -> None:
    op.create_table('loop_battles', sa.Column('id', sa.String(40), primary_key=True),
        *(sa.Column(c, sa.String(40), sa.ForeignKey(t, ondelete='CASCADE'), nullable=False) for c, t in SIDES),
        sa.Column('status', sa.String(10), nullable=False), sa.Column('ends_at', sa.BigInteger(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.CheckConstraint('a_user <> b_user', name='ck_loop_battle_two_people'))
    for c in (*(c for c, _ in SIDES), 'ends_at'): op.create_index(f'ix_loop_battles_{c}', 'loop_battles', [c])
    op.create_table('loop_battle_votes',
        sa.Column('battle_id', sa.String(40), sa.ForeignKey('loop_battles.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('choice', sa.String(1), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_battle_votes_user_id', 'loop_battle_votes', ['user_id'])


def downgrade() -> None:
    op.drop_table('loop_battle_votes'); op.drop_table('loop_battles')
