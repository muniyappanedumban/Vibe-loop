"""Creators' income: one row for each event that earns, and the amounts with their versions.

Revision ID: e1b7d3a9c5f2
Revises: e7b9d1f3a5c6
"""
from alembic import op
import sqlalchemy as sa

revision = "e1b7d3a9c5f2"
down_revision = "e7b9d1f3a5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    s, b = sa.String, sa.BigInteger; need = lambda n, t, **k: sa.Column(n, t, nullable=False, **k)  # noqa: E731
    op.create_table("income_events", sa.Column("id", b(), primary_key=True, autoincrement=True), need("key", s(64)), need("creator_id", s(40)), need("source", s(14)), need("kind", s(10)), need("category", s(30)), need("campaign", s(40)), need("ref", s(80)),
                    need("day", s(10)), need("units", sa.Integer()), need("milli", b()), sa.Column("rate_id", s(40), nullable=True), need("state", s(8)), need("why", s(60)), need("month", s(7)), sa.Column("ledger_id", s(40), nullable=True), need("at", b()), sa.UniqueConstraint("key", name="income_events_key_key"))
    op.create_index("ix_income_creator_day", "income_events", ["creator_id", "day"]); op.create_index("ix_income_month_state", "income_events", ["month", "state"]); op.create_index("ix_income_ref", "income_events", ["ref"])
    op.create_table("income_rates", sa.Column("id", s(40), primary_key=True), need("source", s(14)), need("who", s(10)), need("who_id", s(60)), need("kind", s(10)), need("category", s(30)), need("campaign", s(40)), need("amount", b()), need("starts_at", b()),
                    sa.Column("ends_at", b(), nullable=True), need("version", sa.Integer()), sa.Column("supersedes", s(40), nullable=True), need("note", s(300)), need("by", s(120)), need("approved_by", s(120)), need("at", b()))
    op.create_index("ix_income_rates_starts_at", "income_rates", ["starts_at"])


def downgrade() -> None: op.drop_table("income_rates"); op.drop_table("income_events")
