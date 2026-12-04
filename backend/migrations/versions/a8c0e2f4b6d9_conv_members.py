"""R164 supergroups step 1: conv_members (conv_id, user_id) mirrors Convs.members. A new, empty table: nothing waits on it, nothing is copied here.
The copy is app.conv_members_backfill (batches, resumable), run separately. The JSON list stays the truth until the owner agrees.

Revision ID: a8c0e2f4b6d9
Revises: e6a8b0c2d4f7   (vibeloop4's f7b9c1d3e5a8 goes between the two when both are merged; then this line names it)
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "a8c0e2f4b6d9"
down_revision: Union[str, Sequence[str], None] = "e6a8b0c2d4f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "conv_members" in sa.inspect(op.get_bind()).get_table_names(): return
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")      # the foreign key locks convs briefly: never queue every chat write behind a long transaction
    op.create_table("conv_members",
                    sa.Column("conv_id", sa.String(40), sa.ForeignKey("convs.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("user_id", sa.String(40), primary_key=True),
                    sa.Column("joined_at", sa.BigInteger(), nullable=False))
    op.create_index("ix_conv_members_user", "conv_members", ["user_id", "conv_id"])


def downgrade() -> None:
    op.drop_index("ix_conv_members_user", table_name="conv_members"); op.drop_table("conv_members")
