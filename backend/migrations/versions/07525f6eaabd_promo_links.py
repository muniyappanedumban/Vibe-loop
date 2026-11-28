"""EM-16-011 promotional short links + click log (no IP stored)

Revision ID: 07525f6eaabd
Revises: d2a4b6c8e0f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '07525f6eaabd'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('promo_links',
        sa.Column('id', sa.String(40), nullable=False), sa.Column('code', sa.String(16), nullable=False), sa.Column('brand_id', sa.String(40), nullable=False),
        sa.Column('url', sa.String(500), nullable=False), sa.Column('title', sa.String(120), nullable=False), sa.Column('utm', sa.JSON(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False), sa.Column('created_by', sa.String(120), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('code'))
    op.create_index('ix_promo_links_brand_id', 'promo_links', ['brand_id'])
    op.create_table('promo_link_clicks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('link_id', sa.String(40), nullable=False), sa.Column('day', sa.String(10), nullable=False),
        sa.Column('visitor', sa.String(24), nullable=False), sa.Column('device', sa.String(10), nullable=False), sa.Column('ref_host', sa.String(80), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_promo_link_clicks_link_id', 'promo_link_clicks', ['link_id'])


def downgrade() -> None:
    op.drop_index('ix_promo_link_clicks_link_id', table_name='promo_link_clicks'); op.drop_table('promo_link_clicks')
    op.drop_index('ix_promo_links_brand_id', table_name='promo_links'); op.drop_table('promo_links')
