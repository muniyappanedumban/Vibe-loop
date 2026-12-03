"""search history + pg_trgm, wellbeing, copyright notices, Blink stickers

Revision ID: b2d6f0a4c8e1
Revises: a1c5e9b3d7f2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b2d6f0a4c8e1'
down_revision: Union[str, Sequence[str], None] = 'a1c5e9b3d7f2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Typo-tolerant search. Needs CREATE privilege on the database (RDS: rds_superuser). Search falls back to substring
    # matching when the extension is missing, so a failure here must not block the rest of the migration.
    op.execute("DO $$ BEGIN CREATE EXTENSION IF NOT EXISTS pg_trgm; EXCEPTION WHEN insufficient_privilege THEN RAISE NOTICE 'pg_trgm not installed'; END $$;")
    op.create_table('search_history',
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('q', sa.String(length=60), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'q'))
    op.create_index('ix_search_history_at', 'search_history', ['at'])

    op.create_table('wellbeing_prefs',
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('prefs', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('user_id'))
    op.create_table('usage_days',
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('minutes', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'day'))

    op.create_table('copyright_notices',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('post_id', sa.String(length=40), sa.ForeignKey('posts.id'), nullable=False),
        sa.Column('author_id', sa.String(length=40), nullable=False),
        sa.Column('filed_by', sa.String(length=40), nullable=False),
        sa.Column('claimant_name', sa.String(length=120), nullable=False),
        sa.Column('claimant_email', sa.String(length=200), nullable=False),
        sa.Column('work', sa.Text(), nullable=False),
        sa.Column('signature', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('decided_by', sa.String(length=120), nullable=True),
        sa.Column('decision_note', sa.String(length=500), nullable=False),
        sa.Column('counter_statement', sa.Text(), nullable=True),
        sa.Column('counter_signature', sa.String(length=120), nullable=True),
        sa.Column('restored', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.Column('decided_at', sa.BigInteger(), nullable=True),
        sa.Column('countered_at', sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint('id'))
    for col in ('post_id', 'author_id', 'filed_by', 'status', 'at'):
        op.create_index(f'ix_copyright_notices_{col}', 'copyright_notices', [col])

    op.create_table('blink_stickers',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('spark_id', sa.String(length=40), sa.ForeignKey('sparks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_blink_stickers_spark_id', 'blink_stickers', ['spark_id'])
    op.create_table('sticker_answers',
        sa.Column('sticker_id', sa.String(length=40), sa.ForeignKey('blink_stickers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(length=40), nullable=False),
        sa.Column('value', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('sticker_id', 'user_id'))


def downgrade() -> None:
    op.drop_table('sticker_answers')
    op.drop_index('ix_blink_stickers_spark_id', 'blink_stickers'); op.drop_table('blink_stickers')
    for col in ('post_id', 'author_id', 'filed_by', 'status', 'at'):
        op.drop_index(f'ix_copyright_notices_{col}', 'copyright_notices')
    op.drop_table('copyright_notices')
    op.drop_table('usage_days'); op.drop_table('wellbeing_prefs')
    op.drop_index('ix_search_history_at', 'search_history'); op.drop_table('search_history')
    # pg_trgm is left installed (other databases objects may use it).
