"""payouts.amount is back where the first version of b4d6f8a0c2e4 dropped it (staging). Everywhere else this changes nothing.

Revision ID: d4f6a8c0e2b9
Revises: c2e4a6b8d0f1
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op

revision: str = 'd4f6a8c0e2b9'
down_revision: Union[str, Sequence[str], None] = 'c2e4a6b8d0f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# the same as in b4d6f8a0c2e4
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
    op.execute("ALTER TABLE payouts ADD COLUMN IF NOT EXISTS amount DOUBLE PRECISION")
    op.execute("UPDATE payouts SET amount = amount_paise / 100.0 WHERE amount IS NULL")
    keep_both()


def downgrade() -> None:
    pass      # b4d6f8a0c2e4 takes the trigger away
