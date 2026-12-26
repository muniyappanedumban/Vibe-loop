"""Payments reconciliation + refund records. Kept in its own module so it never touches models.py."""
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class Refund(Base):
    """A refund against a paid order. Money is returned in the provider dashboard; this row is the ledger record.
    status: requested -> processed | failed."""
    __tablename__ = "refunds"
    __table_args__ = (Index("ix_refunds_status_at", "status", "at"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rfd"))
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)  # minor units
    reason: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(12), default="requested")
    provider_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    requested_by: Mapped[str] = mapped_column(String(120))
    processed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    processed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class ReconRun(Base):
    """One reconciliation pass: ledger self-checks, optionally compared with a provider settlement file."""
    __tablename__ = "recon_runs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rec"))
    by: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(12), default="ledger")  # ledger | settlement
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    issues: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
