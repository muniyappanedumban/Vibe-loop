"""payments: refunds + recon_runs

Revision ID: f4b8c2d6e1a7
Revises: e9a3c4d5f6b7
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f4b8c2d6e1a7'
# Chained after the Blink Chains/Canvas migration from the parallel feature work (merge that first).
down_revision: Union[str, Sequence[str], None] = 'e9a3c4d5f6b7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('refunds',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('order_id', sa.String(length=40), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('provider_ref', sa.String(length=80), nullable=True),
        sa.Column('requested_by', sa.String(length=120), nullable=False),
        sa.Column('processed_by', sa.String(length=120), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.Column('processed_at', sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_refunds_order_id', 'refunds', ['order_id'])
    op.create_index('ix_refunds_at', 'refunds', ['at'])
    op.create_table('recon_runs',
        sa.Column('id', sa.String(length=40), nullable=False),
        sa.Column('by', sa.String(length=120), nullable=False),
        sa.Column('kind', sa.String(length=12), nullable=False),
        sa.Column('summary', sa.JSON(), nullable=False),
        sa.Column('issues', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_recon_runs_at', 'recon_runs', ['at'])


def downgrade() -> None:
    op.drop_index('ix_recon_runs_at', 'recon_runs'); op.drop_table('recon_runs')
    op.drop_index('ix_refunds_at', 'refunds'); op.drop_index('ix_refunds_order_id', 'refunds'); op.drop_table('refunds')
