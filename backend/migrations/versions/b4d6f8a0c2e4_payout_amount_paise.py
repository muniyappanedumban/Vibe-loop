"""Payout amount as integer paise (was a float of rupees). Existing rows convert exactly: rupees x 100, rounded half-up.

CHANGED 2026-12-14, after staging had already run it: `amount` is no longer dropped here. The server version that is live reads and writes it, so
it must work while the upgrade runs and if we go back. A trigger keeps the two columns equal. d4f6a8c0e2b9 brings a database that ran the first
version of this file (staging) to the same state. `amount` goes in a later release, when no running version reads it.

Revision ID: b4d6f8a0c2e4
Revises: d3a5c7e9b1f4
Create Date: 2026-12-13
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b4d6f8a0c2e4'
down_revision: Union[str, Sequence[str], None] = 'd3a5c7e9b1f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


KEEP_BOTH = """CREATE OR REPLACE FUNCTION payouts_amount_both() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (TG_OP = 'INSERT' AND NEW.amount_paise IS NULL) OR (TG_OP = 'UPDATE' AND NEW.amount IS DISTINCT FROM OLD.amount AND NEW.amount_paise IS NOT DISTINCT FROM OLD.amount_paise) THEN
    NEW.amount_paise := ROUND(CAST(CAST(NEW.amount AS TEXT) AS NUMERIC) * 100);
  ELSIF TG_OP = 'INSERT' OR NEW.amount_paise IS DISTINCT FROM OLD.amount_paise THEN
    NEW.amount := NEW.amount_paise / 100.0;
  END IF;
  RETURN NEW;
END $$"""

def keep_both() -> None:
    op.execute(KEEP_BOTH)
    op.execute("DROP TRIGGER IF EXISTS payouts_amount_both ON payouts")
    op.execute("CREATE TRIGGER payouts_amount_both BEFORE INSERT OR UPDATE ON payouts FOR EACH ROW EXECUTE FUNCTION payouts_amount_both()")


def upgrade() -> None:
    op.add_column('payouts', sa.Column('amount_paise', sa.BigInteger(), nullable=True))
    # numeric ROUND is half away from zero, which is half-up for these (never negative) amounts; via text so 0.1-style floats round as written
    op.execute("UPDATE payouts SET amount_paise = ROUND(CAST(CAST(amount AS TEXT) AS NUMERIC) * 100)")
    op.alter_column('payouts', 'amount_paise', nullable=False)
    op.alter_column('payouts', 'amount', nullable=True)
    keep_both()


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS payouts_amount_both ON payouts")
    op.execute("DROP FUNCTION IF EXISTS payouts_amount_both()")
    op.execute("ALTER TABLE payouts ADD COLUMN IF NOT EXISTS amount DOUBLE PRECISION")      # gone only where the first version of this file ran
    op.execute("UPDATE payouts SET amount = amount_paise / 100.0")
    op.alter_column('payouts', 'amount', nullable=False)
    op.drop_column('payouts', 'amount_paise')
