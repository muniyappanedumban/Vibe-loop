"""Pulse Signals: per-viewer, per-day post view + watch-time records. Own module so models.py stays untouched."""
from sqlalchemy import String, Integer, BigInteger, Boolean, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms


class PostView(Base):
    """One row per (post, viewer, day). First row of the day bumps Post.views (unique daily views);
    later pings only add watch time / completion. Authors viewing their own posts are not recorded."""
    __tablename__ = "post_views"
    __table_args__ = (UniqueConstraint("post_id", "viewer_id", "day", name="uq_post_views_post_viewer_day"),
                      Index("ix_post_views_post_day", "post_id", "day"), Index("ix_post_views_viewer_last", "viewer_id", "last_at"), Index("ix_post_views_day_post", "day", "post_id"))   # R104: ranking's "seen lately"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"))
    viewer_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[str] = mapped_column(String(10))  # UTC YYYY-MM-DD
    watch_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    pings: Mapped[int] = mapped_column(Integer, default=1)
    source: Mapped[str] = mapped_column(String(16), default="feed")  # feed | flicks | profile | search | share | other
    ok_ms: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")      # view_quality.py: the part of watch_ms the server's clock allows
    qual: Mapped[str | None] = mapped_column(String(3), nullable=True)                  # view_quality.py: ok | out | had, once it is decided
    first_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    last_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


def completion_rates(db, post_ids) -> dict:
    """{post_id: share of viewer-days that finished the post (0..1)} for ranking (Ledger L3). Missing posts → absent."""
    from sqlalchemy import select, func
    ids = list(post_ids)
    if not ids: return {}
    from .db import among
    rows = db.execute(select(PostView.post_id, func.avg(PostView.completed.cast(Integer))).where(among(PostView.post_id, ids))
                      .group_by(PostView.post_id)).all()
    return {pid: float(r or 0) for pid, r in rows}
