"""Counted views (view_quality.py). Neither table says who watched: `viewer` is a keyed mark that differs for every video, so two rows can't be joined to one person."""
from sqlalchemy import JSON, BigInteger, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms


class ViewMark(Base):
    """One person's view of one video (or live) on one India day, once it was watched long enough. Short-lived: gone when its day is closed and the repeat rule no longer needs it."""
    __tablename__ = "view_marks"
    __table_args__ = (UniqueConstraint("item_id", "viewer", "day", name="uq_view_marks_once"), Index("ix_view_marks_day", "day", "kind", "item_id"), Index("ix_view_marks_author", "author_id", "day"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(5))                    # video | live
    author_id: Mapped[str] = mapped_column(String(40))              # whose video it is
    item_id: Mapped[str] = mapped_column(String(40)); viewer: Mapped[str] = mapped_column(String(32)); day: Mapped[str] = mapped_column(String(10))
    state: Mapped[str] = mapped_column(String(5))                   # ok | out | short (a live not watched long enough yet)
    reason: Mapped[str] = mapped_column(String(16), default="")
    ms: Mapped[int] = mapped_column(BigInteger, default=0)          # live: time watched. video: only what a cleared history would lose
    net: Mapped[str] = mapped_column(String(16), default=""); dev: Mapped[str] = mapped_column(String(16), default="")      # the day's marks of the address and the phone
    fresh: Mapped[int] = mapped_column(Integer, default=0)          # 1: a new account
    link: Mapped[int] = mapped_column(Integer, default=0)           # 1: came by a shared link
    last_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class ViewDay(Base):
    """The closed count of one video or live for one India day. This is what the income engine reads. Numbers only, no people."""
    __tablename__ = "view_days"
    __table_args__ = (Index("ix_view_days_author", "author_id", "day"), Index("ix_view_days_state", "state", "day"))
    item_id: Mapped[str] = mapped_column(String(40), primary_key=True); day: Mapped[str] = mapped_column(String(10), primary_key=True)
    kind: Mapped[str] = mapped_column(String(5)); author_id: Mapped[str] = mapped_column(String(40))
    seen: Mapped[int] = mapped_column(Integer, default=0)           # everybody, once a day each
    ok: Mapped[int] = mapped_column(Integer, default=0); ok_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    held: Mapped[int] = mapped_column(Integer, default=0); held_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    out: Mapped[dict] = mapped_column(JSON, default=dict)           # {reason: how many}
    length_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    state: Mapped[str] = mapped_column(String(6), default="closed") # held (waits for staff) | closed
    why: Mapped[list] = mapped_column(JSON, default=list)           # why it is held: keys, staff only
    rules: Mapped[int] = mapped_column(Integer, default=0)          # the number of the rules used
    rev: Mapped[int] = mapped_column(Integer, default=0)            # goes up with every decision: a reader sees that a day changed
    by: Mapped[str] = mapped_column(String(60), default=""); note: Mapped[str] = mapped_column(String(300), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); changed_at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
