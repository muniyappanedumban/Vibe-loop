"""R78 Assessment Centre (vibeloop8; proposal .coord/MIGRATION_PROPOSAL_R78_ASSESSMENTS_vibeloop8.md, approved by vibeloop1):
assessment_items (staff-written bank; answers only encrypted) and assessment_attempts (one open per person). features.assessments OFF.

Revision ID: c9a4e2b6d8f1
Revises: b78c0e1d2f3a
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c9a4e2b6d8f1'
down_revision: Union[str, Sequence[str], None] = 'b78c0e1d2f3a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assessment_items",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("area", sa.String(12), nullable=False),
        sa.Column("level", sa.SmallInteger, nullable=False),
        sa.Column("lang", sa.String(8), nullable=False, server_default="en"),
        sa.Column("body", sa.JSON, nullable=False),
        sa.Column("answer_enc", sa.Text, nullable=False),   # crypto_store "enc:" (MASTER_KEY; the R97 re-encrypt job rotates it)
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("author", sa.String(40), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_index("ix_assessment_items_pick", "assessment_items", ["area", "level", "active"])
    op.create_table(
        "assessment_attempts",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area", sa.String(12), nullable=False),
        sa.Column("level", sa.SmallInteger, nullable=False),
        sa.Column("items", sa.JSON, nullable=False),
        sa.Column("score", sa.SmallInteger, nullable=True),
        sa.Column("shown", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("started_at", sa.BigInteger, nullable=False),
        sa.Column("expires_at", sa.BigInteger, nullable=False),
        sa.Column("finished_at", sa.BigInteger, nullable=True),
    )
    op.create_index("ix_assessment_attempts_user_at", "assessment_attempts", ["user_id", "started_at"])
    op.create_index("uq_assessment_attempts_open", "assessment_attempts", ["user_id"], unique=True, postgresql_where=sa.text("finished_at IS NULL"))


def downgrade() -> None:
    op.drop_index("uq_assessment_attempts_open", table_name="assessment_attempts")
    op.drop_index("ix_assessment_attempts_user_at", table_name="assessment_attempts")
    op.drop_table("assessment_attempts")
    op.drop_index("ix_assessment_items_pick", table_name="assessment_items")
    op.drop_table("assessment_items")
