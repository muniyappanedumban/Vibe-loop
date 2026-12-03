"""Spark Boost: boosts + boosted impressions

Revision ID: d6f0b4c8e2a5
Revises: c5e9a3b7d1f4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd6f0b4c8e2a5'
down_revision: Union[str, Sequence[str], None] = 'c5e9a3b7d1f4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('spark_boosts',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('target_kind', sa.String(length=6), nullable=False),
        sa.Column('target_id', sa.String(length=40), nullable=False), sa.Column('author_id', sa.String(length=40), nullable=False),
        sa.Column('kind', sa.String(length=8), nullable=False), sa.Column('advertiser_id', sa.String(length=40), nullable=True),
        sa.Column('multiplier_bps', sa.Integer(), nullable=False), sa.Column('budget', sa.Integer(), nullable=False),
        sa.Column('spent', sa.Integer(), nullable=False), sa.Column('max_impressions', sa.Integer(), nullable=True),
        sa.Column('impressions', sa.Integer(), nullable=False), sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False), sa.Column('by', sa.String(length=120), nullable=False),
        sa.Column('starts_at', sa.BigInteger(), nullable=False), sa.Column('ends_at', sa.BigInteger(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    for c in ('target_id', 'author_id', 'status'): op.create_index(f'ix_spark_boosts_{c}', 'spark_boosts', [c])
    op.create_table('boost_impressions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('boost_id', sa.String(length=40), nullable=False),
        sa.Column('viewer_id', sa.String(length=40), nullable=False), sa.Column('day', sa.String(length=10), nullable=False),
        sa.Column('cost', sa.Integer(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('boost_id', 'viewer_id', 'day', name='uq_boost_impressions_boost_viewer_day'))
    op.create_index('ix_boost_impressions_boost_id', 'boost_impressions', ['boost_id'])


def downgrade() -> None:
    op.drop_table('boost_impressions')
    op.drop_table('spark_boosts')
