"""Orbit Map: opt-in, time-limited friend location sharing. Own module so models.py stays untouched.

OrbitShare: one row per (owner → viewer) share. It is always time-bounded (expires_at) and ends early when the owner
stops it, the viewer hides it, they stop being friends or either blocks the other. Ended rows keep only metadata (no
coordinates) for 30 days, then they are deleted.
OrbitPosition: the owner's LAST position only, never a history. It is stored only while at least one share is
active, rounded to the finest precision an active share allows (2 decimals ≈ 1.1 km by default, 4 ≈ 11 m only when
the owner chose "precise"), and deleted when sharing ends.
"""
from sqlalchemy import String, BigInteger, Float, ForeignKey, Index, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class OrbitShare(Base):
    __tablename__ = "orbit_shares"
    __table_args__ = (Index("ix_orbit_shares_owner_ended", "owner_id", "ended_at"),
                      Index("ix_orbit_shares_viewer_ended", "viewer_id", "ended_at"),
                      CheckConstraint("precision in ('approx', 'precise')", name="ck_orbit_shares_precision"),
                      CheckConstraint("expires_at > started_at", name="ck_orbit_shares_window"))
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("orb"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    viewer_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    precision: Mapped[str] = mapped_column(String(8), default="approx")
    started_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    expires_at: Mapped[int] = mapped_column(BigInteger)
    ended_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(12), nullable=True)  # stopped|hidden|expired|unfriended|blocked


class OrbitPosition(Base):
    __tablename__ = "orbit_positions"
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
