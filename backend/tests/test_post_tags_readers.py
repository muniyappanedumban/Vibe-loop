import pytest
from app.db import engine
pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="the search uses pg_trgm / jsonb (Postgres)")
"""R104 post_tags part 2 (vibeloop2): hashtag suggestions and tag search read post_tags, yet show only what the person may see — a hidden,
scheduled, non-public (suggestions) or private-not-followed post, or a blocked author's, never counts and never appears."""
from app import models as M
from app.db import SessionLocal
from app.routes_search2 import tags, tag_posts


def _post(db, pid, author="usr_admin", **kw):
    db.add(M.Post(id=pid, author_id=author, kind="thought", text="t", tags=["#Zqtag"], **kw)); db.flush()


def test_visible_only(client):          # client builds the schema
    with SessionLocal() as db:
        _post(db, "p_zq_ok")
        _post(db, "p_zq_hidden", hidden=True)
        _post(db, "p_zq_later", publish_at=M.now_ms() + 86_400_000)
        _post(db, "p_zq_circle", audience="circle")
        db.merge(M.User(id="usr_zqblk", email="zqblk@test.example", handle="@zqblk", name="Zq", role="user", password_hash="!x")); db.commit()     # a person of its own, committed before any post names it (fixture)
        db.add(M.Edge(user_id="usr_riya", kind="block", target="usr_zqblk")); _post(db, "p_zq_blocked", author="usr_zqblk")
        db.commit()
        u = db.get(M.User, "usr_riya")
        got = tags(db, u, "zqtag", 10); assert got and got[0]["tag"] == "#zqtag" and got[0]["posts"] == 1, got      # only p_zq_ok counts
        ids = [p.id for p in tag_posts(db, u, "#ZQTAG", 10)]
        assert ids == ["p_zq_ok"], ids
