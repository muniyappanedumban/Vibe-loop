"""R136 item 3: access_requests (a person asks staff for a feature). New table only.

Revision ID: f4a6b8c0d2e5
Revises: e3f5a7b9c2d4 (vibeloop8; approved by vibeloop1)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f4a6b8c0d2e5'
down_revision: Union[str, Sequence[str], None] = 'e3f5a7b9c2d4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    S, B = sa.String, sa.BigInteger
    op.create_table('access_requests',
        sa.Column('id', S(40), primary_key=True), sa.Column('user_id', S(40), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('feature', S(60), nullable=False), sa.Column('mode', S(5), nullable=False), sa.Column('note', S(300), nullable=False), sa.Column('status', S(10), nullable=False),
        sa.Column('reason', S(300), nullable=False), sa.Column('decided_by', S(40), nullable=True), sa.Column('sent_at', B(), nullable=False), sa.Column('decided_at', B(), nullable=True))
    op.create_index('ix_access_requests_user_id', 'access_requests', ['user_id'])
    op.create_index('ix_access_requests_queue', 'access_requests', ['status', 'sent_at', 'id'])
    w = sa.text("status = 'pending'")
    op.create_index('uq_access_requests_waiting', 'access_requests', ['user_id', 'feature'], unique=True, postgresql_where=w, sqlite_where=w)


def downgrade() -> None:
    op.drop_table('access_requests')
