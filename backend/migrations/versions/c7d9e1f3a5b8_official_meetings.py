"""Audit B-33: official meetings. Makes nothing since the two lines were joined: b7d9f1a3c5e8 (released) makes both tables.

Revision ID: c7d9e1f3a5b8
Revises: a5b7c9d1e3f6, c3e5a7b9d1f4 (joins our line and develop's, so a database that ran either one can go on; vibeloop8, ID from vibeloop1)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c7d9e1f3a5b8'
down_revision: Union[str, Sequence[str], None] = ('a5b7c9d1e3f6', 'c3e5a7b9d1f4')
branch_labels = None
depends_on = None


def upgrade() -> None: pass


def downgrade() -> None: pass
