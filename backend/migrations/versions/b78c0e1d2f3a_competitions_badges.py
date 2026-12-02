"""R78 (owner resumed 2 Dec): competitions, competition_entries, competition_matches, badges. All OFF (features.competitions/passport).

Revision ID: b78c0e1d2f3a
Revises: a8d3e5f7b901
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b78c0e1d2f3a'
down_revision: Union[str, Sequence[str], None] = 'a8d3e5f7b901'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("competitions",
        sa.Column("id", sa.String(40), primary_key=True), sa.Column("game", sa.String(30), nullable=False), sa.Column("title", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(6), nullable=False), sa.Column("team_min", sa.Integer, nullable=False), sa.Column("team_max", sa.Integer, nullable=False),
        sa.Column("entry_max", sa.Integer, nullable=False), sa.Column("adults_only", sa.Boolean, nullable=False), sa.Column("status", sa.String(10), nullable=False),
        sa.Column("starts_at", sa.BigInteger, nullable=True), sa.Column("bracket", sa.JSON, nullable=False), sa.Column("created_by", sa.String(40), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False))
    op.create_index("ix_competitions_status_at", "competitions", ["status", "at"])
    op.create_table("competition_entries",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("competition_id", sa.String(40), sa.ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(60), nullable=False), sa.Column("captain_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("members", sa.JSON, nullable=False), sa.Column("status", sa.String(10), nullable=False), sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("competition_id", "captain_id", name="uq_competition_entries_captain"))
    op.create_index("ix_competition_entries_competition_id", "competition_entries", ["competition_id"])
    op.create_index("ix_competition_entries_captain_id", "competition_entries", ["captain_id"])
    op.create_table("competition_matches",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("competition_id", sa.String(40), sa.ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("round", sa.Integer, nullable=False), sa.Column("slot", sa.Integer, nullable=False),
        sa.Column("a_entry", sa.String(40), nullable=True), sa.Column("b_entry", sa.String(40), nullable=True), sa.Column("session_id", sa.String(40), nullable=True),
        sa.Column("winner_entry", sa.String(40), nullable=True), sa.Column("result_sig", sa.String(128), nullable=True), sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("competition_id", "round", "slot", name="uq_competition_matches_slot"))
    op.create_index("ix_competition_matches_competition_id", "competition_matches", ["competition_id"])
    op.create_index("ix_competition_matches_session_id", "competition_matches", ["session_id"])
    op.create_table("badges",
        sa.Column("id", sa.String(40), primary_key=True), sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(40), nullable=False), sa.Column("source", sa.String(12), nullable=False), sa.Column("ref", sa.String(60), nullable=False),
        sa.Column("verified_by", sa.String(60), nullable=False), sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("user_id", "code", "ref", name="uq_badges_user_code_ref"))
    op.create_index("ix_badges_user_id", "badges", ["user_id"])


def downgrade() -> None:
    op.drop_table("badges"); op.drop_table("competition_matches"); op.drop_table("competition_entries"); op.drop_table("competitions")
