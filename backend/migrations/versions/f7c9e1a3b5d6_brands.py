"""Promotion Centre brand directory

Revision ID: f7c9e1a3b5d6
Revises: e6b8d0f2a4c5
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f7c9e1a3b5d6'
down_revision: Union[str, Sequence[str], None] = 'e6b8d0f2a4c5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('brands',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('name', sa.String(120), nullable=False), sa.Column('slug', sa.String(60), nullable=False),
        sa.Column('ownership', sa.String(10), nullable=False), sa.Column('advertiser_id', sa.String(40), nullable=True),
        sa.Column('website', sa.String(300), nullable=False), sa.Column('logo_url', sa.String(300), nullable=False), sa.Column('links', sa.JSON(), nullable=False),
        sa.Column('verified', sa.Boolean(), nullable=False), sa.Column('status', sa.String(10), nullable=False), sa.Column('admins', sa.JSON(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False), sa.Column('by', sa.String(120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('slug'))
    op.create_index('ix_brands_advertiser_id', 'brands', ['advertiser_id']); op.create_index('ix_brands_status', 'brands', ['status'])


def downgrade() -> None:
    op.drop_index('ix_brands_status', table_name='brands'); op.drop_index('ix_brands_advertiser_id', table_name='brands'); op.drop_table('brands')
