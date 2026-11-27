"""ENT-11 consent records

Revision ID: e6b8d0f2a4c5
Revises: e1a2b3c4d5f6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e6b8d0f2a4c5'
down_revision: Union[str, Sequence[str], None] = 'e1a2b3c4d5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('consent_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('document', sa.String(16), nullable=False), sa.Column('version', sa.String(20), nullable=False), sa.Column('accepted', sa.Boolean(), nullable=False),
        sa.Column('ip_hash', sa.String(16), nullable=False), sa.Column('user_agent', sa.String(120), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_consent_records_user_id', 'consent_records', ['user_id']); op.create_index('ix_consent_records_at', 'consent_records', ['at'])


def downgrade() -> None:
    op.drop_index('ix_consent_records_at', table_name='consent_records'); op.drop_index('ix_consent_records_user_id', table_name='consent_records')
    op.drop_table('consent_records')
