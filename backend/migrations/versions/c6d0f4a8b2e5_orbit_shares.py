"""orbit map: orbit_shares (time-boxed friend location shares) + orbit_positions (last position only)

Revision ID: c6d0f4a8b2e5
Revises: b5c9e3f7a1d4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c6d0f4a8b2e5'
down_revision: Union[str, Sequence[str], None] = 'b5c9e3f7a1d4'  # KYC + payout transfers (PR #54, merge that first)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('orbit_shares',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('owner_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('viewer_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('precision', sa.String(length=8), nullable=False, server_default='approx'),
        sa.Column('started_at', sa.BigInteger(), nullable=False),
        sa.Column('expires_at', sa.BigInteger(), nullable=False),
        sa.Column('ended_at', sa.BigInteger(), nullable=True),
        sa.Column('end_reason', sa.String(length=12), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("precision in ('approx', 'precise')", name='ck_orbit_shares_precision'),
        sa.CheckConstraint('expires_at > started_at', name='ck_orbit_shares_window'))
    op.create_index('ix_orbit_shares_owner_ended', 'orbit_shares', ['owner_id', 'ended_at'])
    op.create_index('ix_orbit_shares_viewer_ended', 'orbit_shares', ['viewer_id', 'ended_at'])
    op.create_table('orbit_positions',
        sa.Column('owner_id', sa.String(length=40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lat', sa.Float(), nullable=False),
        sa.Column('lng', sa.Float(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('owner_id'))


def downgrade() -> None:
    op.drop_table('orbit_positions')
    op.drop_index('ix_orbit_shares_viewer_ended', table_name='orbit_shares')
    op.drop_index('ix_orbit_shares_owner_ended', table_name='orbit_shares')
    op.drop_table('orbit_shares')
