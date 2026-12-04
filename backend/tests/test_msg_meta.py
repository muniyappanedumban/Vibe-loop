"""P02/P18 in Hush: the Forwarded label (a count only) and the earlier texts of an edited message. Both OFF by default; the texts go with the message."""
import pytest
from sqlalchemy import select
from app import models as M, erase_extra
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v6 import u

@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("editHistory", "forwardLabel"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()

def send(c, h, text="v1"): return c.post("/conv/cv_u1/messages", headers=h, json={"text": text}).json()
def edit(c, h, m, *texts):
    for t in texts: assert c.patch(f"/messages/{m['id']}", headers=h, json={"text": t}).status_code == 200
def meta(mid):
    with SessionLocal() as db: return db.scalar(select(M.ChatMsg.meta).where(M.ChatMsg.id == mid))
def elsewhere(c, h): return next(x["id"] for x in c.get("/conv", headers=h).json() if x["id"] != "cv_u1" and not x.get("request") and not x.get("group"))

def test_off_keeps_and_shows_nothing(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("editHistory", "forwardLabel"): monkeypatch.setitem(BASE["features"], k, False)      # ON by default (the released app has them)
    cache.clear()
    m = send(client, riya); edit(client, riya, m, "v2")
    f = client.post(f"/messages/{m['id']}/forward", headers=riya, json={"convId": elsewhere(client, riya)}).json()
    assert not {"editCount", "forwarded", "forwardedMany"} & {*m, *f} and meta(m["id"]) is None and meta(f["id"]) is None
    assert client.get(f"/messages/{m['id']}/edits", headers=riya).status_code == 404

def test_earlier_texts(client, riya, on):
    m = send(client, riya); edit(client, riya, m, "v2", "v2", "v3")      # the same words again are no new version
    r = client.get(f"/messages/{m['id']}/edits", headers=u(client, "u1")).json()
    assert [v["text"] for v in r["versions"]] == ["v1", "v2"] and r["current"] == "v3"
    assert client.get(f"/messages/{m['id']}/edits", headers=u(client, "u2")).status_code == 404      # not in the chat
    edit(client, riya, m, *[f"w{i}" for i in range(7)]); assert len(meta(m["id"])["hist"]) == 5

def test_forwarded_is_a_count(client, riya, on):
    m = send(client, riya); to = elsewhere(client, riya); assert m["forwarded"] is False
    for n in range(1, 7):
        m = client.post(f"/messages/{m['id']}/forward", headers=riya, json={"convId": to}).json()
        assert (m["forwarded"], m["forwardedMany"], meta(m["id"])) == (True, n >= 5, {"fwd": min(n, 5)})

@pytest.mark.parametrize("way", ["unsend", "removed", "expired", "erased"])
def test_they_go_with_the_message(client, riya, on, way):
    m = send(client, riya); edit(client, riya, m, "v2"); mid = m["id"]; assert meta(mid)
    if way == "unsend": assert client.delete(f"/messages/{mid}", headers=riya).status_code == 200
    with SessionLocal() as db:
        x = db.get(M.ChatMsg, mid)
        if way == "removed": x.deleted, x.text = True, ""      # as a group admin's and Speak Up's removal do
        if way == "expired": x.expires_at = 1
        if way == "erased": erase_extra._earlier_texts(db, x.sender)
        db.commit()
    if way == "expired":
        assert client.get(f"/messages/{mid}/edits", headers=riya).status_code == 404
        from app import chat_privacy
        with SessionLocal() as db: chat_privacy.sweep(db); assert db.get(M.ChatMsg, mid) is None
    else: assert meta(mid) is None

def test_switched_off_they_are_hidden_and_kept(client, riya, on, monkeypatch):
    """The released version keeps and shows them, and this one starts OFF: an upgrade must not delete what people have."""
    from app import chat_privacy
    m = send(client, riya); edit(client, riya, m, "v2"); url = f"/messages/{m['id']}/edits"
    seen = client.get(url, headers=riya).json()["versions"]; assert len(seen) == 1
    monkeypatch.setitem(BASE["features"], "editHistory", False); cache.clear()
    with SessionLocal() as db: chat_privacy.sweep(db)
    assert client.get(url, headers=riya).status_code == 404 and meta(m["id"])["hist"]
    monkeypatch.setitem(BASE["features"], "editHistory", True); cache.clear()
    assert client.get(url, headers=riya).json()["versions"] == seen


def test_forward_and_edit_history(client, riya, on):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "v1"}).json()
    for t in ("v2", "v3"): client.patch(f"/messages/{m['id']}", headers=riya, json={"text": t})
    h = client.get(f"/messages/{m['id']}/edits", headers=u(client, "u1")).json()
    assert [v["text"] for v in h["versions"]] == ["v1", "v2"] and h["current"] == "v3"
    assert client.get(f"/messages/{m['id']}/edits", headers=u(client, "u2")).status_code == 404  # not a member
    row = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == m["id"])
    assert row["editCount"] == 2 and row["edited"] and row["forwarded"] is False
    other = next(c["id"] for c in client.get("/conv", headers=riya).json() if c["id"] != "cv_u1" and not c.get("request"))
    f = client.post(f"/messages/{m['id']}/forward", headers=riya, json={"convId": other}).json()
    assert f["forwarded"] is True and "from" not in str(f.get("forwardedFrom", ""))
    for i in range(6): client.patch(f"/messages/{m['id']}", headers=riya, json={"text": f"again {i}"})      # the same words twice are no new version
    assert len(client.get(f"/messages/{m['id']}/edits", headers=riya).json()["versions"]) == 5  # capped
    client.delete(f"/messages/{m['id']}", headers=riya)
    assert client.get(f"/messages/{m['id']}/edits", headers=riya).json()["versions"] == []
