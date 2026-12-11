"""R170 InstallTrack: install_events (installtrack.py). A new table, so its indexes are made with it (nothing waits on an empty table).
user_id is nullable: only a known adult is ever named; erased with the person (erase_extra.TABLES) and in "Download my data".

Revision ID: c0e2f4a6b8d1
Revises: b9d1f3a5c7e2
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "c0e2f4a6b8d1"
down_revision: Union[str, Sequence[str], None] = "b9d1f3a5c7e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "install_events" in sa.inspect(op.get_bind()).get_table_names(): return
    op.create_table("install_events",
                    sa.Column("id", sa.String(40), primary_key=True),
                    sa.Column("product_id", sa.String(40), nullable=False), sa.Column("stage", sa.String(14), nullable=False), sa.Column("event_id", sa.String(80), nullable=False),
                    sa.Column("campaign_id", sa.String(40), nullable=True), sa.Column("creative_id", sa.String(40), nullable=True),
                    sa.Column("placement_id", sa.String(40), nullable=True), sa.Column("zone_id", sa.String(40), nullable=True),
                    sa.Column("platform", sa.String(8), nullable=False), sa.Column("source", sa.String(10), nullable=False),
                    sa.Column("class", sa.String(14), nullable=False), sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
                    sa.Column("at", sa.BigInteger(), nullable=False),
                    sa.UniqueConstraint("product_id", "stage", "event_id", name="uq_install_events_once"))
    op.create_index("ix_install_events_product_at", "install_events", ["product_id", "at"])
    op.create_index("ix_install_events_campaign_stage", "install_events", ["campaign_id", "stage"])


def downgrade() -> None:
    op.drop_index("ix_install_events_campaign_stage", table_name="install_events"); op.drop_index("ix_install_events_product_at", table_name="install_events")
    op.drop_table("install_events")
