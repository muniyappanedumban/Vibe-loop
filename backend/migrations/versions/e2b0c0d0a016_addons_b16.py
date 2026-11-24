"""addons batch 16 (Hush): Recipe Swap Chat, Workout Log Pair, Packing Kits, Mood Weather, Question of the Night, Lost & Found Board

Revision ID: e2b0c0d0a016
Revises: e2b0c0d0a015
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2b0c0d0a016'
down_revision: Union[str, Sequence[str], None] = 'e2b0c0d0a015'
branch_labels = None
depends_on = None

def _id(): return sa.Column('id', sa.String(40), primary_key=True)
def _cv(): return sa.Column('conv_id', sa.String(40), nullable=False, index=True)
def _u(col='user_id'): return sa.Column(col, sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
def _at(index=True): return sa.Column('at', sa.BigInteger(), nullable=False, index=index)
def _s(name, n, **kw): return sa.Column(name, sa.String(n), nullable=False, **kw)
def _i(name): return sa.Column(name, sa.Integer(), nullable=False)
def _j(name): return sa.Column(name, sa.JSON(), nullable=False)

def upgrade() -> None:
    op.create_table('b16_recipe_cards', _id(), _cv(), _u(), _s('source_id', 40), _s('title', 80), _i('minutes'), _i('servings'),
                    _j('ingredients'), _j('steps'), _s('note', 140), _at())
    op.create_table('b16_recipe_keeps', sa.Column('card_id', sa.String(40), sa.ForeignKey('b16_recipe_cards.id', ondelete='CASCADE'), primary_key=True),
                    sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True, index=True), _at(False))
    op.create_table('b16_workouts', _id(), _cv(), _u(), _s('kind', 20), _i('minutes'), _s('day', 10, index=True), _s('note', 100), _at())
    op.create_table('b16_workout_nudges', _id(), _cv(), _u('from_id'), _u('to_id'), _at())
    op.create_table('b16_pack_templates', _id(), _u(), _s('name', 60), _j('items'), _i('uses'), _at())
    op.create_table('b16_pack_lists', _id(), _cv(), _u('created_by'), _s('template_id', 40), _s('title', 80), _j('items'), _at())
    op.create_table('b16_mood_weather', _id(), _cv(), _u(), _s('day', 10, index=True), _s('sky', 10), _s('note', 100), _at(),
                    sa.UniqueConstraint('conv_id', 'user_id', 'day', name='uq_b16_weather_day'))
    op.create_table('b16_night_questions', _id(), _s('text', 160), _u('created_by'), _at(False))
    op.create_table('b16_nights', _id(), _cv(), _s('night', 10, index=True), _s('question', 160), _j('answers'), _at(),
                    sa.UniqueConstraint('conv_id', 'night', name='uq_b16_night_conv'))
    op.create_table('b16_lost_items', _id(), _cv(), _u(), _s('kind', 5), _s('item', 80), _s('details', 280), _s('place', 80), _j('seen_by'),
                    sa.Column('resolved', sa.Boolean(), nullable=False), _s('resolution', 140), sa.Column('resolved_at', sa.BigInteger(), nullable=True), _at())

def downgrade() -> None:
    for t in ('b16_lost_items', 'b16_nights', 'b16_night_questions', 'b16_mood_weather', 'b16_pack_lists', 'b16_pack_templates',
              'b16_workout_nudges', 'b16_workouts', 'b16_recipe_keeps', 'b16_recipe_cards'):
        op.drop_table(t)
