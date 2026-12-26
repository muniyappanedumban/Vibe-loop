"""Orders and rides asked for inside LoopVib. They are made, paid, cancelled and refunded by the other app; here is only what a person needs to find them again.
Never here: address, phone, card, money movement, a driver's place. `text_enc` (what was ordered) is encrypted at rest and goes with the person."""
from sqlalchemy import String, BigInteger, Integer, Text, ForeignKey, UniqueConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from .models import Base, nid, now_ms


class OneTapOrder(Base):
    __tablename__ = "onetap_orders"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("oto"))
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)      # an erasure deletes the whole row (routes_trust: every table with a key to users); empty after the person took it away or it was purged
    app: Mapped[str] = mapped_column(String(12)); client_key: Mapped[str] = mapped_column(String(40)); asked_hash: Mapped[str] = mapped_column(String(64))
    remote_ref: Mapped[str | None] = mapped_column(String(80), nullable=True); state: Mapped[str] = mapped_column(String(12), default="unknown")
    total_minor: Mapped[int | None] = mapped_column(Integer, nullable=True); currency: Mapped[str | None] = mapped_column(String(3), nullable=True)      # only as the other app answered
    text_enc: Mapped[str | None] = mapped_column(Text, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    purge_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (UniqueConstraint("user_id", "app", "client_key", name="uq_onetap_once"), Index("ix_onetap_user_at", "user_id", "at"), Index("ix_onetap_orders_purge_at", "purge_at", postgresql_where=text("purge_at IS NOT NULL")), Index("ix_onetap_app_state", "app", "state"), Index("ix_onetap_remote", "app", "remote_ref"))


class OneTapEvent(Base):
    """A message of the other app's server, taken once. Purged after 90 days."""
    __tablename__ = "onetap_events"
    app: Mapped[str] = mapped_column(String(12), primary_key=True); event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
