"""R104 (vibeloop2): convs.last_at, the newest delivered message, so the inbox is ordered and paged in SQL. Nullable, no default: adding it
is a catalogue change only (no table rewrite); old chats fall back to their creation time until their next message.

Revision ID: e6f8b0d2c4a5
Revises: d5e7a9c1b3f4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e6f8b0d2c4a5'
down_revision: Union[str, Sequence[str], None] = 'd5e7a9c1b3f4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("convs", sa.Column("last_at", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("convs", "last_at")
