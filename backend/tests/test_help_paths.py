"""What the app says about help is true (27 Dec, .coord/HELP_PATHS_27DEC.md): an urgent report reaches the team at once, a call for help works also when its switch was turned off since, and no desk's reports wait unseen."""
import pytest
from app import models as M, report_desk as RD
from app.config_resolver import BASE
from app.db import SessionLocal
from app.perms import staff_with
from app.routes_speakup import URGENT_NOW
from tests.conftest import login
from tests.test_staff_security import staff

def told(uid, title=URGENT_NOW[0]):
    with SessionLocal() as db: return [n for n in db.query(M.Notice).filter_by(user_id=uid, title=title)]
def urgent(client, h, **k): return client.post("/speakup", headers=h, json={"category": "self_harm", "targetType": "none", "details": "Somebody I know is in danger", **k})

@pytest.fixture
def pushes(monkeypatch):
    out = []; monkeypatch.setattr("app.help_now.tell_staff", lambda ids, title, body, loud: out.append((set(ids), title, body, loud))); return out

def test_an_urgent_report_reaches_the_team_at_once(client, admin, riya, pushes):
    with SessionLocal() as db: db.query(M.Ticket).filter(M.Ticket.priority == "urgent").delete(); db.commit()
    before = len(told("usr_admin")); r = urgent(client, riya); assert r.status_code == 200, r.text
    n = told("usr_admin"); assert len(n) == before + 1 and r.json()["ticket"] not in n[-1].title + n[-1].body and "danger" not in n[-1].body
    assert "usr_admin" in pushes[0][0] and pushes[0][3] is True and "usr_riya" not in pushes[0][0]
    assert urgent(client, riya).status_code == 200 and len(told("usr_admin")) == before + 1      # the same person again within ten minutes: one notice
    h = login(client, "u3@demo.vibeloop.app"); assert urgent(client, h).status_code == 200 and len(told("usr_admin")) == before + 2      # somebody else the same day: told again, not once a day
    assert client.post("/speakup", headers=login(client, "u4@demo.vibeloop.app"), json={"category": "other", "targetType": "none", "details": "An ordinary question here"}).status_code == 200
    assert len(told("usr_admin")) == before + 2 and len(pushes) == 2

def test_who_is_reported_and_who_reports_is_not_told(client, admin, pushes):
    h, uid = staff(client, "u2@demo.vibeloop.app", "moderator")
    with SessionLocal() as db: db.query(M.Ticket).filter(M.Ticket.priority == "urgent").delete(); db.commit()
    assert urgent(client, login(client, "u5@demo.vibeloop.app"), category="impersonation", targetType="user", targetId=uid).status_code == 200
    assert "usr_admin" in pushes[0][0] and uid not in pushes[0][0] and not told(uid)
    assert urgent(client, h).status_code == 200 and uid not in pushes[1][0] and "usr_admin" in pushes[1][0]

def test_the_safe_word_works_after_its_switch_was_turned_off(client, riya):
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == "sos").delete(); db.merge(M.KV(ns="trusted", key="usr_riya", value={"ids": ["usr_admin"]})); db.commit()
    assert BASE["features"]["safeWord"] is False and BASE["features"]["trustedContacts"] is False
    r = client.post("/me/sos", headers=riya, json={}); assert r.status_code == 200 and r.json()["id"], r.text
    with SessionLocal() as db: db.merge(M.KV(ns="trusted", key="usr_riya", value={"ids": []})); db.commit()
    assert client.post(f"/safe-circle/{r.json()['id']}/end", headers=riya).status_code == 200

def test_i_need_help_is_taken_after_silent_check_was_turned_off(client, riya, monkeypatch):
    from app.addons.routes_addons_b17 import B17SilentCheck, F_SC
    o = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db: db.add(B17SilentCheck(id="hp_chk", asker_id="usr_riya", target_id="u1")); db.commit()
    monkeypatch.setattr("app.addons.routes_addons_b17.need", lambda *a: (_ for _ in ()).throw(__import__("fastapi").HTTPException(403, "off")))
    assert F_SC and client.post("/addons/b17/silent/hp_chk/reply", headers=login(client, "u3@demo.vibeloop.app"), json={"answer": "need_help"}).status_code == 403
    r = client.post("/addons/b17/silent/hp_chk/reply", headers=o, json={"answer": "need_help"}); assert r.status_code == 200 and r.json()["answer"] == "need_help", r.text

def test_reports_on_desks_of_their_own_are_waited_for_too(client, admin):
    from app.models_hiring import Job
    now = M.now_ms(); old, new = now - 30 * RD.HOUR, now - RD.HOUR; job = lambda i, at, **k: Job(id=i, poster_id="u1", title="Cook", category="other", description="d", work_mode="onsite", deadline_at=now, reports=[{"by": "u3", "reason": "scam", "at": at}], **k)      # noqa: E731
    with SessionLocal() as db:
        was = RD._beside(db, now - 24 * RD.HOUR)
        db.add_all([job("hp_a", old, status="open"), job("hp_b", new, status="open"), job("hp_c", old, status="removed")])
        for ns, key, v in (("bizapi_report", "hp:u3", {"reason": "x", "at": old}), ("bizapi_report", "hp:u4", {"reason": "x", "at": new}), ("pay_problem", "hp_1", {"state": "open", "at": old}), ("pay_problem", "hp_2", {"state": "solved", "at": old})): db.merge(M.KV(ns=ns, key=key, value=v))
        c = db.get(M.KV, ("cheer", "reports")); keep = dict(c.value) if c else None; db.merge(M.KV(ns="cheer", key="reports", value={"items": [{"cheer": "c", "at": old}, {"cheer": "d", "at": new}]})); db.commit()
        b = RD._beside(db, now - 24 * RD.HOUR); w = next(a for a in RD.waiting(db) if a["key"] == "reports_waiting")
        assert [b[k] - was[k] for k in b if "cheers" not in k] == [1, 1, 1] and b["about secret cheers"] == 1 and w["firing"] and "1 about secret cheers" in w["detail"]
        for i in ("hp_a", "hp_b", "hp_c"): db.delete(db.get(Job, i))
        db.query(M.KV).filter(M.KV.key.in_(("hp:u3", "hp:u4", "hp_1", "hp_2"))).delete(); db.merge(M.KV(ns="cheer", key="reports", value=keep or {"items": []})); db.commit()

def test_speak_up_that_is_closed_says_so(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "speakUp", False)
    from app import config; config._cfg_cache.clear() if hasattr(config, "_cfg_cache") else None
    r = urgent(client, riya); assert r.status_code == 403 and "112" in r.json()["detail"]

def test_somebody_is_there_to_be_told(client, admin):
    with SessionLocal() as db: assert staff_with(db, "moderation.write", "support.write")
