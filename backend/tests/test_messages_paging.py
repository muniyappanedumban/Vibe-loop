# Exact paging with before+beforeId: >100 messages in one millisecond are all reachable (chat backup review).
from app import models as M
from app.db import SessionLocal

def test_before_id_pages_same_millisecond(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    db = SessionLocal()
    for i in range(130): db.add(M.ChatMsg(id=f"pg-{i:04d}", conv_id="cv_u1", sender=uid, kind="text", text=f"p{i}", at=7_000_000_000_000))
    db.commit(); db.close()
    seen, cur = set(), None
    for _ in range(10):
        q = f"/conv/cv_u1/messages?limit=100" + (f"&before={cur[0]}&beforeId={cur[1]}" if cur else "")
        page = client.get(q, headers=riya).json()
        if not page: break
        seen |= {m["id"] for m in page if m["id"].startswith("pg-")}; cur = (page[0]["at"], page[0]["id"])
        if len(page) < 100: break
    assert len(seen) == 130
