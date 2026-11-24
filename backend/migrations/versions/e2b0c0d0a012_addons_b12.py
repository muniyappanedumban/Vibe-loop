"""addons batch 12 (Glow): Fit Check, Study Notes Exchange, Pet Corner, Local Deals Board, Daily Doodle Prompt, Creator Milestones

Revision ID: e2b0c0d0a012
Revises: e2b0c0d0a011
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a012'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a011'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _u(col='user_id'): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
def _fk(col, table): return sa.Column(col, sa.String(40), sa.ForeignKey(f'{table}.id', ondelete='CASCADE'), nullable=False, index=True)
def _at(index=False): return sa.Column('at', sa.BigInteger(), nullable=False, index=index)

def upgrade() -> None:
    op.create_table('b12_fits', _id(), _u(), sa.Column('media_url', sa.String(200), nullable=False),
                    sa.Column('caption', sa.String(200), nullable=False), sa.Column('items', sa.JSON(), nullable=False), _at(True))
    op.create_table('b12_fit_ratings', _id(), _fk('fit_id', 'b12_fits'), _u(), sa.Column('style', sa.Integer(), nullable=False),
                    sa.Column('colour', sa.Integer(), nullable=False), sa.Column('vibe', sa.Integer(), nullable=False), _at(),
                    sa.UniqueConstraint('fit_id', 'user_id', name='uq_b12_fit_rating_user'))
    op.create_table('b12_notes', _id(), _u(), sa.Column('title', sa.String(100), nullable=False), sa.Column('subject', sa.String(40), nullable=False, index=True),
                    sa.Column('text', sa.Text(), nullable=False), sa.Column('upvotes', sa.JSON(), nullable=False), _at(True))
    op.create_table('b12_note_saves', _id(), _fk('note_id', 'b12_notes'), _u(), _at(),
                    sa.UniqueConstraint('note_id', 'user_id', name='uq_b12_note_save_user'))
    op.create_table('b12_pets', _id(), _u('owner_id'), sa.Column('name', sa.String(40), nullable=False), sa.Column('species', sa.String(12), nullable=False),
                    sa.Column('bio', sa.String(300), nullable=False), sa.Column('media_url', sa.String(200), nullable=True), _at(True))
    op.create_table('b12_pet_follows', _id(), _fk('pet_id', 'b12_pets'), _u(), _at(),
                    sa.UniqueConstraint('pet_id', 'user_id', name='uq_b12_pet_follow_user'))
    op.create_table('b12_pet_likes', _id(), _fk('pet_id', 'b12_pets'), _u(), _at(True),
                    sa.UniqueConstraint('pet_id', 'user_id', name='uq_b12_pet_like_user'))
    op.create_table('b12_deals', _id(), _u(), sa.Column('shop', sa.String(80), nullable=False), sa.Column('text', sa.String(300), nullable=False),
                    sa.Column('area', sa.String(60), nullable=False, index=True), sa.Column('expires_at', sa.BigInteger(), nullable=False, index=True),
                    sa.Column('upvotes', sa.JSON(), nullable=False), sa.Column('hidden', sa.Boolean(), nullable=False), _at(True))
    op.create_table('b12_deal_reports', _id(), _fk('deal_id', 'b12_deals'), _u(), sa.Column('reason', sa.String(20), nullable=False), _at(),
                    sa.UniqueConstraint('deal_id', 'user_id', name='uq_b12_deal_report_user'))
    op.create_table('b12_doodle_words', sa.Column('day', sa.String(10), primary_key=True), sa.Column('word', sa.String(40), nullable=False),
                    sa.Column('set_by', sa.String(60), nullable=False), _at())
    op.create_table('b12_doodles', _id(), sa.Column('day', sa.String(10), nullable=False, index=True), _u(),
                    sa.Column('media_url', sa.String(200), nullable=False), sa.Column('caption', sa.String(140), nullable=False),
                    sa.Column('likes', sa.JSON(), nullable=False), _at(True), sa.UniqueConstraint('day', 'user_id', name='uq_b12_doodle_day_user'))
    op.create_table('b12_milestones', _id(), _u(), sa.Column('threshold', sa.Integer(), nullable=False), _at(True),
                    sa.UniqueConstraint('user_id', 'threshold', name='uq_b12_milestone_user_threshold'))
    op.create_table('b12_milestone_congrats', _id(), _fk('milestone_id', 'b12_milestones'), _u(), sa.Column('note', sa.String(140), nullable=False), _at(),
                    sa.UniqueConstraint('milestone_id', 'user_id', name='uq_b12_congrats_user'))

def downgrade() -> None:
    for t in ('b12_milestone_congrats', 'b12_milestones', 'b12_doodles', 'b12_doodle_words', 'b12_deal_reports', 'b12_deals',
              'b12_pet_likes', 'b12_pet_follows', 'b12_pets', 'b12_note_saves', 'b12_notes', 'b12_fit_ratings', 'b12_fits'):
        op.drop_table(t)
