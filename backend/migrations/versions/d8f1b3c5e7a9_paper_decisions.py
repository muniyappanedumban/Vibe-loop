"""Decisions about papers: one row for each, only added.

Revision ID: d8f1b3c5e7a9
Revises: c7e9f1a3b5d7
"""
from alembic import op
import sqlalchemy as sa

revision = "d8f1b3c5e7a9"
down_revision = "c7e9f1a3b5d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    s = sa.String; need = lambda n, t: sa.Column(n, t, nullable=False)  # noqa: E731
    op.create_table("paper_decisions", sa.Column("id", s(40), primary_key=True), need("at", sa.BigInteger()), need("area", s(10)), need("step", s(8)), need("person_id", s(40)), need("ref", s(40)), need("kind", s(40)),
                    sa.Column("needed", sa.Boolean(), nullable=True), need("decision", s(12)), need("reason", s(300)), need("remark", s(500)), sa.Column("reviewer_id", s(40), nullable=True),
                    need("reviewer_handle", s(80)), need("reviewer_name", s(80)), need("reviewer_role", s(40)))
    op.create_index("ix_paper_decisions_at", "paper_decisions", ["at", "id"]); op.create_index("ix_paper_decisions_person", "paper_decisions", ["person_id", "at"]); op.create_index("ix_paper_decisions_ref", "paper_decisions", ["ref"])


def downgrade() -> None: op.drop_table("paper_decisions")
