"""chat_messages.meta: forwarded count + edit history (curated P02/P18); nullable, no backfill

Revision ID: 47ba23e2a4e9
Revises: b6c8e0a2d4f5
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '47ba23e2a4e9'
down_revision: Union[str, Sequence[str], None] = 'b6c8e0a2d4f5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != 'postgresql': op.add_column('chat_messages', sa.Column('meta', sa.JSON(), nullable=True)); return
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute('ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS meta JSON')      # e7a9c1d3f5b6, on the other line, may have made it already


def downgrade() -> None:
    if op.get_bind().dialect.name != 'postgresql': op.drop_column('chat_messages', 'meta'); return
    op.execute('ALTER TABLE chat_messages DROP COLUMN IF EXISTS meta')
