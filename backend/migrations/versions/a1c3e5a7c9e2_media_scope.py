"""Media piece two: media_files.scope (nullable: NULL = audience until computed) and media_uses. No data job: scope is computed on first serve and by the repair.

Revision ID: a1c3e5a7c9e2
Revises: d4f6a8c0e2b5
"""
from alembic import op
import sqlalchemy as sa

revision = "a1c3e5a7c9e2"
down_revision = "d4f6a8c0e2b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("media_files", sa.Column("scope", sa.String(10), nullable=True))
    op.create_table("media_uses", sa.Column("media_id", sa.String(40), primary_key=True), sa.Column("place", sa.String(20), primary_key=True),
                    sa.Column("ref_id", sa.String(40), primary_key=True), sa.Column("audience", sa.String(10), nullable=False), sa.Column("owner_id", sa.String(40), nullable=False))
    op.create_index("ix_media_uses_owner_id", "media_uses", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_media_uses_owner_id", "media_uses"); op.drop_table("media_uses"); op.drop_column("media_files", "scope")
