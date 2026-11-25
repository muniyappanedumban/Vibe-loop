"""MC7 risk flags

Revision ID: e2f6b0c4a8d3
Revises: d1a5f9b3e7c2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e2f6b0c4a8d3'
down_revision: Union[str, Sequence[str], None] = 'd1a5f9b3e7c2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('risk_flags',
        sa.Column('id', sa.String(length=40), nullable=False), sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('severity', sa.String(length=6), nullable=False), sa.Column('subject_type', sa.String(length=10), nullable=False),
        sa.Column('subject_id', sa.String(length=40), nullable=False), sa.Column('evidence', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False), sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('dedupe', sa.String(length=120), nullable=False), sa.Column('reviewed_by', sa.String(length=120), nullable=True),
        sa.Column('note', sa.String(length=300), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'), sa.UniqueConstraint('dedupe'))
    for c in ('kind', 'subject_id', 'status', 'at'): op.create_index(f'ix_risk_flags_{c}', 'risk_flags', [c])


def downgrade() -> None:
    for c in ('at', 'status', 'subject_id', 'kind'): op.drop_index(f'ix_risk_flags_{c}', 'risk_flags')
    op.drop_table('risk_flags')
