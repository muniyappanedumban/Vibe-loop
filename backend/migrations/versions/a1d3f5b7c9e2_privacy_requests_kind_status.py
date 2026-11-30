"""privacy_requests (kind, status): the pending-deletion lookup (v2common.pending_deletion_ids) asks
"deletion requests that are scheduled" on every feed, search and message request.

Index only; no data changes. Downgrade drops it.

Revision ID: a1d3f5b7c9e2
Revises: d4f6a8c0e2b5
"""
from typing import Sequence, Union
from alembic import op

revision: str = 'a1d3f5b7c9e2'
down_revision: Union[str, Sequence[str], None] = 'd4f6a8c0e2b5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_privacy_requests_kind_status", "privacy_requests", ["kind", "status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_privacy_requests_kind_status", table_name="privacy_requests")
