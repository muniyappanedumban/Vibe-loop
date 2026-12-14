"""Rental shops' own vehicles (one new table; nothing existing changes).

Revision ID: d3f5b7c9e1a2
Revises: c2e4a6b8d0f1
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "d3f5b7c9e1a2"
down_revision: Union[str, Sequence[str], None] = "c2e4a6b8d0f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('shop_vehicles',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('org_id', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('wheels', sa.Integer(), nullable=False),
    sa.Column('fuel', sa.String(length=10), nullable=False),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('day_paise', sa.BigInteger(), nullable=False),
    sa.Column('hour_paise', sa.BigInteger(), nullable=True),
    sa.Column('deposit_paise', sa.BigInteger(), nullable=False),
    sa.Column('helmets', sa.Boolean(), nullable=False),
    sa.Column('driver', sa.Boolean(), nullable=False),
    sa.Column('picture', sa.String(length=300), nullable=True),
    sa.Column('licence', sa.String(length=40), nullable=False),
    sa.Column('area', sa.String(length=120), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('paused', sa.Boolean(), nullable=False),
    sa.Column('state', sa.String(length=8), nullable=False),
    sa.Column('reason', sa.String(length=200), nullable=False),
    sa.Column('at', sa.BigInteger(), nullable=False),
    sa.Column('decided_at', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['org_id'], ['advertisers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_shop_vehicles_org', 'shop_vehicles', ['org_id'], unique=False)
    op.create_index('ix_shop_vehicles_state_at', 'shop_vehicles', ['state', 'at'], unique=False)
    op.create_index('ix_shop_vehicles_place', 'shop_vehicles', ['state', 'lat', 'lng'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_shop_vehicles_place', table_name='shop_vehicles')
    op.drop_index('ix_shop_vehicles_state_at', table_name='shop_vehicles')
    op.drop_index('ix_shop_vehicles_org', table_name='shop_vehicles')
    op.drop_table('shop_vehicles')
