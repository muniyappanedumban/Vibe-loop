"""ADMIN-2 India location DB (states/UTs, districts, PIN codes)

Revision ID: a2d4f6b8c0e1
Revises: f1c3e5a7b9d0
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a2d4f6b8c0e1'
down_revision: Union[str, Sequence[str], None] = 'f1c3e5a7b9d0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('geo_states',
        sa.Column('code', sa.String(length=4), nullable=False), sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('kind', sa.String(length=6), nullable=False), sa.Column('gst_code', sa.String(length=2), nullable=False),
        sa.PrimaryKeyConstraint('code'))
    op.create_table('geo_districts',
        sa.Column('id', sa.String(length=90), nullable=False), sa.Column('state_code', sa.String(length=4), nullable=False),
        sa.Column('name', sa.String(length=80), nullable=False), sa.Column('demo', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_geo_districts_state_code', 'geo_districts', ['state_code'])
    op.create_table('geo_pincodes',
        sa.Column('pin', sa.String(length=6), nullable=False), sa.Column('state_code', sa.String(length=4), nullable=False),
        sa.Column('district_id', sa.String(length=90), nullable=False), sa.Column('office', sa.String(length=120), nullable=False),
        sa.Column('demo', sa.Boolean(), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('pin'))
    op.create_index('ix_geo_pincodes_state_code', 'geo_pincodes', ['state_code'])
    op.create_index('ix_geo_pincodes_district_id', 'geo_pincodes', ['district_id'])


def downgrade() -> None:
    op.drop_index('ix_geo_pincodes_district_id', table_name='geo_pincodes'); op.drop_index('ix_geo_pincodes_state_code', table_name='geo_pincodes')
    op.drop_table('geo_pincodes')
    op.drop_index('ix_geo_districts_state_code', table_name='geo_districts'); op.drop_table('geo_districts')
    op.drop_table('geo_states')
