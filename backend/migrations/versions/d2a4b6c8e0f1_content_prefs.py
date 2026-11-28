"""FSI-3: content preferences (Interested / Not interested with reasons, hide, mute with durations) per module

Revision ID: d2a4b6c8e0f1
Revises: c1f3a5b7d9e2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd2a4b6c8e0f1'
down_revision: Union[str, Sequence[str], None] = 'c1f3a5b7d9e2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('content_prefs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False), sa.Column('user_id', sa.String(40), nullable=False),
        sa.Column('module', sa.String(5), nullable=False), sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('target_type', sa.String(10), nullable=False), sa.Column('target', sa.String(80), nullable=False),
        sa.Column('scope', sa.String(14), nullable=False), sa.Column('reason', sa.String(16), nullable=False),
        sa.Column('until', sa.BigInteger(), nullable=True), sa.Column('at', sa.BigInteger(), nullable=False), sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'module', 'kind', 'target_type', 'target', 'scope', name='uq_content_pref'))
    op.create_index('ix_content_prefs_user_module', 'content_prefs', ['user_id', 'module'])


def downgrade() -> None:
    op.drop_index('ix_content_prefs_user_module', table_name='content_prefs'); op.drop_table('content_prefs')
