"""VibeLoop Earn tables: creator monetization approval, gift catalog + gifts, creator membership tiers + memberships."""
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class CreatorMonetization(Base):
    """Monetization is never automatic (not by follower count): a creator applies, staff approve per feature."""
    __tablename__ = "creator_monetization"
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending|approved|rejected|suspended
    features: Mapped[dict] = mapped_column(JSON, default=dict)          # {"tips": bool, "gifts": bool, "memberships": bool}
    note: Mapped[str] = mapped_column(String(300), default="")
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class GiftItem(Base):
    __tablename__ = "gift_catalog"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gft"))
    name: Mapped[str] = mapped_column(String(40)); icon: Mapped[str] = mapped_column(String(16))  # VibeMoji id or emoji
    price: Mapped[int] = mapped_column(Integer)  # paise
    animation: Mapped[str] = mapped_column(String(20), default="pop")
    active: Mapped[bool] = mapped_column(Boolean, default=True); sort: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class Gift(Base):
    """A gift sent to a creator. Created when the order is paid (verified webhook), never from the client."""
    __tablename__ = "gifts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gs"))
    order_id: Mapped[str] = mapped_column(String(40), unique=True)
    gift_id: Mapped[str] = mapped_column(String(40)); from_id: Mapped[str] = mapped_column(String(40), index=True); to_id: Mapped[str] = mapped_column(String(40), index=True)
    post_id: Mapped[str | None] = mapped_column(String(40), nullable=True); message: Mapped[str] = mapped_column(String(140), default="")
    amount: Mapped[int] = mapped_column(Integer); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)


class MembershipTier(Base):
    __tablename__ = "membership_tiers"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tier"))
    creator_id: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(40)); price: Mapped[int] = mapped_column(Integer)  # paise per 30 days
    perks: Mapped[list] = mapped_column(JSON, default=list); active: Mapped[bool] = mapped_column(Boolean, default=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class Membership(Base):
    __tablename__ = "memberships"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("mem"))
    tier_id: Mapped[str] = mapped_column(String(40)); creator_id: Mapped[str] = mapped_column(String(40), index=True); member_id: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active|cancelled (runs to end)|expired
    renews_at: Mapped[int] = mapped_column(BigInteger); order_id: Mapped[str] = mapped_column(String(40))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


Index("ix_memberships_order_id", Membership.order_id)      # a payment or a refund looks for its membership
Index("ix_memberships_tier_id", Membership.tier_id)
