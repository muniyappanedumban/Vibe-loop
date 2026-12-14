"""R164 supergroups, step 1 of the move from Conv.members (one JSON list per chat) to a members table (tab vibeloop9).

Steps, each safe on its own:
  1. conv_members exists (migration a8c0e2f4b6d9) and every write of Conv.members is mirrored here in the same transaction (the listener
     below sees the before and after of the list at flush, so all 150-odd writers are covered without touching them).
  2. `python -m app.conv_members_backfill` copies the chats written before step 1, in batches, resumable (it keeps its place in kv).
  3. features.membersTable (OFF) moves reads to the table: who is in a chat (get_conv), and paged member lists.
  4. Only when the owner agrees: Conv.members stops being written, and supergroups (limits.supergroupSize) can grow past the JSON list.
Until step 4 the JSON list stays the truth; the table is a copy that the backfill can always rebuild."""
from sqlalchemy import BigInteger, ForeignKey, Index, String, event, inspect
from sqlalchemy.orm import Mapped, Session, mapped_column
from .db import Base
from .models import Conv, now_ms


class ConvMember(Base):
    __tablename__ = "conv_members"
    conv_id: Mapped[str] = mapped_column(ForeignKey("convs.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    joined_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_conv_members_user", "user_id", "conv_id"),)


def sync_rows(conn, cid: str, old: set[str], new: set[str]):
    """Mirror one chat's change. Postgres: one INSERT … ON CONFLICT DO NOTHING and one DELETE."""
    t = ConvMember.__table__
    if (gone := old - new): conn.execute(t.delete().where(t.c.conv_id == cid, t.c.user_id.in_(gone)))
    if (came := new - old):
        rows = [{"conv_id": cid, "user_id": u, "joined_at": now_ms()} for u in came]
        if conn.dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
            conn.execute(insert(t).values(rows).on_conflict_do_nothing())
        else:
            have = {r[0] for r in conn.execute(t.select().with_only_columns(t.c.user_id).where(t.c.conv_id == cid, t.c.user_id.in_(came)))}
            if (rest := [r for r in rows if r["user_id"] not in have]): conn.execute(t.insert(), rest)


@event.listens_for(Session, "after_flush")
def _mirror(session: Session, ctx):
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, Conv): continue
        h = inspect(obj).attrs.members.history
        if not h.added and obj not in session.new: continue
        new = set((h.added[0] if h.added else obj.members) or [])
        old = set((h.deleted[0] if h.deleted else []) or []) if obj not in session.new else set()
        if old != new: sync_rows(session.connection(), obj.id, old, new)
