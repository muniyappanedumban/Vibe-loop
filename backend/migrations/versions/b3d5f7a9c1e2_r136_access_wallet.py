"""R136: access_grants (the 5-layer access resolver) and wallet_entries (credits, append-only)

Revision ID: b3d5f7a9c1e2
Revises: d1e3f5a7b9c2 (the head of the E+F line 919d30375, as vibeloop1 placed it)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b3d5f7a9c1e2"
down_revision: Union[str, Sequence[str], None] = "d1e3f5a7b9c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("access_grants",
        sa.Column("id", sa.String(40), primary_key=True), sa.Column("subject", sa.String(12), nullable=False), sa.Column("subject_id", sa.String(60), nullable=False),
        sa.Column("feature", sa.String(60), nullable=False), sa.Column("mode", sa.String(5), nullable=False), sa.Column("model", sa.String(8), nullable=False),
        sa.Column("parts", sa.JSON(), nullable=True), sa.Column("start_at", sa.BigInteger(), nullable=False), sa.Column("end_at", sa.BigInteger(), nullable=True),
        sa.Column("renew", sa.String(20), nullable=False), sa.Column("price_code", sa.String(80), nullable=True), sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("by_admin", sa.String(40), nullable=False), sa.Column("at", sa.BigInteger(), nullable=False), sa.Column("revoked_at", sa.BigInteger(), nullable=True))
    op.create_index("ix_access_grants_subject", "access_grants", ["subject", "subject_id", "feature"])
    op.create_table("wallet_entries",
        sa.Column("id", sa.String(40), primary_key=True), sa.Column("user_id", sa.String(40), nullable=False), sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False), sa.Column("reason", sa.String(300), nullable=False), sa.Column("by", sa.String(40), nullable=False),
        sa.Column("ref", sa.String(80), nullable=True), sa.Column("idem_key", sa.String(80), nullable=False), sa.Column("prev_balance", sa.Integer(), nullable=False),
        sa.Column("new_balance", sa.Integer(), nullable=False), sa.Column("expires_at", sa.BigInteger(), nullable=True), sa.Column("category", sa.String(40), nullable=True),
        sa.Column("at", sa.BigInteger(), nullable=False), sa.UniqueConstraint("user_id", "idem_key", name="uq_wallet_idem"))
    op.create_index("ix_wallet_user_at", "wallet_entries", ["user_id", "at"])
    if op.get_bind().dialect.name == "postgresql":      # never edited (wallet.WALLET_LOCK_SQL); erasure may delete
        op.execute("CREATE OR REPLACE FUNCTION wallet_entries_no_edit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'wallet_entries is append-only'; END $$")
        op.execute("CREATE TRIGGER wallet_entries_no_change BEFORE UPDATE ON wallet_entries FOR EACH ROW EXECUTE FUNCTION wallet_entries_no_edit()")


def downgrade() -> None:
    op.drop_index("ix_wallet_user_at", table_name="wallet_entries"); op.drop_table("wallet_entries")      # its trigger goes with it
    if op.get_bind().dialect.name == "postgresql": op.execute("DROP FUNCTION IF EXISTS wallet_entries_no_edit()")
    op.drop_index("ix_access_grants_subject", table_name="access_grants"); op.drop_table("access_grants")
