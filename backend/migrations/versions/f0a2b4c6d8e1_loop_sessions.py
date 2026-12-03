"""R155: shared sessions and posts of the Hush & Glow modules (all OFF). Fourteen new tables; nothing that exists changes.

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
        sa.Column('status', s(10), nullable=False), sa.Column('conv_id', s(40), nullable=True), sa.Column('reminded', sa.Boolean(), nullable=False), sa.Column('alerted', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_sessions_new', 'loop_sessions', ['at'], postgresql_where=sa.text('alerted = false'))
    op.create_index('ix_loop_sessions_host_id', 'loop_sessions', ['host_id'])
    op.create_index('ix_loop_sessions_list', 'loop_sessions', ['module', 'side', 'status', 'starts_at'])
    op.create_index('ix_loop_sessions_due', 'loop_sessions', ['status', 'starts_at'])
    op.create_table('loop_session_people',
        sa.Column('session_id', s(40), sa.ForeignKey('loop_sessions.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('status', s(10), nullable=False), sa.Column('note', s(200), nullable=False), sa.Column('rating', sa.Integer(), nullable=True),
        sa.Column('feedback', s(400), nullable=False), sa.Column('swap', sa.Boolean(), nullable=False), sa.Column('attended', sa.Boolean(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_session_people_user_id', 'loop_session_people', ['user_id'])
    op.create_table('loop_session_items',
        sa.Column('id', s(40), primary_key=True), sa.Column('session_id', s(40), sa.ForeignKey('loop_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True), sa.Column('text', s(300), nullable=False),
        sa.Column('done', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_session_items_session_id', 'loop_session_items', ['session_id']); op.create_index('ix_loop_session_items_user_id', 'loop_session_items', ['user_id'])
    op.create_table('loop_alerts',
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True), sa.Column('module', s(20), primary_key=True),
        sa.Column('area', s(60), nullable=False), sa.Column('last_at', sa.BigInteger(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_alerts_due', 'loop_alerts', ['module', 'last_at']); op.create_index('ix_loop_alerts_area', 'loop_alerts', ['module', sa.text('lower(area)'), 'last_at'])
    op.create_table('loop_quizzes',
        sa.Column('id', s(40), primary_key=True), sa.Column('session_id', s(40), sa.ForeignKey('loop_sessions.id', ondelete='CASCADE'), nullable=False), sa.Column('host_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('q', s(200), nullable=False), sa.Column('options', sa.JSON(), nullable=False), sa.Column('correct', sa.Integer(), nullable=False), sa.Column('status', s(8), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_quizzes_session_id', 'loop_quizzes', ['session_id']); op.create_index('ix_loop_quizzes_host_id', 'loop_quizzes', ['host_id'])
    op.create_table('loop_quiz_answers',
        sa.Column('quiz_id', s(40), sa.ForeignKey('loop_quizzes.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('choice', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_quiz_answers_user_id', 'loop_quiz_answers', ['user_id'])
    op.create_table('loop_posts',
        sa.Column('id', s(40), primary_key=True), sa.Column('module', s(20), nullable=False), sa.Column('side', s(5), nullable=False), sa.Column('type', s(8), nullable=False), sa.Column('kind', s(20), nullable=False),
        sa.Column('owner_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('title', s(80), nullable=False), sa.Column('about', s(600), nullable=False),
        sa.Column('area', s(60), nullable=False), sa.Column('price', sa.Integer(), nullable=True), sa.Column('photo', s(200), nullable=True), sa.Column('options', sa.JSON(), nullable=False), sa.Column('status', s(8), nullable=False),
        sa.Column('chosen_id', s(40), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True), sa.Column('expires_at', sa.BigInteger(), nullable=False), sa.Column('alerted', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_posts_new', 'loop_posts', ['at'], postgresql_where=sa.text('alerted = false'))
    for c in ('owner_id', 'chosen_id'): op.create_index(f'ix_loop_posts_{c}', 'loop_posts', [c])
    op.create_index('ix_loop_posts_list', 'loop_posts', ['module', 'side', 'status', 'at']); op.create_index('ix_loop_posts_due', 'loop_posts', ['status', 'expires_at'])
    op.create_table('loop_post_replies',
        sa.Column('post_id', s(40), sa.ForeignKey('loop_posts.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('status', s(8), nullable=False), sa.Column('text', s(300), nullable=False), sa.Column('amount', sa.Integer(), nullable=True), sa.Column('confirmed', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_post_replies_user_id', 'loop_post_replies', ['user_id'])
    op.create_table('loop_post_comments',
        sa.Column('id', s(40), primary_key=True), sa.Column('post_id', s(40), sa.ForeignKey('loop_posts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('text', s(300), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_post_comments_user_id', 'loop_post_comments', ['user_id']); op.create_index('ix_loop_post_comments_list', 'loop_post_comments', ['post_id', 'at'])

    op.create_table('loop_records',
        sa.Column('id', s(40), primary_key=True), sa.Column('module', s(20), nullable=False), sa.Column('conv_id', s(40), nullable=False),
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('title', s(120), nullable=False), sa.Column('about', s(600), nullable=False),
        sa.Column('status', s(8), nullable=False), sa.Column('due_at', sa.BigInteger(), nullable=True), sa.Column('reminded', sa.Boolean(), nullable=False), sa.Column('file_id', s(40), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_records_user_id', 'loop_records', ['user_id'])
    op.create_index('ix_loop_records_chat', 'loop_records', ['conv_id', 'module', 'at']); op.create_index('ix_loop_records_due', 'loop_records', ['status', 'due_at'])
    op.create_table('loop_record_people',
        sa.Column('record_id', s(40), sa.ForeignKey('loop_records.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('step', sa.Integer(), nullable=False), sa.Column('status', s(8), nullable=False), sa.Column('text', s(300), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_record_people_user_id', 'loop_record_people', ['user_id'])

    op.create_table('loop_help_answers',
        sa.Column('check_id', s(40), sa.ForeignKey('b17_silent_checks.id', ondelete='CASCADE'), primary_key=True), sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('status', s(8), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_help_answers_user_id', 'loop_help_answers', ['user_id'])
    op.create_table('loop_queues',
        sa.Column('id', s(40), primary_key=True), sa.Column('owner_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('title', s(80), nullable=False), sa.Column('area', s(60), nullable=False),
        sa.Column('open', sa.Boolean(), nullable=False), sa.Column('most', sa.Integer(), nullable=False), sa.Column('last', sa.Integer(), nullable=False), sa.Column('stopped', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_queues_owner_id', 'loop_queues', ['owner_id'])
    op.create_table('loop_tickets',
        sa.Column('id', s(40), primary_key=True), sa.Column('queue_id', s(40), sa.ForeignKey('loop_queues.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', s(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('number', sa.Integer(), nullable=False), sa.Column('status', s(8), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_loop_tickets_user_id', 'loop_tickets', ['user_id']); op.create_index('ix_loop_tickets_line', 'loop_tickets', ['queue_id', 'status', 'number'])


def downgrade() -> None:
    op.drop_table('loop_tickets'); op.drop_table('loop_queues'); op.drop_table('loop_help_answers')
    op.drop_table('loop_record_people'); op.drop_table('loop_records')
    op.drop_table('loop_post_comments'); op.drop_table('loop_post_replies'); op.drop_table('loop_posts')
    op.drop_table('loop_alerts'); op.drop_table('loop_quiz_answers'); op.drop_table('loop_quizzes')
    op.drop_table('loop_session_items'); op.drop_table('loop_session_people'); op.drop_table('loop_sessions')
