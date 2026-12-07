"""R104 (vibeloop2): convs.last_at, the newest delivered message, so the inbox is ordered and paged in SQL. Nullable, no default: adding it
is a catalogue change only (no table rewrite); then it is filled in batches from each chat's newest message, so the inbox order
does not jump after the deploy. Chats with no message keep NULL and sort by their creation time.

Revision ID: e6f8b0d2c4a5
Revises: d5e7a9c1b3f4
"""
import time
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e6f8b0d2c4a5'
down_revision: Union[str, Sequence[str], None] = 'd5e7a9c1b3f4'
branch_labels = None
depends_on = None


BATCH = 500      # marking these chats read waits until their batch is done
# A planned message that waits or was never sent has a time in the future (chat_due.py): not delivered, so not the chat's newest
FILL = ("UPDATE convs SET last_at = (SELECT max(m.at) FROM chat_messages m WHERE m.conv_id = convs.id AND m.at <= :now) "
        "WHERE id IN :ids AND last_at IS NULL")


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SET LOCAL lock_timeout = '5s'")      # waiting for convs would hold up every chat: it gives up instead, and can be run again
        op.execute("ALTER TABLE convs ADD COLUMN IF NOT EXISTS last_at BIGINT")      # already there when the filling below was cut off
    else: op.add_column("convs", sa.Column("last_at", sa.BigInteger(), nullable=True))
    # Backfill: last_at = the newest message of each chat, in id-ordered batches of BATCH chats, each its own transaction (short locks,
    # no long rewrite); chats with no message keep NULL (they sort by their creation time, which is right for them).
    bind = op.get_bind()
    with op.get_context().autocommit_block():
        after = ""
        while True:
            ids = [r[0] for r in bind.exec_driver_sql("SELECT id FROM convs WHERE id > %s ORDER BY id LIMIT %s" if bind.dialect.name == "postgresql"
                                                      else "SELECT id FROM convs WHERE id > ? ORDER BY id LIMIT ?", (after, BATCH)).fetchall()]
            if not ids: break
            bind.execute(sa.text(FILL).bindparams(sa.bindparam("ids", expanding=True)), {"ids": ids, "now": int(time.time() * 1000)})
            after = ids[-1]


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql": op.execute("SET LOCAL lock_timeout = '5s'")
    op.drop_column("convs", "last_at")
