"""addons batch 14 (Hush): Night Owl Mode, Group Roles, Shared Shopping List, Polls with Deadlines, Voice Note Notes, Chat Streak

Revision ID: e2b0c0d0a014
Revises: e2b0c0d0a013
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a014'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a013'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _cv(**kw): return sa.Column('conv_id', sa.String(40), nullable=False, index=True, **kw)
def _u(col='user_id', **kw): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True, **kw)
def _at(): return sa.Column('at', sa.BigInteger(), nullable=False)

def upgrade() -> None:
    op.create_table('b14_night_owl', _id(), _u(unique=True), sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.true()),
                    sa.Column('start_min', sa.Integer(), nullable=False), sa.Column('end_min', sa.Integer(), nullable=False),
                    sa.Column('tz_offset', sa.Integer(), nullable=False, server_default='330'),
                    sa.Column('held', sa.Integer(), nullable=False, server_default='0'), sa.Column('held_since', sa.BigInteger(), nullable=True),
                    sa.Column('last_digest', sa.JSON(), nullable=False, server_default='{}'), _at())
    op.create_table('b14_group_roles', _id(), _cv(), _u(), sa.Column('label', sa.String(24), nullable=False), _u('assigned_by'), _at(),
                    sa.UniqueConstraint('conv_id', 'user_id', name='uq_b14_group_role'))
    op.create_table('b14_shop_items', _id(), _cv(), _u('added_by'), sa.Column('name', sa.String(60), nullable=False),
                    sa.Column('qty', sa.Integer(), nullable=False, server_default='1'), sa.Column('unit', sa.String(12), nullable=False, server_default=''),
                    sa.Column('bought_by', sa.String(40), nullable=True), sa.Column('bought_at', sa.BigInteger(), nullable=True), _at())
    op.create_table('b14_polls', _id(), _cv(), _u('created_by'), sa.Column('question', sa.String(140), nullable=False),
                    sa.Column('options', sa.JSON(), nullable=False, server_default='[]'), sa.Column('votes', sa.JSON(), nullable=False, server_default='{}'),
                    sa.Column('closes_at', sa.BigInteger(), nullable=False, index=True),
                    sa.Column('closed', sa.Boolean(), nullable=False, server_default=sa.false(), index=True),
                    sa.Column('result', sa.JSON(), nullable=False, server_default='{}'), sa.Column('summary_msg_id', sa.String(40), nullable=True), _at())
    op.create_table('b14_voice_notes', _id(),
                    sa.Column('msg_id', sa.String(40), sa.ForeignKey('chat_messages.id', ondelete='CASCADE'), nullable=False, unique=True, index=True),
                    _cv(), _u(), sa.Column('text', sa.String(1000), nullable=False), _at())
    op.create_table('b14_streak_bests', _id(), _cv(unique=True), sa.Column('best', sa.Integer(), nullable=False, server_default='0'),
                    sa.Column('best_end', sa.String(10), nullable=False, server_default=''),
                    sa.Column('current', sa.Integer(), nullable=False, server_default='0'), _at())

def downgrade() -> None:
    for t in ('b14_streak_bests', 'b14_voice_notes', 'b14_polls', 'b14_shop_items', 'b14_group_roles', 'b14_night_owl'): op.drop_table(t)
