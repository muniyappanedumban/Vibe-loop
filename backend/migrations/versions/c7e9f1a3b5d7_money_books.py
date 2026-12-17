"""Money books of a person, a family, a business and our own brands, and the bills of a business.

Revision ID: c7e9f1a3b5d7
Revises: e1b7d3a9c5f2
"""
from alembic import op
import sqlalchemy as sa

revision = "c7e9f1a3b5d7"
down_revision = "e1b7d3a9c5f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    s, b, i = sa.String, sa.BigInteger, sa.Integer; need = lambda n, t, **k: sa.Column(n, t, nullable=False, **k); key = lambda n="id": sa.Column(n, s(40), primary_key=True); maybe = lambda n, t: sa.Column(n, t, nullable=True)  # noqa: E731
    op.create_table("money_books", key(), need("kind", s(10)), need("name", s(80)), need("owner_id", s(40)), need("look", sa.JSON()), need("limits", sa.JSON()), need("count", i()), need("series", sa.JSON()), need("at", b()), maybe("closed_at", b()))
    op.create_index("ix_money_books_owner_id", "money_books", ["owner_id"])
    op.create_table("money_members", key("book_id"), key("user_id"), need("role", s(10)), need("state", s(6)), need("department", s(40)), maybe("ask_over", b()), need("at", b()))
    op.create_index("ix_money_members_user_id", "money_members", ["user_id"])
    op.create_table("money_entries", key(), need("book_id", s(40)), need("number", i()), need("way", s(3)), need("amount", b()), need("category", s(40)), need("day", s(10)), need("paid_by", s(10)), need("note", s(300)), need("party", s(120)), need("contact", s(120)), need("photos", sa.JSON()),
                    need("person", s(40)), need("department", s(40)), need("module", s(40)), need("state", s(6)), need("due_day", s(10)), need("repeat", s(6)), need("told", i()), need("between", s(40)), maybe("key", s(120)), need("by", s(120)), need("why", s(300)), need("decided", s(120)), need("at", b()), sa.UniqueConstraint("key"))
    op.create_index("ix_money_entries_book_day", "money_entries", ["book_id", "day"]); op.create_index("ix_money_entries_due", "money_entries", ["state", "due_day"]); op.create_index("ux_money_entries_number", "money_entries", ["book_id", "number"], unique=True)
    op.create_table("money_bills", key(), need("book_id", s(40)), need("kind", s(8)), need("about", s(12)), maybe("number", s(16)), need("state", s(8)), need("to", sa.JSON()), need("to_user", s(40)), need("seller", sa.JSON()), need("lines", sa.JSON()), need("sums", sa.JSON()), need("total", b()), need("paid", b()), need("back", b()),
                    need("day", s(10)), need("due_day", s(10)), need("note", s(600)), need("ref", s(40)), need("told", i()), need("log", sa.JSON()), need("by", s(40)), need("at", b()))
    op.create_index("ix_money_bills_book_day", "money_bills", ["book_id", "day"]); op.create_index("ux_money_bills_number", "money_bills", ["book_id", "number"], unique=True); op.create_index("ix_money_bills_due", "money_bills", ["state", "due_day"]); op.create_index("ix_money_bills_to_user", "money_bills", ["to_user"])


def downgrade() -> None:
    for t in ("money_bills", "money_entries", "money_members", "money_books"): op.drop_table(t)
