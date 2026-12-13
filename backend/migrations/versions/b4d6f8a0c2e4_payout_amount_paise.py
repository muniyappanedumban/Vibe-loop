"""Payout amount as integer paise (was a float of rupees). Existing rows convert exactly: rupees x 100, rounded half-up.

Revision ID: b4d6f8a0c2e4
Revises: a9c1e3f5b7d2
Create Date: 2026-12-13
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b4d6f8a0c2e4'
down_revision: Union[str, Sequence[str], None] = 'a9c1e3f5b7d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('payouts', sa.Column('amount_paise', sa.BigInteger(), nullable=True))
    # numeric ROUND is half away from zero, which is half-up for these (never negative) amounts; via text so 0.1-style floats round as written
    op.execute("UPDATE payouts SET amount_paise = ROUND(CAST(CAST(amount AS TEXT) AS NUMERIC) * 100)")
    op.alter_column('payouts', 'amount_paise', nullable=False)
    op.drop_column('payouts', 'amount')


def downgrade() -> None:
    op.add_column('payouts', sa.Column('amount', sa.Float(), nullable=True))
    op.execute("UPDATE payouts SET amount = amount_paise / 100.0")
    op.alter_column('payouts', 'amount', nullable=False)
    op.drop_column('payouts', 'amount_paise')
