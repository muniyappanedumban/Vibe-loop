"""HGV2-13/14 lead forms + inbox: lead_forms, lead_placements, lead_responses (encrypted answers, one per person per form)

Revision ID: e3b5c7d9f1a4
Revises: d2a4b6c8e0f1
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e3b5c7d9f1a4'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("lead_forms",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("owner_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(80), nullable=False), sa.Column("purpose", sa.String(300), nullable=False),
        sa.Column("template", sa.String(24), nullable=False, server_default="custom"),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("spec", sa.JSON, nullable=False),
        sa.Column("retention_days", sa.Integer, nullable=False, server_default="90"),
        sa.Column("expires_at", sa.BigInteger, nullable=True), sa.Column("target_count", sa.Integer, nullable=True),
        sa.Column("status", sa.String(10), nullable=False, server_default="active"),
        sa.Column("at", sa.BigInteger, nullable=False))
    op.create_table("lead_placements",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("form_id", sa.String(40), sa.ForeignKey("lead_forms.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("kind", sa.String(10), nullable=False), sa.Column("ref_id", sa.String(40), nullable=True),
        sa.Column("code", sa.String(24), nullable=False, unique=True),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("views", sa.Integer, nullable=False, server_default="0"), sa.Column("duplicates", sa.Integer, nullable=False, server_default="0"),
        sa.Column("at", sa.BigInteger, nullable=False))
    op.create_table("lead_responses",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("form_id", sa.String(40), sa.ForeignKey("lead_forms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("form_version", sa.Integer, nullable=False),
        sa.Column("placement_id", sa.String(40), nullable=True), sa.Column("user_id", sa.String(40), nullable=True),
        sa.Column("dedupe_key", sa.String(64), nullable=False), sa.Column("answers", sa.Text, nullable=False),
        sa.Column("marketing_opt_in", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(12), nullable=False, server_default="new"),
        sa.Column("assignee", sa.String(40), nullable=True), sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("purge_at", sa.BigInteger, nullable=False), sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("form_id", "dedupe_key", name="uq_lead_responses_form_dedupe"))
    op.create_index("ix_lead_responses_form_at", "lead_responses", ["form_id", "at"])


def downgrade() -> None:
    op.drop_index("ix_lead_responses_form_at", table_name="lead_responses")
    op.drop_table("lead_responses"); op.drop_table("lead_placements"); op.drop_table("lead_forms")
