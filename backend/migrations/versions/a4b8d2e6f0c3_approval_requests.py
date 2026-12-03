"""maker-checker approval requests

Revision ID: a4b8d2e6f0c3
Revises: f3a7c1d5b9e2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a4b8d2e6f0c3'
down_revision: Union[str, Sequence[str], None] = 'f3a7c1d5b9e2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('approval_requests',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('action', sa.String(length=16), nullable=False),
        sa.Column('target', sa.String(length=80), nullable=False), sa.Column('payload', sa.JSON(), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False), sa.Column('summary', sa.String(length=300), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False), sa.Column('requested_by', sa.String(length=40), nullable=False),
        sa.Column('requested_handle', sa.String(length=120), nullable=False), sa.Column('decided_by', sa.String(length=120), nullable=True),
        sa.Column('note', sa.String(length=300), nullable=False), sa.Column('result', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('decided_at', sa.BigInteger(), nullable=True), sa.PrimaryKeyConstraint('id'))
    for c in ('action', 'status', 'at'): op.create_index(f'ix_approval_requests_{c}', 'approval_requests', [c])


def downgrade() -> None:
    for c in ('at', 'status', 'action'): op.drop_index(f'ix_approval_requests_{c}', 'approval_requests')
    op.drop_table('approval_requests')
