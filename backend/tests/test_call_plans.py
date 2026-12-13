"""Planned calls (callSchedule, OFF): 404 while off; a member plans, everybody in the chat gets the card; reminders reach only people who still are in the
chat, want them and did not mute it; a cancelled or deleted plan reminds nobody; a person's own switch turns it off for them."""
import pytest
from sqlalchemy import select
from app import models as M
from app.call_plans import MIN, NS, run
from app.db import SessionLocal
from tests.test_v6 import u
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "callSchedule", True)

def notices(uid):
    with SessionLocal() as db: return [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "call").order_by(M.Notice.id))]

def tick(at):
    with SessionLocal() as db: return run(db, at)


def test_off_by_default_and_registered(client, riya):
    from app.config_resolver import BASE
    from app import feature_registry as FR
    assert BASE["features"]["callSchedule"] is False and FR.META["callSchedule"][3] == ["calls"]
    now = M.now_ms()
    assert client.post("/conv/cv_u1/call-plans", json={"startsAt": now + 30 * MIN}, headers=riya).status_code == 404
    for p in ("/conv/cv_u1/call-plans", "/me/call-plans"): assert client.get(p, headers=riya).status_code == 404
    assert client.delete("/call-plans/x", headers=riya).status_code == 404 and tick(now) == 0


def test_plan_card_reminder_join_window_and_cancel(client, riya, on):
    now = M.now_ms(); a1 = u(client, "u1"); stranger = u(client, "u5"); at = now + 30 * MIN
    assert client.post("/conv/cv_u1/call-plans", json={"startsAt": at}, headers=stranger).status_code == 404      # not their chat
    for bad in (now - MIN, now + 10_000, now + 91 * 86_400_000): assert client.post("/conv/cv_u1/call-plans", json={"startsAt": bad}, headers=riya).status_code == 400
    assert client.post("/conv/cv_u1/call-plans", json={"startsAt": at, "remindMin": 7}, headers=riya).status_code == 422
    r = client.post("/conv/cv_u1/call-plans", json={"media": "video", "startsAt": at, "title": "  Weekly   catch-up ", "remindMin": 10}, headers=riya); assert r.status_code == 200, r.text
    m = r.json(); assert m["ref"] == {"type": "callPlan", "media": "video", "startsAt": at, "title": "Weekly catch-up", "remindMin": 10, "status": "planned"} and m["text"] == "Planned a video call"
    seen = client.get("/conv/cv_u1/call-plans", headers=a1).json()["items"]; assert [p["id"] for p in seen] == [m["id"]] and seen[0]["joinOpen"] is False      # the other person sees it
    assert client.get("/conv/cv_u1/call-plans", headers=stranger).status_code == 404
    assert tick(at - 11 * MIN) == 0 and notices("u1") == []                         # not yet
    assert tick(at - 10 * MIN) == 2 and notices("u1") == ["Video call in 10 minutes"] and tick(at - 10 * MIN) == 0      # once, to both
    assert tick(at) == 2 and "Video call starts now" in notices("u1")
    with SessionLocal() as db: assert [r.value["what"] for r in db.scalars(select(M.KV).where(M.KV.ns == NS))] == ["end"]      # fired timers are gone; one keeps the plan listed for its join hour
    r2 = client.post("/conv/cv_u1/call-plans", json={"startsAt": at + MIN, "remindMin": 5}, headers=riya).json(); before = len(notices("u1"))
    assert client.delete(f"/call-plans/{r2['id']}", headers=a1).status_code == 403 and client.delete(f"/call-plans/{r2['id']}", headers=riya).json() == {"ok": True, "status": "cancelled"}
    assert tick(at + 2 * MIN) == 0 and len(notices("u1")) == before and m["id"] in [p["id"] for p in client.get("/conv/cv_u1/call-plans", headers=riya).json()["items"]]
    assert r2["id"] not in [p["id"] for p in client.get("/conv/cv_u1/call-plans", headers=riya).json()["items"]]


def test_group_limit_own_switch_mute_and_a_deleted_plan(client, riya, on):
    now = M.now_ms(); a1 = u(client, "u1"); at = now + 60 * MIN
    assert client.put("/me/call-plans", json={"on": False}, headers=a1).json() == {"on": False}
    assert client.post("/conv/cv_weekend/call-plans", json={"startsAt": at}, headers=a1).status_code == 403      # their own switch is off
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_weekend"); c.state = {**(c.state or {}), "u4": {**((c.state or {}).get("u4") or {}), "muted": True}}; db.commit()
    ids = [client.post("/conv/cv_weekend/call-plans", json={"startsAt": at + i * MIN, "remindMin": 0}, headers=riya).json()["id"] for i in range(5)]
    assert client.post("/conv/cv_weekend/call-plans", json={"startsAt": at}, headers=riya).status_code == 409      # five waiting in one chat
    assert tick(at) == 2 and notices("u1") == [] and notices("u4") == [] and notices("u6") == ["Voice call starts now"]      # u1 switched it off, u4 muted the group
    assert client.delete(f"/messages/{ids[1]}", headers=riya).status_code in (200, 204)
    assert tick(at + MIN) == 0                                                                                      # a deleted plan reminds nobody
    assert tick(at + 200 * MIN) == 0 and client.get("/conv/cv_weekend/call-plans", headers=riya).json()["items"] == []      # late timers are dropped, old plans leave the list


def test_the_card_passes_the_gates_of_a_chat_message(client, riya, on):
    """vibeloop8's review: a planned call is a chat message, so admins-only groups, a limited account and blocks refuse it like any message."""
    now = M.now_ms(); at = now + 30 * MIN; boss = u(client, "u4"); body = {"startsAt": at}
    assert client.patch("/conv/cv_weekend/group", json={"onlyAdminsPost": True}, headers=boss).status_code == 200
    assert client.post("/conv/cv_weekend/call-plans", json=body, headers=riya).status_code == 403 and client.post("/conv/cv_weekend/call-plans", json=body, headers=boss).status_code == 200
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "restrictedUntil": now + 10 * MIN}; db.commit()
    assert client.post("/conv/cv_u1/call-plans", json=body, headers=riya).status_code == 403                      # a limited account
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.settings = {k: v for k, v in x.settings.items() if k != "restrictedUntil"}; db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit()
    assert client.post("/conv/cv_u1/call-plans", json=body, headers=riya).status_code in (403, 404)               # blocked


def test_reminders_ask_again_at_their_time(client, riya, on, monkeypatch):
    """Per-person OFF, a block made after the plan, and a planner who left or was suspended: nobody is told who should not be."""
    from app import realtime
    now = M.now_ms(); at = now + 30 * MIN; real = realtime.feature
    one = client.post("/conv/cv_u1/call-plans", json={"startsAt": at, "remindMin": 0}, headers=riya); assert one.status_code == 200, one.text
    grp = client.post("/conv/cv_weekend/call-plans", json={"startsAt": at + MIN, "remindMin": 0}, headers=riya); assert grp.status_code == 200, grp.text
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit()      # blocked after planning
    assert tick(at) == 0 and notices("u1") == [] and notices("usr_riya") == []
    monkeypatch.setattr(realtime, "feature", lambda db, who, flag, *a, **k: False if flag == "callSchedule" and getattr(who, "id", "") == "u6" else real(db, who, flag, *a, **k))
    assert tick(at + MIN) == 2 and notices("u6") == [] and notices("u4") == ["Voice call starts now"] and notices("u1") == []      # u6: switched off by the admin; u1 blocked the planner
    monkeypatch.setattr(realtime, "feature", real)
    left = client.post("/conv/cv_weekend/call-plans", json={"startsAt": at + 2 * MIN, "remindMin": 0}, headers=riya).json(); gone = client.post("/conv/cv_weekend/call-plans", json={"startsAt": at + 3 * MIN, "remindMin": 0}, headers=u(client, "u4")).json()
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.suspended = True; db.commit()
    assert tick(at + 2 * MIN) == 0 and left["id"]                                                                # the planner was suspended
    with SessionLocal() as db:
        x = db.get(M.User, "usr_riya"); x.suspended = False; c = db.get(M.Conv, "cv_weekend"); c.members = [m for m in c.members if m != "u4"]; db.commit()
    assert tick(at + 3 * MIN) == 0 and gone["id"] and notices("u6") == []                                        # the planner left the group
