"""creator KYC + provider payout transfers

Revision ID: b5c9e3f7a1d4
Revises: a4b8d2e6f0c3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b5c9e3f7a1d4'
down_revision: Union[str, Sequence[str], None] = 'a4b8d2e6f0c3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('creator_kyc',
        sa.Column('creator_id', sa.String(length=40), nullable=False), sa.Column('legal_name', sa.String(length=120), nullable=False),
        sa.Column('pan_enc', sa.String(length=300), nullable=False), sa.Column('bank_enc', sa.String(length=500), nullable=True),
        sa.Column('vpa_enc', sa.String(length=400), nullable=True), sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('note', sa.String(length=300), nullable=False), sa.Column('reviewed_by', sa.String(length=120), nullable=True),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('reviewed_at', sa.BigInteger(), nullable=True), sa.PrimaryKeyConstraint('creator_id'))
    op.create_table('payout_transfers',
        sa.Column('payout_id', sa.String(length=40), nullable=False), sa.Column('provider', sa.String(length=16), nullable=False),
        sa.Column('ref', sa.String(length=80), nullable=True), sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('error', sa.String(length=300), nullable=False), sa.Column('sent_by', sa.String(length=120), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('settled_at', sa.BigInteger(), nullable=True), sa.PrimaryKeyConstraint('payout_id'))


def downgrade() -> None:
    op.drop_table('payout_transfers'); op.drop_table('creator_kyc')
