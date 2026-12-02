"""R90 (vibeloop8): jobs marketplace (job_posts, job_applications; interviews reuse call_links) and the credits wallet
(credit_entries: earned/granted only, never bought or cashed out, no ledger/journal rows). All features OFF by default.

Revision ID: a8d3e5f7b901
Revises: c71a0de1f3b1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a8d3e5f7b901'
down_revision: Union[str, Sequence[str], None] = 'c71a0de1f3b1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_posts",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("owner_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", sa.String(40), nullable=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("place", sa.String(120), nullable=True),
        sa.Column("district", sa.String(90), nullable=True),
        sa.Column("pay_text", sa.String(80), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.BigInteger, nullable=False),
        sa.Column("closed_at", sa.BigInteger, nullable=True),
    )
    op.create_index("ix_job_posts_owner_id", "job_posts", ["owner_id"])
    op.create_index("ix_job_posts_status_district", "job_posts", ["status", "district"])
    op.create_index("ix_job_posts_status_created", "job_posts", ["status", "created_at"])
    op.create_table(
        "job_applications",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("job_id", sa.String(40), sa.ForeignKey("job_posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("applicant_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("contact_enc", sa.Text, nullable=True),
        sa.Column("resume_media_id", sa.String(40), nullable=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="sent"),
        sa.Column("interview_at", sa.BigInteger, nullable=True),
        sa.Column("call_link_id", sa.String(40), nullable=True),
        sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("job_id", "applicant_id", name="uq_job_applications_job_applicant"),
    )
    op.create_index("ix_job_applications_job_id", "job_applications", ["job_id"])
    op.create_index("ix_job_applications_applicant_id", "job_applications", ["applicant_id"])
    op.create_table(
        "credit_entries",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer, "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("delta", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("ref", sa.String(60), nullable=True),
        sa.Column("by", sa.String(40), nullable=False, server_default="system"),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_index("ix_credit_entries_user_at", "credit_entries", ["user_id", "at"])
    op.create_index("uq_credit_entries_user_ref", "credit_entries", ["user_id", "ref"], unique=True,
                    postgresql_where=sa.text("ref IS NOT NULL"), sqlite_where=sa.text("ref IS NOT NULL"))   # idempotent grants (vibeloop5)


def downgrade() -> None:
    op.drop_index("uq_credit_entries_user_ref", table_name="credit_entries")
    op.drop_index("ix_credit_entries_user_at", table_name="credit_entries")
    op.drop_table("credit_entries")
    op.drop_index("ix_job_applications_applicant_id", table_name="job_applications")
    op.drop_index("ix_job_applications_job_id", table_name="job_applications")
    op.drop_table("job_applications")
    op.drop_index("ix_job_posts_status_created", table_name="job_posts")
    op.drop_index("ix_job_posts_status_district", table_name="job_posts")
    op.drop_index("ix_job_posts_owner_id", table_name="job_posts")
    op.drop_table("job_posts")
