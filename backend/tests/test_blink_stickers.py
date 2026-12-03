from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def _blink(c, h, close=False):
    return c.post("/sparks", json={"hue": 10, "text": "sticker test", "hours": 1, "close": close}, headers=h).json()["id"]


def test_quiz_slider_question(client, riya):
    bob = login(client, "u4@demo.vibeloop.app"); sid = _blink(client, riya)
    assert client.post(f"/sparks/{sid}/stickers", json={"kind": "quiz", "prompt": "Best chai?", "options": ["Masala"]}, headers=riya).status_code == 400
    q = client.post(f"/sparks/{sid}/stickers", json={"kind": "quiz", "prompt": "Best chai?", "options": ["Masala", "Ginger"], "correct": 1}, headers=riya).json()
    s = client.post(f"/sparks/{sid}/stickers", json={"kind": "slider", "prompt": "How hot?", "emoji": "🔥"}, headers=riya).json()
    a = client.post(f"/sparks/{sid}/stickers", json={"kind": "question"}, headers=riya).json()
    assert client.post(f"/sparks/{sid}/stickers", json={"kind": "question"}, headers=riya).status_code == 409  # max 3
    assert client.post(f"/sparks/{sid}/stickers", json={"kind": "question"}, headers=bob).status_code == 403
    seen = {x["id"]: x for x in client.get(f"/sparks/{sid}/stickers", headers=bob).json()}
    assert "correct" not in seen[q["id"]]["config"] and seen[q["id"]]["counts"] is None  # hidden until you answer
    r = client.post(f"/stickers/{q['id']}/answer", json={"option": 0}, headers=bob).json()
    assert r["config"]["correct"] == 1 and r["counts"] == [1, 0]
    assert client.post(f"/stickers/{q['id']}/answer", json={"option": 1}, headers=bob).status_code == 409
    assert client.post(f"/stickers/{s['id']}/answer", json={"value": 80}, headers=bob).json()["average"] == 80
    assert client.post(f"/stickers/{a['id']}/answer", json={"text": "  why chai?  "}, headers=bob).status_code == 200
    assert client.post(f"/stickers/{a['id']}/answer", json={"text": "x"}, headers=riya).status_code == 400  # own sticker
    assert client.get(f"/stickers/{a['id']}/responses", headers=bob).status_code == 403
    resp = client.get(f"/stickers/{a['id']}/responses", headers=riya).json()
    assert resp[0]["value"] == {"text": "why chai?"} and resp[0]["userId"] == "u4"


def test_close_blink_and_expired_hidden(client, riya):
    bob = login(client, "u4@demo.vibeloop.app")
    sid = _blink(client, riya, close=True)
    client.post(f"/sparks/{sid}/stickers", json={"kind": "question"}, headers=riya)
    db = SessionLocal(); f = db.get(M.Friend, ("usr_riya", "u4")); close = bool(f and f.close); db.close()
    if not close: assert client.get(f"/sparks/{sid}/stickers", headers=bob).status_code == 404
    open_sid = _blink(client, riya)
    client.post(f"/sparks/{open_sid}/stickers", json={"kind": "link", "url": "https://example.com", "label": "Shop"}, headers=riya)
    assert client.post(f"/sparks/{open_sid}/stickers", json={"kind": "link", "url": "http://insecure.example"}, headers=riya).status_code == 422
    db = SessionLocal(); sp = db.get(M.Spark, open_sid); sp.expires_at = M.now_ms() - 1; db.commit(); db.close()
    assert client.get(f"/sparks/{open_sid}/stickers", headers=bob).status_code == 404


def test_mention_sticker_notifies(client, riya):
    """EM-13-065: @mention on a Blink adds a sticker and notifies the person."""
    bob = login(client, "u4@demo.vibeloop.app"); sid = _blink(client, riya)
    h = client.get("/me", headers=bob).json()["handle"]
    m = client.post(f"/sparks/{sid}/stickers", json={"kind": "mention", "handle": h}, headers=riya)
    assert m.status_code == 200, m.text
    assert m.json()["config"]["userId"] == "u4"
    assert client.post(f"/sparks/{sid}/stickers", json={"kind": "mention", "handle": "@nobody.here.zz"}, headers=riya).status_code == 404
    db = SessionLocal()
    assert db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.kind == "mention").count() >= 1
    db.close()
