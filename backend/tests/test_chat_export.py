"""R21 chat PDF export: off by default; members only; a pending request can't export; the PDF holds what this person
can see (not their delete-for-me, not view-once, not scheduled), E2EE shown as encrypted; rate-limited; no markup injection."""
import pytest
from app.config_resolver import BASE
from app import models as M, routes_chat_export as X
from app.db import SessionLocal
from tests.test_live import person


def friends(a, b):
    with SessionLocal() as db: db.merge(M.Friend(user_id=a, friend_id=b)); db.merge(M.Friend(user_id=b, friend_id=a)); db.commit()

def dm(c, h, to): return c.post("/conv", headers=h, json={"members": [to]})

def send(c, h, cid, t="hi"): return c.post(f"/conv/{cid}/messages", headers=h, json={"text": t})


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "chatExport", True)


def test_off_by_default(client):
    a = person("usr_cx_a"); person("usr_cx_b"); friends("usr_cx_a", "usr_cx_b")
    cid = dm(client, a, "usr_cx_b").json()["id"]
    assert client.get(f"/conv/{cid}/export.pdf", headers=a).status_code == 403


def test_member_gets_their_own_view(client, on):
    a, b = person("usr_cx_c"), person("usr_cx_d"); friends("usr_cx_c", "usr_cx_d"); stranger = person("usr_cx_e")
    cid = dm(client, a, "usr_cx_d").json()["id"]
    keep = send(client, a, cid, "chai at 5? <b>bold</b> & more").json(); gone = send(client, b, cid, "hide me").json()
    assert client.post(f"/messages/{gone['id']}/hide", headers=a).status_code == 200   # delete-for-me (routes_chat2)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_cx_c")
        db.add(M.ChatMsg(conv_id=cid, sender="usr_cx_d", kind="viewonce", text="secret")); db.add(M.ChatMsg(conv_id=cid, sender="usr_cx_d", text="later", send_at=M.now_ms() + 3600_000))
        db.add(M.ChatMsg(conv_id=cid, sender="usr_cx_d", text="", enc={"v": 2, "nonce": "x", "boxes": {}, "senderKey": "k"})); db.commit()
        rows = X.rows_for(db, db.get(M.Conv, cid), u)
    texts = [r[2] for r in rows]
    assert "chai at 5? <b>bold</b> & more" in texts and "secret" not in texts and "later" not in texts and "[encrypted message]" in texts and "hide me" not in texts
    assert [r[1] for r in rows if r[2].startswith("chai")] == ["You"]
    r = client.get(f"/conv/{cid}/export.pdf", headers=a)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF" and r.headers["cache-control"] == "no-store"
    assert client.get(f"/conv/{cid}/export.pdf", headers=stranger).status_code == 404   # not a member


def test_request_must_be_accepted_and_rate_limit(client, on):
    a, b = person("usr_cx_f"), person("usr_cx_g")
    cid = dm(client, a, "usr_cx_g").json()["id"]; send(client, a, cid)
    assert client.get(f"/conv/{cid}/export.pdf", headers=b).status_code == 409          # pending request
    client.patch(f"/conv/{cid}", headers=b, json={"accept": True})
    # the bucket counts every attempt (3 per hour), the refused one above included: two more exports, then 429
    codes = [client.get(f"/conv/{cid}/export.pdf", headers=b).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
