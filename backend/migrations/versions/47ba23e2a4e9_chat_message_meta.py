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
    op.add_column('chat_messages', sa.Column('meta', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('chat_messages', 'meta')
