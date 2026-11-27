"""Promotion Centre: unified promotions, versions, events

Revision ID: b9e1a3c5d7f8
Revises: a8d0f2b4c6e7
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b9e1a3c5d7f8'
down_revision: Union[str, Sequence[str], None] = 'a8d0f2b4c6e7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('promotions',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('brand_id', sa.String(40), nullable=False), sa.Column('channel', sa.String(8), nullable=False),
        sa.Column('klass', sa.String(12), nullable=False), sa.Column('priority', sa.Integer(), nullable=False), sa.Column('title', sa.String(120), nullable=False),
        sa.Column('text', sa.Text(), nullable=False), sa.Column('format', sa.String(14), nullable=False), sa.Column('media', sa.JSON(), nullable=True), sa.Column('cta', sa.JSON(), nullable=True),
        sa.Column('style', sa.JSON(), nullable=False), sa.Column('surfaces', sa.JSON(), nullable=False), sa.Column('screens', sa.JSON(), nullable=False), sa.Column('modules', sa.JSON(), nullable=False),
        sa.Column('segment', sa.JSON(), nullable=False), sa.Column('zone', sa.JSON(), nullable=False), sa.Column('skippable', sa.Boolean(), nullable=False),
        sa.Column('skip_after_sec', sa.Integer(), nullable=False), sa.Column('max_sec', sa.Integer(), nullable=False), sa.Column('per_user_daily', sa.Integer(), nullable=False),
        sa.Column('start_at', sa.BigInteger(), nullable=True), sa.Column('end_at', sa.BigInteger(), nullable=True), sa.Column('status', sa.String(18), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False), sa.Column('held_from', sa.String(18), nullable=True),
        sa.Column('created_by', sa.String(40), nullable=False), sa.Column('created_handle', sa.String(120), nullable=False),
        sa.Column('edited_by', sa.String(40), nullable=False), sa.Column('edited_handle', sa.String(120), nullable=False),
        sa.Column('reviewer', sa.String(120), nullable=True), sa.Column('reason', sa.String(300), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_promotions_brand_id', 'promotions', ['brand_id']); op.create_index('ix_promotions_status', 'promotions', ['status'])
    op.create_table('promotion_versions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('promotion_id', sa.String(40), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(20), nullable=False), sa.Column('snapshot', sa.JSON(), nullable=False), sa.Column('by', sa.String(120), nullable=False),
        sa.Column('by_id', sa.String(40), nullable=False), sa.Column('note', sa.String(300), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_promotion_versions_promotion_id', 'promotion_versions', ['promotion_id'])
    op.create_table('promotion_events',
        sa.Column('event_id', sa.String(64), nullable=False), sa.Column('promotion_id', sa.String(40), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.String(40), nullable=False), sa.Column('device_id', sa.String(64), nullable=False), sa.Column('type', sa.String(10), nullable=False),
        sa.Column('kind', sa.String(8), nullable=False), sa.Column('day', sa.String(10), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('event_id'))
    for c in ('promotion_id', 'user_id', 'day'): op.create_index(f'ix_promotion_events_{c}', 'promotion_events', [c])


def downgrade() -> None:
    for c in ('promotion_id', 'user_id', 'day'): op.drop_index(f'ix_promotion_events_{c}', table_name='promotion_events')
    op.drop_table('promotion_events')
    op.drop_index('ix_promotion_versions_promotion_id', table_name='promotion_versions'); op.drop_table('promotion_versions')
    op.drop_index('ix_promotions_status', table_name='promotions'); op.drop_index('ix_promotions_brand_id', table_name='promotions'); op.drop_table('promotions')
