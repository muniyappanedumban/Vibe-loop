"""Group calls (mesh): one row per call in a group conversation. participants = [{id, joinedAt, leftAt|null}]."""
from sqlalchemy import String, BigInteger, JSON, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class GroupCall(Base):
    __tablename__ = "group_calls"
    __table_args__ = (Index("ix_group_calls_conv_ended", "conv_id", "ended_at"), Index("ix_group_calls_started_at", "started_at"))
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gcall"))
    conv_id: Mapped[str] = mapped_column(ForeignKey("convs.id", ondelete="CASCADE"))
    started_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    media: Mapped[str] = mapped_column(String(8), default="audio")      # audio | video
    participants: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    ended_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
