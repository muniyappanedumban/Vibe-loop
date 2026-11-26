"""Hush broadcast channels (vlq #75): one owner posts to many subscribers. Own module so models.py stays untouched."""
from sqlalchemy import String, Text, Integer, BigInteger, Boolean, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class HushChannel(Base):
    __tablename__ = "hush_channels"
    __table_args__ = (Index("ix_hush_channels_public_subs", "public", "subscribers"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("chn"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60)); about: Mapped[str] = mapped_column(String(300), default="")
    public: Mapped[bool] = mapped_column(Boolean, default=True); suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    subscribers: Mapped[int] = mapped_column(Integer, default=0); posts: Mapped[int] = mapped_column(Integer, default=0)
    last_post_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class ChannelSub(Base):
    __tablename__ = "hush_channel_subs"
    channel_id: Mapped[str] = mapped_column(ForeignKey("hush_channels.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    muted: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class ChannelPost(Base):
    __tablename__ = "hush_channel_posts"
    __table_args__ = (Index("ix_hush_channel_posts_channel_at", "channel_id", "at"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cp"))
    channel_id: Mapped[str] = mapped_column(ForeignKey("hush_channels.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text, default=""); media_url: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reactions: Mapped[dict] = mapped_column(JSON, default=dict); deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); edited_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class ChannelReaction(Base):
    __tablename__ = "hush_channel_reactions"
    post_id: Mapped[str] = mapped_column(ForeignKey("hush_channel_posts.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    emoji: Mapped[str] = mapped_column(String(12))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
