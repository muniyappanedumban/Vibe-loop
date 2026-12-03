"""Audit B-33: meetings, meeting_participants (official meetings). New tables only.

Revision ID: c7d9e1f3a5b8
Revises: a5b7c9d1e3f6 (vibeloop8; ID from vibeloop1. Goes after a5b7c9d1e3f6 once that one is in the base)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7d9e1f3a5b8'
down_revision: Union[str, Sequence[str], None] = 'a5b7c9d1e3f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    S, B, C = sa.String, sa.BigInteger, sa.Column
    op.create_table('meetings', C('id', S(40), primary_key=True), C('code', S(16), nullable=False, unique=True),
        C('host_id', S(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), C('kind', S(12), nullable=False), C('title', S(120), nullable=False), C('agenda', sa.Text(), nullable=False),
        C('starts_at', B(), nullable=False), C('duration_min', sa.Integer(), nullable=False), C('mode', S(10), nullable=False), C('place', S(300), nullable=False), C('application_id', S(40), nullable=True),
        C('status', S(12), nullable=False), C('recording', sa.Boolean(), nullable=False), C('minutes', sa.Text(), nullable=False), C('action_items', sa.JSON(), nullable=False),
        C('reminded', sa.Boolean(), nullable=False), C('pruned', sa.Boolean(), nullable=False), C('at', B(), nullable=False), C('updated_at', B(), nullable=False))
    for c in ('host_id', 'starts_at', 'application_id'): op.create_index(f'ix_meetings_{c}', 'meetings', [c])
    op.create_table('meeting_participants', C('meeting_id', S(40), sa.ForeignKey('meetings.id', ondelete='CASCADE'), primary_key=True),
        C('user_id', S(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True), C('role', S(10), nullable=False), C('response', S(10), nullable=False), C('proposed_at', B(), nullable=True),
        C('recording_consent', sa.Boolean(), nullable=True), C('attended', sa.Boolean(), nullable=True), C('joined_at', B(), nullable=True), C('feedback', sa.JSON(), nullable=True))
    op.create_index('ix_meeting_participants_user_id', 'meeting_participants', ['user_id'])


def downgrade() -> None:
    op.drop_table('meeting_participants'); op.drop_table('meetings')
