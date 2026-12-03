"""R143: partner_products, partner_offers (prices partners send; no person's data). Tables only.

Revision ID: e3f5a7b9c2d4
Revises: f8b0d2e4a6c9 (vibeloop8; approved by vibeloop1)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e3f5a7b9c2d4'
down_revision: Union[str, Sequence[str], None] = 'f8b0d2e4a6c9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('partner_products',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('source', sa.String(20), nullable=False), sa.Column('title', sa.String(160), nullable=False),
        sa.Column('brand', sa.String(80), nullable=False), sa.Column('category', sa.String(40), nullable=False), sa.Column('specs', sa.JSON(), nullable=False),
        sa.Column('hidden', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False))
    op.create_index('ix_partner_products_category', 'partner_products', ['category'])
    op.create_table('partner_offers',
        sa.Column('product_id', sa.String(40), sa.ForeignKey('partner_products.id', ondelete='CASCADE'), primary_key=True), sa.Column('partner_id', sa.String(20), primary_key=True),
        sa.Column('price', sa.Integer(), nullable=False), sa.Column('url', sa.String(500), nullable=False), sa.Column('in_stock', sa.Boolean(), nullable=False),
        sa.Column('sponsored', sa.Boolean(), nullable=False), sa.Column('hidden', sa.Boolean(), nullable=False), sa.Column('as_of', sa.BigInteger(), nullable=False))
    op.create_index('ix_partner_offers_fresh', 'partner_offers', ['as_of'])


def downgrade() -> None:
    op.drop_table('partner_offers'); op.drop_table('partner_products')
