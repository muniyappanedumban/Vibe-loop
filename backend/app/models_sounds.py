"""Soundboard: sound catalogue + which posts use which sound. Own module so models.py stays untouched."""
from sqlalchemy import String, Integer, BigInteger, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class Sound(Base):
    """A reusable sound. source=library (added by staff, licensed) or original (a creator's own recording/upload).
    status: active | hidden (staff hid it: not listed, can't be newly used; existing posts keep playing)."""
    __tablename__ = "sounds"
    __table_args__ = (Index("ix_sounds_status_uses", "status", "uses"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("snd"))
    title: Mapped[str] = mapped_column(String(80))
    artist: Mapped[str] = mapped_column(String(80), default="")
    url: Mapped[str] = mapped_column(String(120))            # /media/<id>.<ext>, kind audio
    duration_sec: Mapped[int] = mapped_column(Integer, default=0)
    cover_url: Mapped[str | None] = mapped_column(String(120), nullable=True)
    genre: Mapped[str] = mapped_column(String(30), default="")
    source: Mapped[str] = mapped_column(String(12), default="original")  # library | original
    status: Mapped[str] = mapped_column(String(10), default="active")
    uses: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class PostSound(Base):
    __tablename__ = "post_sounds"
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
    sound_id: Mapped[str] = mapped_column(ForeignKey("sounds.id"), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
