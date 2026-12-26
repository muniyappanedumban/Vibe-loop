"""R138: 5-character IDs (unique, no look-alikes, letter+digit, never reused, exact ID first in search) and emergency info (encrypted,
consent, hard delete; break-glass with a second super admin, 15 minutes, requester only, logged, the person told at the opening)."""
import pytest
from sqlalchemy import select
from app import models as M, short_id as SID, emergency as EM
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config, stepup
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(stepup, "_on", lambda db: False)      # step-up itself is tested in test_stepup


def on(monkeypatch, *keys):
    from app.cache import cache
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def test_ids_are_well_formed():
    for _ in range(300):
        s = SID._candidate(); assert SID.well_formed(s) and not set(s) & set("01OIL")      # the same one may be drawn twice (1 run in 500): assign() draws again, see below
    assert SID.norm(" ab2 cd ") == "AB2CD" and SID.norm("ab2c") is None and SID.norm("AAAAA") is None and SID.norm("22222") is None


def test_an_id_that_is_taken_or_was_used_before_is_drawn_again(client, riya, monkeypatch):
    with SessionLocal() as db:
        a, b = db.scalars(select(M.User).order_by(M.User.id).limit(2)).all(); a.short_id = "TK2N7"; b.short_id = None
        db.merge(SID.RetiredShortId(short_id="RT3D8", user_id="usr_gone", reason="test")); db.flush()
        draws = iter(["TK2N7", "RT3D8", "FR4E9"]); monkeypatch.setattr(SID, "_candidate", lambda: next(draws))
        assert SID.assign(db, b) == "FR4E9" and a.short_id == "TK2N7"
        db.rollback()


def test_off_by_default_and_backfill(client, riya, admin, monkeypatch):
    for k in ("short_id", "short_id_search", "emergency_info"): assert BASE["features"][k] is False
    assert client.get("/me/emergency-info", headers=riya).status_code == 404 and client.post("/admin/short-ids/backfill", headers=admin).status_code == 404
    on(monkeypatch, "short_id")
    r = client.post("/admin/short-ids/backfill?batch=2000", headers=admin).json(); assert r["given"] > 0 and r["more"] is False
    assert client.post("/admin/short-ids/backfill", headers=admin).json()["given"] == 0           # idempotent
    me = client.get("/me", headers=riya).json(); assert SID.well_formed(me["shortId"])
    assert client.get(f"/admin/users/by-short-id/{me['shortId'].lower()}", headers=admin).json()["id"] == "usr_riya"


def test_search_puts_the_exact_id_first(client, riya, admin, monkeypatch):
    on(monkeypatch, "short_id", "short_id_search"); client.post("/admin/short-ids/backfill?batch=2000", headers=admin)
    with SessionLocal() as db: sid = db.get(M.User, "u1").short_id
    r = client.get(f"/search?q={sid.lower()}", headers=riya).json(); people = r.get("users") or r.get("people") or []
    assert people and people[0]["id"] == "u1"


def test_reissue_needs_a_second_admin_and_retires_the_old_one(client, admin, monkeypatch):
    on(monkeypatch, "short_id"); client.post("/admin/short-ids/backfill?batch=2000", headers=admin)
    with SessionLocal() as db:
        a2 = M.User(id="usr_ad2", email="ad2@vibeloop.app", handle="@ad2", name="A2", role="owner", password_hash=db.get(M.User, "usr_admin").password_hash); db.add(a2); db.commit()
        old = db.get(M.User, "u1").short_id
    from tests.conftest import login
    h2 = login(client, "ad2@vibeloop.app")
    assert client.post("/admin/users/u1/short-id/reissue", headers=admin, json={"reason": "reads as a rude word"}).json() == {"waitsForSecond": True}
    assert client.post("/admin/users/u1/short-id/reissue", headers=admin, json={"reason": "reads as a rude word"}).status_code == 403
    new = client.post("/admin/users/u1/short-id/reissue", headers=h2, json={"reason": "confirmed, rude word"}).json()["shortId"]
    with SessionLocal() as db: assert new != old and db.get(SID.RetiredShortId, old)


def test_emergency_info_is_encrypted_consented_and_hard_deleted(client, riya, monkeypatch):
    on(monkeypatch, "emergency_info")
    body = {"contacts": [{"name": "Amma", "relation": "mother", "phone": "+91 98765 43210"}], "bloodGroup": "O+", "medicalNotes": "asthma", "city": "Dharmapuri"}
    assert client.put("/me/emergency-info", headers=riya, json=body).status_code == 400                       # consent first
    r = client.put("/me/emergency-info", headers=riya, json={**body, "consent": True, "noticeVersion": EM.NOTICE_VERSION}).json()
    assert r["bloodGroup"] == "O+" and r["contacts"][0]["name"] == "Amma"
    with SessionLocal() as db: raw = db.get(EM.EmergencyInfo, "usr_riya").data_enc; assert "Amma" not in raw and "asthma" not in raw and raw.startswith("enc:")
    assert client.put("/me/emergency-info", headers=riya, json={**body, "contacts": body["contacts"] * 3, "consent": True, "noticeVersion": EM.NOTICE_VERSION}).status_code == 422
    assert client.delete("/me/emergency-info", headers=riya).json()["ok"] and client.get("/me/emergency-info", headers=riya).status_code == 404
    with SessionLocal() as db: assert db.get(EM.EmergencyInfo, "usr_riya") is None


def test_break_glass(client, riya, admin, monkeypatch):
    on(monkeypatch, "emergency_info", "short_id"); client.post("/admin/short-ids/backfill?batch=2000", headers=admin)
    client.put("/me/emergency-info", headers=riya, json={"contacts": [{"name": "Amma", "relation": "mother", "phone": "+919876543210"}], "consent": True, "noticeVersion": EM.NOTICE_VERSION})
    with SessionLocal() as db:
        sid = db.get(M.User, "usr_riya").short_id
        db.add(M.User(id="usr_ad3", email="ad3@vibeloop.app", handle="@ad3", name="A3", role="super_admin", password_hash=db.get(M.User, "usr_admin").password_hash)); db.commit()
    from tests.conftest import login
    sup = login(client, "ad3@vibeloop.app")
    ask = lambda: client.post("/admin/emergency/requests", headers=admin, json={"userShortId": sid, "reason": "missing_person", "proofRef": "FIR copy 12"})
    rid = ask().json()["id"]; assert ask().status_code == 409                                         # one open request per person and asker
    assert client.get(f"/admin/emergency/requests/{rid}/view", headers=admin).status_code == 403    # not approved yet
    assert client.post(f"/admin/emergency/requests/{rid}/approve", headers=admin, json={"reason": "own approval"}).status_code == 403
    assert client.post(f"/admin/emergency/requests/{rid}/approve", headers=sup, json={"reason": "family confirmed missing"}).json()["status"] == "approved"
    assert client.get(f"/admin/emergency/requests/{rid}/view", headers=sup).status_code == 404       # only the asker views
    v = client.get(f"/admin/emergency/requests/{rid}/view", headers=admin)
    assert v.status_code == 200 and v.headers["cache-control"] == "no-store" and v.json()["contacts"][0]["name"] == "Amma" and v.json()["watermark"]
    client.get(f"/admin/emergency/requests/{rid}/view", headers=admin)
    assert client.get("/admin/emergency/requests?status=viewed", headers=admin).json()["items"][0]["id"] == rid and ask().status_code == 409      # opened, still inside its 15 minutes
    with SessionLocal() as db:
        assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Your emergency info was opened").count() == 1     # told once, at the opening
        assert db.query(EM.EmergencyAccessLog).filter_by(request_id=rid).count() == 4                                 # request, approve, view, view
        r = db.get(EM.EmergencyRequest, rid); r.approved_until = M.now_ms() - 1; db.commit()
    assert client.get(f"/admin/emergency/requests/{rid}/view", headers=admin).status_code == 410
    # the person's own list: one line per request, also after deleting the info and while the feature is off; nobody else's
    assert client.delete("/me/emergency-info", headers=riya).json()["ok"]; monkeypatch.setitem(BASE["features"], "emergency_info", False)
    with SessionLocal() as db: was = db.get(M.User, "usr_admin").role; db.get(M.User, "usr_admin").role = "support"; db.commit()      # a later change of role changes nothing
    got = client.get("/me/emergency-info/openings", headers=riya); (o,) = got.json()["items"]
    assert (o["id"], o["reason"], o["minutes"]) == (rid, "missing_person", 15) and o["by"] == was and o["at"] and "FIR" not in got.text and "Amma" not in got.text and "@" not in got.text
    assert client.get("/me/emergency-info/openings", headers=login(client, "ad3@vibeloop.app")).json()["items"] == []


def test_an_opening_is_never_pushed_to_the_lock_screen():
    """Whoever holds the phone may be the danger: the notice stays inside the app (vibeloop5, R139). Think before adding this kind to push."""
    from app import push
    assert "security" not in push.PUSH_KINDS


def test_the_id_shows_only_while_the_switch_is_on(client, riya, admin, monkeypatch):
    on(monkeypatch, "short_id"); client.post("/admin/short-ids/backfill?batch=2000", headers=admin)
    sid = client.get("/me", headers=riya).json()["shortId"]; assert sid
    monkeypatch.setitem(BASE["features"], "short_id", False)
    from app.cache import cache
    cache.clear(); assert client.get("/me", headers=riya).json()["shortId"] is None
    on(monkeypatch, "short_id"); assert client.get("/me", headers=riya).json()["shortId"] == sid


def test_a_new_account_gets_an_id_while_on(client, monkeypatch):
    from app.new_accounts import apply_defaults
    on(monkeypatch, "short_id")
    with SessionLocal() as db:
        u = M.User(id="usr_new1", email="new1@vibeloop.app", handle="@new1", name="New", password_hash="x"); db.add(u); apply_defaults(db, u); db.commit()
        assert SID.well_formed(db.get(M.User, "usr_new1").short_id)


def test_only_senior_staff_ask_and_one_pending_request_is_kept_by_the_database(client, riya, admin, monkeypatch):
    """The notice says "two senior staff together"; two requests at the same moment must not both be stored."""
    from sqlalchemy.exc import IntegrityError
    on(monkeypatch, "emergency_info", "short_id"); client.post("/admin/short-ids/backfill?batch=2000", headers=admin)
    with SessionLocal() as db:
        sid = db.get(M.User, "usr_riya").short_id; pw = db.get(M.User, "usr_admin").password_hash
        db.add(M.User(id="usr_sup", email="sup1@vibeloop.app", handle="@sup1", name="S", role="ops_admin", password_hash=pw)); db.commit()
    from tests.conftest import login
    low = login(client, "sup1@vibeloop.app"); body = {"userShortId": sid, "reason": "missing_person", "proofRef": "FIR copy 12"}
    assert client.post("/admin/emergency/requests", headers=low, json=body).status_code == 403
    row = lambda: EM.EmergencyRequest(user_id="usr_riya", requester_id="usr_admin", reason="missing_person", proof_ref="p", note="")
    with SessionLocal() as db:
        db.add(row()); db.commit(); db.add(row())
        with pytest.raises(IntegrityError): db.flush()


def test_what_was_saved_can_be_seen_and_deleted_after_the_feature_is_switched_off(client, riya, monkeypatch):
    on(monkeypatch, "emergency_info")
    assert client.put("/me/emergency-info", headers=riya, json={"bloodGroup": "O+", "consent": True, "noticeVersion": EM.NOTICE_VERSION}).status_code == 200
    monkeypatch.setitem(BASE["features"], "emergency_info", False)
    from app.cache import cache
    cache.clear()
    assert client.get("/me/emergency-info", headers=riya).json()["bloodGroup"] == "O+"
    assert client.delete("/me/emergency-info", headers=riya).status_code == 200 and client.get("/me/emergency-info", headers=riya).status_code == 404
