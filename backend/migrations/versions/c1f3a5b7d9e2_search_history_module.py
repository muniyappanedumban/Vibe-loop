"""FSI-1: search history per module (Hush / Glow kept apart)

Revision ID: c1f3a5b7d9e2
Revises: a3c5e7f9b1d2
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c1f3a5b7d9e2'
down_revision: Union[str, Sequence[str], None] = 'a3c5e7f9b1d2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('search_history', sa.Column('module', sa.String(5), nullable=False, server_default='glow'))  # existing rows were Glow searches
    op.drop_constraint('search_history_pkey', 'search_history', type_='primary')
    op.create_primary_key('search_history_pkey', 'search_history', ['user_id', 'module', 'q'])


def downgrade() -> None:
    op.execute("DELETE FROM search_history WHERE module <> 'glow'")
    op.drop_constraint('search_history_pkey', 'search_history', type_='primary')
    op.create_primary_key('search_history_pkey', 'search_history', ['user_id', 'q'])
    op.drop_column('search_history', 'module')
