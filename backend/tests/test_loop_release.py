"""vlq #229: release notes from real reactions, public Drop ↔ private Loop link, Drop expiry."""
from app.db import SessionLocal
from app import models as M, loop_release as LR
from tests.conftest import login


def _loop():
    with SessionLocal() as db:
        db.add(M.Loop(id="lr1", owner_id="usr_riya", title="Chai comedy", template="Comedy short", notes=["Cold open works"],
                      drafts=[{"version": "A"}, {"version": "B"}], members=[]))
        for i, (v, k, t) in enumerate((("A", "share", "loved the punchline"), ("A", "skip", "too long intro"), ("B", "share", "punchline again"), ("B", "share", ""))):
            db.add(M.Reaction(loop_id="lr1", member_id=f"m{i}", version=v, kind=k, text=t))
        db.commit()


def test_notes_link_learnings(client, riya):
    _loop()
    n = client.get("/loops/lr1/release-notes", headers=riya).json()
    assert n["reactions"] == 4 and any("Version B had the highest share rate" in x for x in n["notes"]) and "punchline" in n["text"]
    assert client.get("/loops/lr1/release-notes", headers=login(client, "u4@demo.vibeloop.app")).status_code == 404
    post = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Ep 4 is out"}).json()
    client.put("/loops/lr1/public-post", headers=riya, json={"postId": post["id"]})
    l = client.get(f"/posts/{post['id']}/learnings", headers=riya).json()
    assert l["linked"] and l["loop"]["notes"] == ["Cold open works"]
    assert client.get(f"/posts/{post['id']}/learnings", headers=login(client, "u4@demo.vibeloop.app")).status_code == 404   # private


def test_drop_expiry(client, riya):
    post = client.post("/posts", headers=riya, json={"kind": "thought", "text": "48h only"}).json()
    assert client.put(f"/posts/{post['id']}/expiry", headers=riya, json={"at": M.now_ms() + 60_000}).status_code == 400
    assert client.put(f"/posts/{post['id']}/expiry", headers=riya, json={"at": M.now_ms() + 3_600_000}).json()["expiresAt"]
    with SessionLocal() as db:
        r = db.get(M.KV, ("postExpiry", "index")); r.value = {post["id"]: M.now_ms() - 1}; db.commit()
        assert LR.expire_due(db) == 1 and db.get(M.Post, post["id"]).hidden


def test_drop_expiry_window_is_admin_limit(client, riya, admin):
    post = client.post("/posts", headers=riya, json={"kind": "thought", "text": "expiry limits"}).json()
    assert client.get("/app-config").json()["limits"]["postExpiryMaxDays"] == 365
    assert client.put("/admin/config/base", headers=admin, json={"limits": {"postExpiryMinMin": 60, "postExpiryMaxDays": 7}}).status_code in (200, 201)
    try:
        assert client.put(f"/posts/{post['id']}/expiry", headers=riya, json={"at": M.now_ms() + 30 * 60_000}).status_code == 400
        assert client.put(f"/posts/{post['id']}/expiry", headers=riya, json={"at": M.now_ms() + 8 * 86_400_000}).status_code == 400
        assert client.put(f"/posts/{post['id']}/expiry", headers=riya, json={"at": M.now_ms() + 2 * 86_400_000}).status_code == 200
    finally:
        client.put("/admin/config/base", headers=admin, json={"limits": {"postExpiryMinMin": 10, "postExpiryMaxDays": 365}})
