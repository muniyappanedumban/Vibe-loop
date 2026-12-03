"""R155: shared sessions of the Hush & Glow modules (all OFF). Three new tables; nothing that exists changes.

Revision ID: f0a2b4c6d8e1
Revises: c7d9e1f3a5b8 (ID from vibeloop1. Goes after e9f1a3b5c7d0 once that one is in the base)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f0a2b4c6d8e1'
down_revision: Union[str, Sequence[str], None] = 'c7d9e1f3a5b8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    s = lambda n: sa.String(n)      # noqa: E731
    op.create_table('loop_sessions',
        sa.Column('id', s(40), primary_key=True), sa.Column('module', s(20), nullable=False), sa.Column('side', s(5), nullable=False),
        sa.Column('host_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('title', s(80), nullable=False), sa.Column('about', s(600), nullable=False),
        sa.Column('kind', s(20), nullable=False), sa.Column('how', s(10), nullable=False), sa.Column('area', s(60), nullable=False), sa.Column('place', s(200), nullable=False),
        sa.Column('starts_at', sa.BigInteger(), nullable=False), sa.Column('minutes', sa.Integer(), nullable=False), sa.Column('seats', sa.Integer(), nullable=False),
        sa.Column('status', s(10), nullable=False), sa.Column('conv_id', s(40), nullable=True), sa.Column('reminded', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_sessions_host_id', 'loop_sessions', ['host_id'])
    op.create_index('ix_loop_sessions_list', 'loop_sessions', ['module', 'side', 'status', 'starts_at'])
    op.create_index('ix_loop_sessions_due', 'loop_sessions', ['status', 'starts_at'])
    op.create_table('loop_session_people',
        sa.Column('session_id', s(40), sa.ForeignKey('loop_sessions.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('status', s(10), nullable=False), sa.Column('note', s(200), nullable=False), sa.Column('rating', sa.Integer(), nullable=True),
        sa.Column('feedback', s(400), nullable=False), sa.Column('attended', sa.Boolean(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_session_people_user_id', 'loop_session_people', ['user_id'])
    op.create_table('loop_session_items',
        sa.Column('id', s(40), primary_key=True), sa.Column('session_id', s(40), sa.ForeignKey('loop_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True), sa.Column('text', s(300), nullable=False),
        sa.Column('done', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_session_items_session_id', 'loop_session_items', ['session_id']); op.create_index('ix_loop_session_items_user_id', 'loop_session_items', ['user_id'])


def downgrade() -> None:
    op.drop_table('loop_session_items'); op.drop_table('loop_session_people'); op.drop_table('loop_sessions')
