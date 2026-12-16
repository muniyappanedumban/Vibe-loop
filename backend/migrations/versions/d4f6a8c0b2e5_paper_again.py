"""Papers: how often one was sent back, who decided, a second look, and a new one beside the old one that still counts.

Revision ID: d4f6a8c0b2e5
Revises: c9e1a3b5d7f2
"""
from alembic import op
import sqlalchemy as sa

revision = "d4f6a8c0b2e5"
down_revision = "c9e1a3b5d7f2"
branch_labels = None
depends_on = None
NAME, T = "uq_trust_docs_live_kind", "trust_docs"


def _index(gone: str) -> None:
    op.drop_index(NAME, table_name=T); w = sa.text(f"status NOT IN ({gone})"); op.create_index(NAME, T, ["user_id", "kind"], unique=True, postgresql_where=w, sqlite_where=w)


def upgrade() -> None:
    op.add_column(T, sa.Column("tries", sa.Integer(), nullable=False, server_default="0")); op.add_column(T, sa.Column("decided_by", sa.String(40), nullable=True)); op.add_column(T, sa.Column("second_why", sa.String(300), nullable=True))
    _index("'withdrawn', 'refused', 'old'")


def downgrade() -> None:
    op.execute("UPDATE trust_docs SET status = 'withdrawn' WHERE status = 'old'"); _index("'withdrawn', 'refused'")
    for c in ("second_why", "decided_by", "tries"): op.drop_column(T, c)
