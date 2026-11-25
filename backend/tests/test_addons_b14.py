"""Add-ons batch 14 (Hush): Night Owl Mode, Group Roles, Shared Shopping List, Polls with Deadlines, Voice Note Notes, Chat Streak — plus switches."""
import time
from datetime import datetime, timezone
from sqlalchemy import select
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
from app import push as P
from app.addons.routes_addons_b14 import B14NightOwl, B14Poll

DAY = 86_400_000
def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text
def off(client, admin, key): cfg(client, admin, {"addons": {"hush": {key: False}}})
def now(): return int(time.time() * 1000)

def test_night_owl(client, riya, admin):
    assert client.get("/addons/b14/night-owl", headers=riya).json()["set"] is False
    m = datetime.now(timezone.utc).hour * 60 + datetime.now(timezone.utc).minute
    assert client.put("/addons/b14/night-owl", headers=riya, json={"startMin": 60, "endMin": 60, "tzOffsetMin": 0}).status_code == 400
    assert client.put("/addons/b14/night-owl", headers=riya, json={"startMin": 0, "endMin": 23 * 60, "tzOffsetMin": 0}).status_code == 400  # > 14 h
    assert client.put("/addons/b14/night-owl", headers=riya, json={"startMin": 0, "endMin": 60, "tzOffsetMin": 9999}).status_code == 422
    r = client.put("/addons/b14/night-owl", headers=riya, json={"startMin": (m - 30) % 1440, "endMin": (m + 60) % 1440, "tzOffsetMin": 0}).json()
    assert r["active"] and r["held"] == 0
    # a chat push to riya inside the window is held by the push gate, and counted on the server
    db = SessionLocal()
    try:
        me = db.get(M.User, "usr_riya")
        assert P.hush_gate(db, me, "message", {"params": {"id": "cv_u1"}}) is False
        assert P.hush_gate(db, me, "addon", {}) is not False  # only chat pushes are held
        db.add(M.ChatMsg(conv_id="cv_u1", sender="u1", kind="text", text="are you up?", at=now())); db.commit()
    finally: db.close()
    s = client.get("/addons/b14/night-owl/digest", headers=riya).json(); assert s["pending"] == 1 and s["active"]
    # moving the window off "now" ends it → the digest is built from the real messages and the counter resets
    r = client.put("/addons/b14/night-owl", headers=riya, json={"startMin": (m + 120) % 1440, "endMin": (m + 180) % 1440, "tzOffsetMin": 0}).json()
    assert not r["active"] and r["held"] == 0 and r["lastDigest"]["held"] == 1
    d = client.get("/addons/b14/night-owl/digest", headers=riya).json()["digest"]
    assert any(x["convId"] == "cv_u1" and x["count"] >= 1 for x in d["convs"])
    assert client.get("/addons/b14/night-owl", headers=u(client, "u1")).json()["set"] is False  # per user
    off(client, admin, "nightOwl"); assert client.get("/addons/b14/night-owl", headers=riya).status_code == 403
    assert client.delete("/addons/b14/night-owl", headers=riya).status_code == 403  # switch enforced on DELETE too

def test_group_roles(client, riya, admin):
    boss = u(client, "u4")  # started "Weekend Plan"
    g = client.get("/addons/b14/convs/cv_weekend/roles", headers=riya).json(); assert not g["iAmAdmin"] and g["admin"]["id"] == "u4"
    assert client.put("/addons/b14/convs/cv_weekend/roles/usr_riya", headers=riya, json={"label": "Boss"}).status_code == 403
    assert client.put("/addons/b14/convs/cv_weekend/roles/usr_riya", headers=boss, json={"label": "<b>x</b>"}).status_code == 422
    assert client.put("/addons/b14/convs/cv_weekend/roles/u3", headers=boss, json={"label": "Guest"}).status_code == 404  # not a member
    r = client.put("/addons/b14/convs/cv_weekend/roles/usr_riya", headers=boss, json={"label": "Treasurer"}).json()
    assert next(m for m in r["members"] if m["user"]["id"] == "usr_riya")["role"] == "Treasurer"
    assert client.get("/addons/b14/convs/cv_u1/roles", headers=riya).status_code == 400  # 1:1 chat
    assert client.get("/addons/b14/convs/cv_weekend/roles", headers=u(client, "u3")).status_code == 404  # not in the group
    assert client.delete("/addons/b14/convs/cv_weekend/roles/u1", headers=riya).status_code == 403
    r = client.delete("/addons/b14/convs/cv_weekend/roles/usr_riya", headers=riya).json()  # you can drop your own
    assert all(m["role"] is None for m in r["members"])
    off(client, admin, "groupRoles"); assert client.get("/addons/b14/convs/cv_weekend/roles", headers=boss).status_code == 403

def test_shop_list(client, riya, admin):
    o, p = u(client, "u1"), u(client, "u6")
    client.post("/addons/b14/convs/cv_weekend/shop", headers=riya, json={"name": "Milk", "qty": 2, "unit": "L"})
    r = client.post("/addons/b14/convs/cv_weekend/shop", headers=o, json={"name": "milk", "qty": 1, "unit": "L"}).json()
    assert r["toBuy"] == 1 and r["items"][0]["qty"] == 3  # merged, no duplicate
    assert client.post("/addons/b14/convs/cv_weekend/shop", headers=riya, json={"name": "", "qty": 1}).status_code == 422
    assert client.post("/addons/b14/convs/cv_weekend/shop", headers=riya, json={"name": "Eggs", "qty": 0}).status_code == 422
    sid = r["items"][0]["id"]
    r = client.patch(f"/addons/b14/shop/{sid}", headers=o, json={"bought": True}).json(); assert r["items"][0]["boughtBy"]["id"] == "u1"
    assert client.patch(f"/addons/b14/shop/{sid}", headers=p, json={"bought": False}).status_code == 403
    assert client.delete(f"/addons/b14/shop/{sid}", headers=o).status_code == 403  # riya added it
    out = u(client, "u3")
    assert client.get("/addons/b14/convs/cv_weekend/shop", headers=out).status_code == 404
    assert client.patch(f"/addons/b14/shop/{sid}", headers=out, json={"bought": False}).status_code == 404  # no IDOR by item id
    assert client.delete(f"/addons/b14/shop/{sid}", headers=out).status_code == 404
    r = client.post("/addons/b14/convs/cv_weekend/shop/clear", headers=p).json(); assert r["cleared"] == 1 and r["items"] == []
    off(client, admin, "shopList"); assert client.get("/addons/b14/convs/cv_weekend/shop", headers=riya).status_code == 403

def test_deadline_polls(client, riya, admin):
    o = u(client, "u1")
    assert client.post("/addons/b14/convs/cv_weekend/polls", headers=riya, json={"question": "Where?", "options": ["A"], "closesAt": now() + DAY}).status_code == 422
    assert client.post("/addons/b14/convs/cv_weekend/polls", headers=riya, json={"question": "Where?", "options": ["A", "a"], "closesAt": now() + DAY}).status_code == 400
    assert client.post("/addons/b14/convs/cv_weekend/polls", headers=riya, json={"question": "Where?", "options": ["A", "B"], "closesAt": now()}).status_code == 400
    p = client.post("/addons/b14/convs/cv_weekend/polls", headers=riya, json={"question": "Brunch spot?", "options": ["Cafe Mojo", "Truffles"], "closesAt": now() + DAY}).json()
    assert client.post(f"/addons/b14/polls/{p['id']}/vote", headers=o, json={"option": 1}).json()["options"][1]["votes"] == 1
    assert client.post(f"/addons/b14/polls/{p['id']}/vote", headers=o, json={"option": 5}).status_code == 400
    assert client.post(f"/addons/b14/polls/{p['id']}/close", headers=o).status_code == 403
    assert client.post(f"/addons/b14/polls/{p['id']}/vote", headers=u(client, "u3"), json={"option": 0}).status_code == 404
    db = SessionLocal()
    try: db.get(B14Poll, p["id"]).closes_at = now() - 1; db.commit()
    finally: db.close()
    r = client.get("/addons/b14/convs/cv_weekend/polls", headers=o).json()[0]  # deadline passed → auto-closed on read
    assert r["closed"] and r["result"]["winners"] == [1] and r["summaryMsgId"]
    db = SessionLocal()
    try:
        msg = db.get(M.ChatMsg, r["summaryMsgId"]); assert msg.conv_id == "cv_weekend" and "Truffles" in msg.text and msg.ref["id"] == p["id"]
    finally: db.close()
    assert client.post(f"/addons/b14/polls/{p['id']}/vote", headers=o, json={"option": 0}).status_code == 409
    off(client, admin, "deadlinePolls"); assert client.get("/addons/b14/convs/cv_weekend/polls", headers=riya).status_code == 403

def test_voice_note_notes(client, riya, admin):
    db = SessionLocal()
    try:
        mine = M.ChatMsg(conv_id="cv_u1", sender="usr_riya", kind="voice", text="", attachment={"durationSec": 12}, at=now())
        theirs = M.ChatMsg(conv_id="cv_u1", sender="u1", kind="voice", text="", at=now()); txt = M.ChatMsg(conv_id="cv_u1", sender="usr_riya", kind="text", text="hi", at=now())
        db.add_all([mine, theirs, txt]); db.commit(); mid, tid, xid = mine.id, theirs.id, txt.id
    finally: db.close()
    r = client.put(f"/addons/b14/messages/{mid}/voice-note", headers=riya, json={"text": "Running 10 min late, start without me"}).json()
    assert r["note"]["text"].startswith("Running")
    assert client.put(f"/addons/b14/messages/{tid}/voice-note", headers=riya, json={"text": "nope"}).status_code == 403
    assert client.put(f"/addons/b14/messages/{xid}/voice-note", headers=riya, json={"text": "nope"}).status_code == 404  # not a voice note
    assert client.put(f"/addons/b14/messages/{mid}/voice-note", headers=riya, json={"text": ""}).status_code == 422
    lst = client.get("/addons/b14/convs/cv_u1/voice-notes", headers=u(client, "u1")).json()  # the other member can read it
    assert next(x for x in lst if x["msgId"] == mid)["note"]["text"].startswith("Running")
    assert client.get("/addons/b14/convs/cv_u1/voice-notes", headers=u(client, "u3")).status_code == 404
    assert client.delete(f"/addons/b14/messages/{mid}/voice-note", headers=riya).json()["note"] is None
    off(client, admin, "voiceNoteNotes"); assert client.get("/addons/b14/convs/cv_u1/voice-notes", headers=riya).status_code == 403

def test_chat_streak(client, riya, admin):
    db = SessionLocal()
    try:
        t = now() - 1000
        for k in range(3):
            db.add_all([M.ChatMsg(conv_id="cv_u1", sender="usr_riya", kind="text", text="hey", at=t - k * DAY),
                        M.ChatMsg(conv_id="cv_u1", sender="u1", kind="text", text="yo", at=t - k * DAY)])
        db.commit()
    finally: db.close()
    s = client.get("/addons/b14/convs/cv_u1/streak?tz=0", headers=riya).json()
    assert s["current"] >= 3 and s["best"] >= s["current"] and s["todayDone"] and s["with"]["id"] == "u1" and len(s["days"]) == 14
    assert s["days"][-1]["state"] == "both"
    assert client.get("/addons/b14/convs/cv_weekend/streak", headers=riya).status_code == 400  # groups don't have streaks
    assert client.get("/addons/b14/convs/cv_u1/streak?tz=5000", headers=riya).status_code == 422
    assert client.get("/addons/b14/convs/cv_u1/streak", headers=u(client, "u3")).status_code == 404
    assert any(x["convId"] == "cv_u1" for x in client.get("/addons/b14/streaks?tz=0", headers=riya).json())
    off(client, admin, "chatStreak"); assert client.get("/addons/b14/convs/cv_u1/streak", headers=riya).status_code == 403

def test_admin_overview_b14(client, admin, riya):
    r = client.get("/admin/addons/b14", headers=admin).json()
    assert r["module"] == "hush" and len(r["items"]) == 6 and all(i["on"] for i in r["items"]) and {"name", "flag", "on", "week"} <= set(r["items"][0])
    assert client.get("/admin/addons/b14", headers=riya).status_code == 403
    assert client.post("/admin/addons/b14/sweep", headers=riya).status_code == 403
    assert "pollsClosed" in client.post("/admin/addons/b14/sweep", headers=admin).json()
    db = SessionLocal()
    try: assert db.scalar(select(B14NightOwl)) is None
    finally: db.close()
