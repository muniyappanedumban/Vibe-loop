"""Promotion Centre: announcement display rules + acknowledgements

Revision ID: a8d0f2b4c6e7
Revises: f7c9e1a3b5d6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a8d0f2b4c6e7'
down_revision: Union[str, Sequence[str], None] = 'f7c9e1a3b5d6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('announcement_rules',
        sa.Column('announcement_id', sa.String(40), nullable=False), sa.Column('version', sa.Integer(), nullable=False), sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('priority', sa.String(10), nullable=False), sa.Column('require_ack', sa.Boolean(), nullable=False), sa.Column('display', sa.String(10), nullable=False),
        sa.Column('once', sa.String(10), nullable=False), sa.Column('triggers', sa.JSON(), nullable=False), sa.Column('segment', sa.JSON(), nullable=False),
        sa.Column('strict_zone', sa.Boolean(), nullable=False), sa.Column('media', sa.String(300), nullable=True), sa.Column('cta', sa.JSON(), nullable=True),
        sa.Column('expires_at', sa.BigInteger(), nullable=True), sa.Column('by', sa.String(120), nullable=False), sa.Column('at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('announcement_id'))
    op.create_table('announcement_acks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('announcement_id', sa.String(40), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.String(40), nullable=False), sa.Column('device_id', sa.String(64), nullable=False), sa.Column('action', sa.String(10), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('announcement_id', 'version', 'user_id', 'device_id', 'action', name='uq_announcement_ack'))
    op.create_index('ix_announcement_acks_announcement_id', 'announcement_acks', ['announcement_id']); op.create_index('ix_announcement_acks_user_id', 'announcement_acks', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_announcement_acks_user_id', table_name='announcement_acks'); op.drop_index('ix_announcement_acks_announcement_id', table_name='announcement_acks')
    op.drop_table('announcement_acks'); op.drop_table('announcement_rules')
