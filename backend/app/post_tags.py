"""R104 (vibeloop2; approved by vibeloop1): post_tags, one row per (tag, post), so hashtag suggestions and tag search read an index instead of
unnesting the tags of every public post. Kept in step with posts.tags by ONE path: an ORM flush hook below, so every writer (create,
erasure's emptying, seed, any later edit) is covered without being called; nothing may write posts.tags outside the ORM (test_post_tags).
Rows carry no visibility: readers still join posts and apply every rule (hidden, scheduled, audience, private, blocked, leaving)."""
from sqlalchemy import String, BigInteger, ForeignKey, Index, event, delete
from sqlalchemy.orm import Mapped, mapped_column, Session, relationship
from .db import Base
from . import models as M

MAX_TAG = 40


class PostTag(Base):
    __tablename__ = "post_tags"
    tag: Mapped[str] = mapped_column(String(MAX_TAG), primary_key=True)            # lower case, no leading '#'
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
    author_id: Mapped[str] = mapped_column(String(40))
    at: Mapped[int] = mapped_column(BigInteger)
    post = relationship(M.Post, passive_deletes=True, viewonly=False)   # an explicit dependency: the post row is written before its tag rows
    __table_args__ = (Index("ix_post_tags_tag_at", "tag", "at"), Index("ix_post_tags_post", "post_id"))


def norm(t) -> str | None:
    """The search's own rule (routes_search2.tag_norm) cut to the column; mentions (@…) and empty ones are not hashtags."""
    s = str(t or "").replace("\x00", "").strip().lstrip("#").lower()[:MAX_TAG]      # posts.tags (JSON) keeps a zero character, this text column refuses it
    return s if s and not s.startswith("@") else None


def rows_for(p: M.Post) -> list[PostTag]:
    seen = dict.fromkeys(x for x in (norm(t) for t in (p.tags if isinstance(p.tags, list) else []) if isinstance(t, str)) if x)
    return [PostTag(tag=t, post_id=p.id, author_id=p.author_id, at=p.at or M.now_ms()) for t in seen]


@event.listens_for(Session, "before_flush")
def _sync(session: Session, ctx, instances):
    """A post that is new, or whose tags changed, gets its post_tags rows rewritten in the same transaction."""
    from sqlalchemy import inspect as sa_inspect
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, M.Post): continue
        st = sa_inspect(obj)
        if obj in session.new or st.attrs.tags.history.has_changes():
            if obj not in session.new: session.execute(delete(PostTag).where(PostTag.post_id == obj.id))
            if obj.id is None: obj.id = M.nid("p")          # the column's own default, taken now so the tag rows can name it
            session.add_all(rows_for(obj))


event.listen(PostTag.__table__, "after_create", __import__("sqlalchemy").DDL(
    "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN CREATE INDEX IF NOT EXISTS ix_post_tags_tag_trgm ON post_tags USING gin (tag gin_trgm_ops); END IF; END $$;"
).execute_if(dialect="postgresql"))   # DDL-only like the other *_trgm indexes (roundtrip compare leaves *_trgm out)
