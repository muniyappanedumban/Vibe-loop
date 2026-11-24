"""addons batch 17 (Hush): Silent Check, Shared Notes Pad, Group Anniversary, Poll of Plans

Revision ID: e2b0c0d0a017
Revises: e2b0c0d0a016
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a017'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a016'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _cv(unique=False): return sa.Column('conv_id', sa.String(40), nullable=False, index=True, unique=unique)
def _u(col='user_id', unique=False): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True, unique=unique)
def _at(index=False): return sa.Column('at', sa.BigInteger(), nullable=False, index=index)

def upgrade() -> None:
    op.create_table('b17_silent_checks', _id(), _u('asker_id'), _u('target_id'),
                    sa.Column('answer', sa.String(10), nullable=True), sa.Column('note', sa.String(140), nullable=False),
                    sa.Column('alerted', sa.JSON(), nullable=False), sa.Column('answered_at', sa.BigInteger(), nullable=True), _at(True))
    op.create_table('b17_help_contacts', _id(), _u(unique=True), sa.Column('contacts', sa.JSON(), nullable=False), _at())
    op.create_table('b17_note_pads', _id(), _cv(unique=True), sa.Column('text', sa.Text(), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
                    sa.Column('edited_by', sa.String(40), nullable=False), sa.Column('edited_at', sa.BigInteger(), nullable=False), _at(True))
    op.create_table('b17_anniv_reminders', _id(), _cv(), sa.Column('year', sa.Integer(), nullable=False), sa.Column('sent', sa.Integer(), nullable=False), _at(True),
                    sa.UniqueConstraint('conv_id', 'year', name='uq_b17_anniv_conv_year'))
    op.create_table('b17_anniv_mutes', _id(), _cv(), _u(), _at(), sa.UniqueConstraint('conv_id', 'user_id', name='uq_b17_anniv_mute'))
    op.create_table('b17_plan_polls', _id(), _cv(), _u('created_by'), sa.Column('title', sa.String(80), nullable=False),
                    sa.Column('place', sa.String(120), nullable=False), sa.Column('slots', sa.JSON(), nullable=False), sa.Column('ticks', sa.JSON(), nullable=False),
                    sa.Column('closed', sa.Boolean(), nullable=False), sa.Column('final_slot', sa.Integer(), nullable=True), _at(True))

def downgrade() -> None:
    for t in ('b17_plan_polls', 'b17_anniv_mutes', 'b17_anniv_reminders', 'b17_note_pads', 'b17_help_contacts', 'b17_silent_checks'): op.drop_table(t)
