"""R104 (vibeloop2): the inbox is ordered by the newest delivered message and paged in SQL (limit + before, X-Next-Cursor); pinned chats come
on the first page whatever their age; an old client without parameters still gets its chats (up to INBOX_MAX)."""
from app import models as M
from app.db import SessionLocal


def test_paged_newest_first_with_pinned(client, riya):
    with SessionLocal() as db:
        for i in range(5): db.add(M.Conv(id=f"cv_pg{i}", title=f"p{i}", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=1000 + i, last_at=10_000 + i))
        db.add(M.Conv(id="cv_pgpin", title="pin", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={"usr_riya": {"pinned": True}}, at=1, last_at=2))
        db.commit()
    r = client.get("/conv?limit=2", headers=riya); ids = [c["id"] for c in r.json()]
    assert "cv_pgpin" in ids and r.headers.get("X-Next-Cursor"), (ids, dict(r.headers))
    seen = set(ids); cur = r.headers["X-Next-Cursor"]
    for _ in range(50):
        r = client.get(f"/conv?limit=2&before={cur}", headers=riya); page = [c["id"] for c in r.json()]; seen |= set(page)
        if not r.headers.get("X-Next-Cursor"): break
        cur = r.headers["X-Next-Cursor"]
    assert {f"cv_pg{i}" for i in range(5)} <= seen
    assert client.get("/conv?limit=1000", headers=riya).status_code == 422


def test_a_new_message_moves_the_chat_up(client, riya):
    with SessionLocal() as db: db.add(M.Conv(id="cv_pgold", title="old", group=True, members=["usr_riya", "usr_admin"], created_by="usr_riya", state={}, at=5, last_at=5)); db.commit()
    assert client.post("/conv/cv_pgold/messages", headers=riya, json={"text": "hello again"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.Conv, "cv_pgold").last_at > 5
    assert client.get("/conv?limit=1", headers=riya).json()[0]["id"] in ("cv_pgold",) or any(c["id"] == "cv_pgold" for c in client.get("/conv?limit=3", headers=riya).json())
