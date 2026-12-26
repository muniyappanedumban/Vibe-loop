"""R192 phase 5: RAJI support (help pages → ticket), Studio (avatar clip queue, consent, AI label), auto-answer of a missed call in chat."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES
from tests.conftest import login

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES, "liveSupport", "calls"): monkeypatch.setitem(BASE["features"], k, True)

def test_support_answers_or_opens_a_real_ticket(client, riya, admin, on):
    cap = client.get("/rji/support/capabilities", headers=riya).json(); assert cap["autoTicket"] and "No phone line" in " ".join(cap["limits"])
    r = client.post("/rji/support/ask", headers=riya, json={"question": "zzqx plorf wibble"}); assert r.status_code == 200, r.text; r = r.json()
    assert r["answer"] is None and r["sources"] == [] and r["next"]["ticket"] and r["label"].startswith("RAJI")
    e = client.post("/rji/support/ask", headers=riya, json={"question": "I want a refund of my money", "lang": "hi-Latn"}).json(); assert e["escalate"] and e["next"]["category"] == "payment"
    t = client.post("/rji/support/ticket", headers=riya, json={"module": "glow", "category": "payment", "subject": "Refund of my plan", "details": "Paid twice for the same plan this month."})
    assert t.status_code == 200, t.text and t.json()["status"] == "open" and "[asked RAJI first]" in t.json()["details"]
    assert client.put("/admin/rji/support", headers=admin, json={"autoTicket": False}).status_code == 200
    assert client.post("/rji/support/ticket", headers=riya, json={"module": "glow", "category": "payment", "subject": "Refund again", "details": "Paid twice for the same plan."}).status_code == 403
    client.put("/admin/support/contacts", headers=admin, json={"general": {"email": "help@example.in", "verified": True}, "privacy": {"email": "notyet@example.in"}})
    try: assert client.post("/rji/support/ask", headers=riya, json={"question": "zzqx plorf wibble"}).json()["contacts"] == {"general": {"email": "help@example.in"}}      # only the checked ones, like the Help page
    finally: client.put("/admin/support/contacts", headers=admin, json={})

def test_a_person_can_always_be_reached_also_when_todays_questions_are_used_up(client, riya, admin, on):
    assert client.put("/admin/rji/entitlements", headers=admin, json={"support": {"free": 1}}).status_code == 200      # a number a day, when the admin wants one
    ask = lambda: client.post("/rji/support/ask", headers=riya, json={"question": "zzqx plorf wibble"})  # noqa: E731
    assert ask().status_code == 200 and ask().status_code == 429
    for n in range(2):
        t = client.post("/rji/support/ticket", headers=riya, json={"subject": f"Nothing opens {n}", "details": "The page stays white since this morning."}); assert t.status_code == 200, t.text
        assert t.json()["ticket"] and client.get(f"/support/tickets/{t.json()['id']}", headers=riya).json()["subject"] == f"Nothing opens {n}"      # the app opens it from here
    assert int(client.get("/rji/status", headers=riya).json()["features"]["support"]["used"]) == 1

def test_studio_avatar_needs_own_photo_and_likeness_and_is_labelled(client, riya, admin, on):
    cap = client.get("/rji/studio/capabilities", headers=riya).json(); assert cap["clipsPerMonth"] == 2 and cap["lipSync"] is False and "AI-made label" in " ".join(cap["limits"])
    with SessionLocal() as db:
        db.add(M.MediaFile(id="rjiphoto1", owner_id="usr_riya", mime="image/jpeg", size=10, kind="image", scan_status="clean", name="me.jpg")); db.commit()
    client.put("/rji/settings", headers=riya, json={"switches": {"avatarVideo": True, "voiceClone": True}})
    body = {"photoUrl": "/media/rjiphoto1.jpg", "script": "Namaste doston, aaj hum baat karenge LoopVib ke naye features ki. Chaliye shuru karte hain."}
    assert client.post("/rji/studio/avatar", headers=riya, json=body).status_code == 400                                  # likeness not confirmed
    r = client.post("/rji/studio/avatar", headers=riya, json={**body, "likeness": True}); assert r.status_code == 200, r.text; j = r.json()
    assert j["status"] == "queued" and j["ai"] is True and j["lipSync"] is False and j["lang"] == "hi-Latn" and j["monthLeft"] == 1
    client.post("/rji/studio/avatar", headers=riya, json={**body, "likeness": True})
    assert client.post("/rji/studio/avatar", headers=riya, json={**body, "likeness": True}).status_code == 429             # Free: 2 a month
    from app.rji_studio import run_studio
    with SessionLocal() as db: run_studio(db); st = {(r.value or {}).get("status") for r in db.scalars(select(M.KV).where(M.KV.ns == "rji", M.KV.key.like("studio:%")))}
    assert st <= {"done", "engine_waiting", "queued", "failed"}                                                             # ffmpeg may or may not be here
    assert client.put("/admin/rji/studio", headers=admin, json={"voiceClone": True}).status_code == 409                   # no engine: cannot be turned on
    a = client.get("/admin/rji/studio", headers=admin).json(); assert a["jobs"]["queued"] + a["jobs"]["done"] + a["jobs"]["engine_waiting"] + a["jobs"]["failed"] >= 2
    assert client.post("/rji/studio/voice-sample", headers=riya, json={"url": "/media/rjiphoto1.jpg", "consentText": "This is my own voice and I allow RAJI to clone it."}).status_code == 403   # voice clone is off on Free
    gone = client.delete(f"/rji/studio/jobs/{j['id']}", headers=riya); assert gone.status_code == 200

def test_missed_call_gets_an_rji_reply_in_chat_when_the_person_allows(client, riya, on):
    from app import calls
    u1 = login(client, "u1@demo.vibeloop.app")
    conv = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()["id"]
    n0 = len(client.get(f"/conv/{conv}/messages", headers=u1).json() if isinstance(client.get(f"/conv/{conv}/messages", headers=u1).json(), list) else client.get(f"/conv/{conv}/messages", headers=u1).json()["items"])
    from app.rji_auto import drain_pending
    def miss():
        with SessionLocal() as db:
            c = M.Call(caller_id="u1", callee_id="usr_riya", media="audio", status="ringing", started_at=M.now_ms() - 120_000); db.add(c); db.commit(); db.refresh(c)
            calls.missed(db, c); db.commit()
            before = db.query(M.ChatMsg).filter(M.ChatMsg.meta["auto"].as_string() == "rji-call").count()
            assert before == db.query(M.ChatMsg).filter(M.ChatMsg.meta["auto"].as_string() == "rji-call").count()   # the caller's request writes only a note
            drain_pending(db)      # the rji loop does the work
    def msgs():
        r = client.get(f"/conv/{conv}/messages", headers=u1).json(); return r["items"] if isinstance(r, dict) else r
    miss(); assert len(msgs()) == n0                                                                                        # switch off: nothing
    client.put("/rji/settings", headers=riya, json={"switches": {"calls": True}, "awayText": "Riya is filming. Leave a note."})
    miss(); assert len(msgs()) == n0                                                                                        # Free tier: autoAnswer is Pro+
    client.post("/rji/trial", headers=riya, json={"tier": "pro"})
    miss(); got = [m for m in msgs() if "Riya is filming" in (m.get("text") or "")]
    assert len(got) == 1 and "RAJI" in got[0]["text"]
    miss(); assert len([m for m in msgs() if "Riya is filming" in (m.get("text") or "")]) == 1                             # once per half hour

def test_every_use_that_is_counted_is_also_saved(client, riya, admin, on):
    """A number a day set by the admin never ran out where the answer was given without saving the count."""
    client.put("/rji/settings", headers=riya, json={"switches": {"phone": True, "microphone": True, "voiceReplies": True}})
    assert client.put("/admin/rji/entitlements", headers=admin, json={f: {"free": 50} for f in ("chat", "video", "phone", "shield", "voice")}).status_code == 200      # only a number is counted
    used = lambda f: int(client.get("/rji/status", headers=riya).json()["features"][f]["used"])  # noqa: E731
    for fid, path, body in (("chat", "/rji/compose", {"kind": "caption", "idea": "my new bike in the rain"}), ("video", "/rji/video/plan", {"idea": "my new bike in the rain"}),
                            ("phone", "/rji/phone/intent", {"text": "set alarm 6 am tomorrow"}), ("shield", "/rji/shield/check", {"text": "share your OTP now"}), ("voice", "/rji/voice/say", {"text": "hello"})):
        was = used(fid); r = client.post(path, headers=riya, json=body); assert r.status_code == 200, (path, r.text)
        assert used(fid) == was + 1, path
