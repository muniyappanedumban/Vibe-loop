"""Notices for staff (staff_news.py), sign-ins on the People page, and the dashboard's day, week and month."""
import pytest
from app import alert_sink as AS, models as M, staff_news as N, watch as W
from app.db import SessionLocal


@pytest.fixture
def db(client, monkeypatch):
    monkeypatch.setattr(AS, "current_alerts", lambda db: [])
    def clear(s): s.execute(M.KV.__table__.delete().where(M.KV.ns == "ops", M.KV.key.in_(("news_told", "alertsink")))); s.execute(M.SecurityEvent.__table__.delete().where(M.SecurityEvent.detail == "t-news")); s.commit()
    with SessionLocal() as s: clear(s); yield s; s.rollback(); clear(s)

def put(client, h, **news): return client.put("/admin/ops/alert-sink", headers=h, json={"news": news})


def test_each_kind_has_its_own_switch_and_nothing_goes_out_before(client, admin, riya, db, monkeypatch):
    sent = []; monkeypatch.setattr(W, "mail", lambda db, to, alerts: sent.append([a["key"] for a in alerts]) or True); monkeypatch.setattr(N, "found", lambda db, kind, since: f"{kind} line")
    n = lambda kind: db.query(M.Notice).filter_by(body=f"{kind} line. Open the admin, {N.KINDS[kind][1]}.").count()      # noqa: E731
    assert not any(w for x in client.get("/admin/ops/alert-sink", headers=admin).json()["news"].values() for w in x.values())
    AS.evaluate_and_send(db); assert not sent and not any(n(k) for k in N.KINDS)
    r = put(client, admin, accounts={"app": True}, signins={"mail": True}); assert r.status_code == 200 and r.json()["news"]["accounts"] == {"app": True, "mail": False} and r.json()["tellStaff"] is False; db.expire_all()
    AS.evaluate_and_send(db); had = n("accounts"); assert had >= 1 and sent == [["signins"]] and n("signins") == 0 and n("papers") == 0
    AS.evaluate_and_send(db); assert n("accounts") == had and len(sent) == 1      # once a day
    assert put(client, admin, accounts={"app": False}).json()["news"]["signins"]["mail"] is True      # the other one stays
    for bad in ({"nope": {"app": True}}, {"accounts": {"app": 1}}, {"accounts": {"sms": True}}, {"accounts": True}): assert client.put("/admin/ops/alert-sink", headers=admin, json={"news": bad}).status_code == 400, bad
    assert put(client, riya, accounts={"app": True}).status_code == 403

def test_an_email_that_did_not_go_out_is_tried_again_and_nothing_is_said_about_nothing(client, admin, db, monkeypatch):
    tries = []; monkeypatch.setattr(W, "mail", lambda db, to, alerts: bool(tries.append(1)) ); put(client, admin, errors={"mail": True}); db.expire_all()
    monkeypatch.setattr(N, "found", lambda db, kind, since: ""); AS.evaluate_and_send(db); assert not tries
    monkeypatch.setattr(N, "found", lambda db, kind, since: "3 in the last hour"); AS.evaluate_and_send(db); AS.evaluate_and_send(db); assert len(tries) == 2

def test_the_numbers_are_counted_and_carry_no_names(client, riya, db):
    from app.models_shop import ShopStore
    from app.trust_models import TrustDoc
    me = client.get("/me", headers=riya).json()["id"]; now = M.now_ms(); assert N.found(db, "accounts", now + 1) == "" and N.found(db, "signins", now + 1) == ""
    for k in ("mfa_failed", "password_guessing", "sign_in"): db.add(M.SecurityEvent(user_id=me, kind=k, detail="t-news", at=now + 10))
    s = ShopStore(owner_id=me, name="Waits here", kind="grocery", state="waiting"); d = TrustDoc(user_id=me, kind="t_news", status="accepted", valid_until=now + 5 * N.DAY); db.add_all([s, d]); db.commit()
    try:
        assert N.found(db, "signins", now + 1) == "2 at 1 accounts since the last notice"; p = N.found(db, "papers", 0); assert "stores" in p and "Waits" not in p and N.found(db, "ending", 0).endswith("papers in the next 30 days")
        for k in N.KINDS: N.found(db, k, 0)
    finally: db.delete(s); db.delete(d); db.commit()

def test_people_show_sign_ins_and_failed_tries(client, admin, riya, db):
    me = client.get("/me", headers=riya).json()["id"]; a = f"/admin/users/{me}/security"; before = client.get(a, headers=admin).json()
    from app import activity as A
    A.reset_memo(); A.touch(db, me)      # another test may have emptied the days while this process still remembers them
    db.add(M.SecurityEvent(user_id=me, kind="mfa_failed", detail="t-news")); ended = M.AuthSession(user_id=me, device_name="Old phone", revoked_at=M.now_ms(), created_at=M.now_ms() + 5); db.add(ended); db.commit()
    v = client.get(a, headers=admin).json(); assert v["failed30"] == before["failed30"] + 1 and v["history"][0]["device"] == "Old phone" and v["history"][0]["endedAt"] and all(x["id"] != ended.id for x in v["sessions"]) and v["activeDays30"] >= 1
    u = next(x for x in client.get("/admin/users?q=riya&more=true", headers=admin).json() if x["id"] == me); assert u["failed30"] == v["failed30"] and u["lastSignInAt"] == ended.created_at and u["verified"] in (True, False)
    for want in ("true", "false"): assert all(x["verified"] is (want == "true") for x in client.get(f"/admin/users?verified={want}&more=true", headers=admin).json())
    assert client.get(a, headers=riya).status_code == 403; db.delete(ended); db.commit()

def test_the_dashboard_counts_by_day_week_and_month(client, admin, riya, db):
    get = lambda: client.get("/admin/overview", headers=admin).json()["periods"]; was = get(); me = client.get("/me", headers=riya).json()["id"]; now = M.now_ms()      # noqa: E731
    from app import activity as A
    A.reset_memo(); A.touch(db, me); t0 = A.day_start_ms(A.today()); o = lambda i, at, test: M.Order(id=f"ord_per_{i}", user_id=me, kind="tip", ref_id="x", amount=700, currency="INR", status="paid", provider="razorpay", provider_ref=f"per_{i}", pay_url="", test_mode=test, at=at, paid_at=at, note="")      # noqa: E731
    rows = [o("a", now, False), o("b", now, True), o("c", t0 - 3 * N.DAY, False), o("d", t0 - 20 * N.DAY, False), o("e", t0 - 40 * N.DAY, False)]; db.add_all(rows); db.commit()
    try:
        is_ = get(); assert [is_[k]["payments"] - was[k]["payments"] for k in ("day", "week", "month")] == [1, 2, 3] and is_["week"]["paidPaise"] - was["week"]["paidPaise"] == 1400 and is_["day"]["accounts"] <= is_["week"]["accounts"] <= is_["month"]["accounts"] and is_["day"]["active"] >= 1
        # beside each number stands the same length of time just before, up to this time of day
        b = {k: is_[k]["before"]["payments"] - was[k]["before"]["payments"] for k in ("day", "week", "month")}; assert b == {"day": 0, "week": 0, "month": 1} and "before" not in is_["day"]["before"]
    finally:
        for r in rows: db.delete(r)
        db.commit()
