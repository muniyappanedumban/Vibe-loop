"""Audit fixes: Hush add-on push gating, two-way blocks on feed + comments, upload chunk retries, payout approval payload."""
from app.db import SessionLocal
from app import models as M
from app import push as P
from tests.conftest import login

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")

def set_notif(uid, notif):
    db = SessionLocal()
    try:
        me = db.get(M.User, uid); s = dict(me.settings or {}); s["hush"] = {**(s.get("hush") or {}), "notif": notif}; me.settings = s; db.commit()
    finally: db.close()

def test_hush_addon_push_follows_message_switches(client, riya):
    data = {"route": "PlaceNoteDrop", "params": {"convId": "cv_u1"}}
    set_notif("usr_riya", {"messages": False, "groups": False})
    db = SessionLocal()
    try:
        me = db.get(M.User, "usr_riya")
        assert P.hush_gate(db, me, "addon", data) is False
        assert P.hush_gate(db, me, "addon", {"route": "Kudos", "params": {}}) is True  # not chat-scoped
    finally: db.close()
    set_notif("usr_riya", {"previews": False})
    db = SessionLocal()
    try: assert P.hush_gate(db, db.get(M.User, "usr_riya"), "addon", data) == "nopreview"
    finally: db.close()

def test_blocker_posts_and_comments_hidden_from_blocked(client, riya):
    u4 = u(client, "u4")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "blocker drop"}).json()["id"]
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "hello"}).status_code == 200
    assert any(p["id"] == pid for p in client.get("/feed?mode=fresh", headers=u4).json()["items"])
    db = SessionLocal()
    try: db.add(M.Edge(user_id="usr_riya", kind="block", target="u4")); db.commit()
    finally: db.close()
    for mode in ("fresh", "foryou"):
        items = client.get(f"/feed?mode={mode}", headers=u4).json()["items"]
        assert all(p["id"] != pid for p in items), mode
    assert client.get(f"/posts/{pid}/comments", headers=u4).status_code == 404

def test_upload_chunk_retry_does_not_duplicate(client, riya):
    data = b"%PDF-1.4\n" + b"x" * 20
    sid = client.post("/uploads", headers=riya, json={"filename": "a.pdf", "size": len(data)}).json()["uploadId"]
    h = {**riya, "Content-Type": "application/octet-stream"}
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=h, content=data[:10]).json()["received"] == 10
    assert client.put(f"/uploads/{sid}/chunk?offset=0", headers=h, content=data[:10]).status_code == 409  # stale retry
    assert client.put(f"/uploads/{sid}/chunk?offset=10", headers=h, content=data[10:]).json()["received"] == len(data)
    assert client.post(f"/uploads/{sid}/complete", headers=riya).status_code == 200

def test_payout_approval_payload_matches_js_formatting():
    from app.main import js_num
    # client sends `${amount}`; Python's :g would give '1.23457e+06' for 1234567
    assert js_num(1234567) == "1234567" and js_num(600.0) == "600" and js_num(600.5) == "600.5" and js_num(100000000) == "100000000"
