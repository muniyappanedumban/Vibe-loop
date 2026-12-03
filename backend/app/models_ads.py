"""Adworks tables: advertiser accounts, prepaid ad wallet, campaigns, delivery events."""
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class Advertiser(Base):
    """A business account. Verification is manual (staff) before any campaign can run."""
    __tablename__ = "advertisers"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("adv"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    business_name: Mapped[str] = mapped_column(String(120)); legal_name: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str] = mapped_column(String(200)); phone: Mapped[str] = mapped_column(String(30), default="")
    category: Mapped[str] = mapped_column(String(40)); website: Mapped[str] = mapped_column(String(300), default="")
    address: Mapped[str] = mapped_column(String(300), default=""); tax_id: Mapped[str] = mapped_column(String(40), default="")
    representative: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending|verified|rejected|suspended
    review_note: Mapped[str] = mapped_column(String(300), default=""); reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class AdWalletEntry(Base):
    """Prepaid balance movements (paise). topup (+), spend (-), refund (+ back to wallet), adjust (±). Idempotent."""
    __tablename__ = "ad_wallet_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("awe"))
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(10)); amount: Mapped[int] = mapped_column(Integer)
    order_id: Mapped[str | None] = mapped_column(String(40), nullable=True); campaign_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    idem: Mapped[str] = mapped_column(String(120), unique=True); note: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)


class Campaign(Base):
    __tablename__ = "ad_campaigns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cmp"))
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(20), default="sponsored_post")  # sponsored_post | profile_promotion
    objective: Mapped[str] = mapped_column(String(16), default="reach")      # reach | engagement | profile_visits | clicks
    post_id: Mapped[str | None] = mapped_column(String(40), nullable=True)   # creative = an existing post of the advertiser
    creative: Mapped[dict] = mapped_column(JSON, default=dict)               # {title, body, cta, url, mediaUrl}
    pricing: Mapped[str] = mapped_column(String(8), default="cpm")           # cpm | fixed
    budget: Mapped[int] = mapped_column(Integer)                             # paise, total
    daily_cap: Mapped[int | None] = mapped_column(Integer, nullable=True)    # paise per day (pacing)
    start_at: Mapped[int] = mapped_column(BigInteger); end_at: Mapped[int] = mapped_column(BigInteger)
    targeting: Mapped[dict] = mapped_column(JSON, default=dict)              # {countries:[], interests:[], adultsOnly: bool}
    placements: Mapped[list] = mapped_column(JSON, default=lambda: ["feed"])
    status: Mapped[str] = mapped_column(String(12), default="draft", index=True)  # draft|pending|changes|approved|active|paused|completed|rejected|cancelled|on_hold|archived (ad_review)
    review_note: Mapped[str] = mapped_column(String(300), default=""); reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    spent: Mapped[int] = mapped_column(Integer, default=0); impressions: Mapped[int] = mapped_column(Integer, default=0); clicks: Mapped[int] = mapped_column(Integer, default=0)
    cpm_rate: Mapped[int] = mapped_column(Integer, default=0)                # paise per 1000 impressions, locked at approval
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class AdEvent(Base):
    """A valid delivery event. Impressions are deduplicated per user per campaign per hour; clicks per user per campaign per day."""
    __tablename__ = "ad_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[str] = mapped_column(String(40)); user_id: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(10)); session: Mapped[str] = mapped_column(String(40), default="")
    dedupe: Mapped[str] = mapped_column(String(140), unique=True)
    cost: Mapped[int] = mapped_column(Integer, default=0); day: Mapped[str] = mapped_column(String(10))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_ad_events_campaign_day", "campaign_id", "day"), Index("ix_ad_events_user_day", "user_id", "day"))


Index("ix_ad_campaigns_post_id", Campaign.post_id)
Index("ix_ad_wallet_entries_order_id", AdWalletEntry.order_id)
