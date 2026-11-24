"""addons batch 11 (Glow): Playlist Pins, Two-Truths Game, Bucket Board, Throwback Thursday, Vibe Swap, Shoutout Swap

Revision ID: e2b0c0d0a011
Revises: e2b0c0d0a010
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a011'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a010'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _u(col='user_id'): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
def _at(): return sa.Column('at', sa.BigInteger(), nullable=False, index=True)
def _json(name): return sa.Column(name, sa.JSON(), nullable=False)

def upgrade() -> None:
    op.create_table('b11_pins', _id(), _u(), sa.Column('url', sa.String(300), nullable=False), sa.Column('title', sa.String(100), nullable=False),
                    sa.Column('artist', sa.String(80), nullable=False), sa.Column('mood', sa.String(20), nullable=False, index=True),
                    sa.Column('note', sa.String(140), nullable=False), _at())
    op.create_table('b11_pin_saves', _id(), sa.Column('pin_id', sa.String(40), sa.ForeignKey('b11_pins.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), _at(), sa.UniqueConstraint('pin_id', 'user_id', name='uq_b11_pin_save'))
    op.create_table('b11_truth_games', _id(), _u('author_id'), _json('statements'), sa.Column('lie', sa.Integer(), nullable=False),
                    sa.Column('revealed', sa.Boolean(), nullable=False), sa.Column('revealed_at', sa.BigInteger(), nullable=True), _at())
    op.create_table('b11_truth_guesses', _id(), sa.Column('game_id', sa.String(40), sa.ForeignKey('b11_truth_games.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), sa.Column('pick', sa.Integer(), nullable=False), _at(), sa.UniqueConstraint('game_id', 'user_id', name='uq_b11_truth_guess'))
    op.create_table('b11_bucket_items', _id(), _u(), sa.Column('text', sa.String(120), nullable=False), sa.Column('done_at', sa.BigInteger(), nullable=True),
                    sa.Column('photo_url', sa.String(200), nullable=True), _json('metoo'), _at())
    op.create_table('b11_throwback_prompts', _id(), sa.Column('week', sa.String(8), nullable=False, unique=True), sa.Column('text', sa.String(140), nullable=False),
                    sa.Column('opens_at', sa.BigInteger(), nullable=False, index=True), sa.Column('created_by', sa.String(60), nullable=False), _at())
    op.create_table('b11_throwback_entries', _id(), sa.Column('prompt_id', sa.String(40), sa.ForeignKey('b11_throwback_prompts.id', ondelete='CASCADE'), nullable=False, index=True),
                    _u(), sa.Column('post_id', sa.String(40), sa.ForeignKey('posts.id', ondelete='CASCADE'), nullable=False, index=True),
                    sa.Column('caption', sa.String(200), nullable=False), _at(), sa.UniqueConstraint('prompt_id', 'user_id', name='uq_b11_throwback_entry'))
    op.create_table('b11_swap_optins', _id(), _u(), sa.Column('month', sa.String(7), nullable=False, index=True), _at(),
                    sa.UniqueConstraint('user_id', 'month', name='uq_b11_swap_optin'))
    op.create_table('b11_swap_pairs', _id(), sa.Column('month', sa.String(7), nullable=False, index=True), _u('a_id'), _u('b_id'),
                    _json('rec_a'), _json('rec_b'), _at())
    op.create_table('b11_shoutouts', _id(), _u('from_id'), _u('to_id'), sa.Column('note', sa.String(200), nullable=False),
                    sa.Column('status', sa.String(10), nullable=False, index=True), _json('done_by'),
                    sa.Column('updated_at', sa.BigInteger(), nullable=False), _at())

def downgrade() -> None:
    for t in ('b11_shoutouts', 'b11_swap_pairs', 'b11_swap_optins', 'b11_throwback_entries', 'b11_throwback_prompts',
              'b11_bucket_items', 'b11_truth_guesses', 'b11_truth_games', 'b11_pin_saves', 'b11_pins'):
        op.drop_table(t)
