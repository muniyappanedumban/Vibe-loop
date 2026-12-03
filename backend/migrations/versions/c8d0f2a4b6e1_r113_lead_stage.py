"""R113: ad_leads.stage (new = NULL | contacted | won | lost). One nullable column, no default: a catalog change only (instant at any size).

Revision ID: c8d0f2a4b6e1
Revises: b7c9e1f3a5d2   (vibeloop1 places it on the single head)
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = 'c8d0f2a4b6e1'
down_revision: Union[str, Sequence[str], None] = 'b7c9e1f3a5d2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ad_leads", sa.Column("stage", sa.String(10), nullable=True))


def downgrade() -> None:
    op.drop_column("ad_leads", "stage")
