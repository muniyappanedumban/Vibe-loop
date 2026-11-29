"""push_tokens.session_id: the sign-in a phone's push token belongs to

No foreign key: rows of auth_sessions are deleted only when a person is purged (their push tokens go in the same step), and a missing session already
counts as ended when sending. Old rows stay without one (see app/session_end.py).

Revision ID: d4f6a8c0e2b5
Revises: c8e0a2b4d6f9
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd4f6a8c0e2b5'
down_revision: Union[str, Sequence[str], None] = 'c8e0a2b4d6f9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("push_tokens", sa.Column("session_id", sa.String(40), nullable=True))


def downgrade() -> None:
    op.drop_column("push_tokens", "session_id")
