"""addons batch 13 (Glow): Curious Corner, Wander Lists, Tongue Swap, Lend-a-Hand

Revision ID: e2b0c0d0a013
Revises: e2b0c0d0a012
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a013'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a012'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _u(col='user_id', unique=False): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True, unique=unique)
def _at(): return sa.Column('at', sa.BigInteger(), nullable=False, index=True)
def _json(col): return sa.Column(col, sa.JSON(), nullable=False)

def upgrade() -> None:
    op.create_table('b13_questions', _id(), _u(), sa.Column('title', sa.String(140), nullable=False), sa.Column('body', sa.String(1000), nullable=False),
                    _json('tags'), sa.Column('best_answer_id', sa.String(40), nullable=True), _at())
    op.create_table('b13_answers', _id(), sa.Column('question_id', sa.String(40), sa.ForeignKey('b13_questions.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), sa.Column('text', sa.String(1000), nullable=False), _json('upvotes'), _at(),
                    sa.UniqueConstraint('question_id', 'user_id', name='uq_b13_answer_q_user'))
    op.create_table('b13_guides', _id(), _u(), sa.Column('title', sa.String(80), nullable=False), sa.Column('city', sa.String(60), nullable=False, index=True),
                    sa.Column('blurb', sa.String(300), nullable=False), _json('stops'), _json('followers'),
                    sa.Column('updated_at', sa.BigInteger(), nullable=False), _at())
    op.create_table('b13_lang_profiles', _id(), _u(unique=True), _json('speaks'), _json('learning'), sa.Column('note', sa.String(200), nullable=False),
                    sa.Column('open', sa.Boolean(), nullable=False), _at())
    op.create_table('b13_lang_requests', _id(), _u('from_id'), _u('to_id'), sa.Column('message', sa.String(200), nullable=False),
                    sa.Column('status', sa.String(10), nullable=False, index=True), _at(),
                    sa.UniqueConstraint('from_id', 'to_id', name='uq_b13_lang_req_pair'))
    op.create_table('b13_needs', _id(), _u(), sa.Column('cause', sa.String(20), nullable=False, index=True), sa.Column('title', sa.String(80), nullable=False),
                    sa.Column('place', sa.String(120), nullable=False), sa.Column('details', sa.String(500), nullable=False),
                    sa.Column('starts_at', sa.BigInteger(), nullable=False, index=True), sa.Column('slots', sa.Integer(), nullable=False),
                    sa.Column('status', sa.String(10), nullable=False, index=True), _at())
    op.create_table('b13_signups', _id(), sa.Column('need_id', sa.String(40), sa.ForeignKey('b13_needs.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), sa.Column('note', sa.String(140), nullable=False), sa.Column('status', sa.String(10), nullable=False), _at(),
                    sa.UniqueConstraint('need_id', 'user_id', name='uq_b13_signup_need_user'))

def downgrade() -> None:
    for t in ('b13_signups', 'b13_needs', 'b13_lang_requests', 'b13_lang_profiles', 'b13_guides', 'b13_answers', 'b13_questions'):
        op.drop_table(t)
