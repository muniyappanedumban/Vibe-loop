"""addons batch 10 (Glow): Sunrise Notes, Remix Relay, Neighbour Nod, Creator Polls Board, Compliment Cards, Event Countdowns

Revision ID: e2b0c0d0a010
Revises: f1a2b3c4d5e6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a010'
down_revision: Union[str, Sequence[str], None] = 'f1a2b3c4d5e6'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _u(col='user_id', **kw): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True, **kw)
def _at(): return sa.Column('at', sa.BigInteger(), nullable=False, index=True)

def upgrade() -> None:
    op.create_table('b10_sunrise_notes', _id(), _u(), sa.Column('text', sa.String(200), nullable=False),
                    sa.Column('show_at', sa.BigInteger(), nullable=False, index=True), sa.Column('hide_at', sa.BigInteger(), nullable=False, index=True), _at())
    op.create_table('b10_relays', _id(), _u('owner_id'), sa.Column('title', sa.String(80), nullable=False), sa.Column('max_links', sa.Integer(), nullable=False),
                    sa.Column('status', sa.String(10), nullable=False, index=True), _at())
    op.create_table('b10_relay_links', _id(),
                    sa.Column('relay_id', sa.String(40), sa.ForeignKey('b10_relays.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), sa.Column('position', sa.Integer(), nullable=False), sa.Column('line', sa.String(200), nullable=False), _at(),
                    sa.UniqueConstraint('relay_id', 'position', name='uq_b10_relay_pos'), sa.UniqueConstraint('relay_id', 'user_id', name='uq_b10_relay_user'))
    op.create_table('b10_nod_areas', _id(), _u(unique=True), sa.Column('area', sa.String(60), nullable=False),
                    sa.Column('area_key', sa.String(60), nullable=False, index=True), _at())
    op.create_table('b10_nods', _id(), _u('from_id'), _u('to_id'), sa.Column('area_key', sa.String(60), nullable=False), _at(),
                    sa.UniqueConstraint('from_id', 'to_id', name='uq_b10_nod_pair'))
    op.create_table('b10_poll_questions', _id(), _u('creator_id'), sa.Column('question', sa.String(200), nullable=False),
                    sa.Column('options', sa.JSON(), nullable=False), sa.Column('votes', sa.JSON(), nullable=False),
                    sa.Column('status', sa.String(10), nullable=False), sa.Column('outcome', sa.String(300), nullable=False),
                    sa.Column('closed_at', sa.BigInteger(), nullable=True), _at())
    op.create_index('ix_b10_pollq_creator_status', 'b10_poll_questions', ['creator_id', 'status'])
    op.create_table('b10_compliment_cards', _id(), _u('from_id'), _u('to_id'), sa.Column('template', sa.String(20), nullable=False),
                    sa.Column('message', sa.String(200), nullable=False), sa.Column('status', sa.String(10), nullable=False, index=True),
                    sa.Column('decided_at', sa.BigInteger(), nullable=True), _at())
    op.create_table('b10_countdowns', _id(), _u('owner_id'), sa.Column('title', sa.String(80), nullable=False),
                    sa.Column('event_at', sa.BigInteger(), nullable=False, index=True), sa.Column('subscribers', sa.JSON(), nullable=False),
                    sa.Column('reminded', sa.Boolean(), nullable=False), _at())

def downgrade() -> None:
    op.drop_index('ix_b10_pollq_creator_status', table_name='b10_poll_questions')
    for t in ('b10_countdowns', 'b10_compliment_cards', 'b10_poll_questions', 'b10_nods', 'b10_nod_areas', 'b10_relay_links', 'b10_relays', 'b10_sunrise_notes'):
        op.drop_table(t)
