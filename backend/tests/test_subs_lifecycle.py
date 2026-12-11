import pytest
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from app.routes_subs import SubEvent

DAY = 86_400_000


pytestmark = pytest.mark.usefixtures("dated")   # trials are for known adults: the seed has no date on purpose
@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "plink_" + k["order_id"], "url": "https://rzp.example/" + k["order_id"]})

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "subscriptions": True}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    from tests.conftest import plans_on
    plans_on(c, admin)

def buy(plan="plan_backstage", user="usr_riya"):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id=user, kind="subscription", ref_id=plan, amount=9900, provider="razorpay", test_mode=True)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit()
    s = db.query(M.Subscription).filter_by(order_id=o.id).one(); sid = s.id; db.close(); return sid

def shift(sid, **kw):
    db = SessionLocal(); s = db.get(M.Subscription, sid)
    for k, v in kw.items(): setattr(s, k, v)
    db.commit(); db.close()

def get(sid):
    db = SessionLocal(); s = db.get(M.Subscription, sid); r = (s.status, s.renews_at, s.plan_id); db.close(); return r

def pay(order_id):
    db = SessionLocal(); mark_paid(db, order_id, "razorpay"); db.commit(); db.close()


def test_buy_view_entitlements(client, riya, admin):
    setup(client, admin); sid = buy()
    me = client.get("/me/subscription", headers=riya).json()["subscription"]
    assert me["id"] == sid and me["status"] == "active" and me["entitlements"]["active"]
    assert client.get("/me/entitlements", headers=riya).json()["plan"] == "plan_backstage"


def test_cancel_resume_and_expire_at_period_end(client, riya, admin):
    setup(client, admin); sid = buy()
    c = client.post("/me/subscription/cancel", headers=riya).json()
    assert c["cancelAtPeriodEnd"] and c["status"] == "active"
    assert client.post("/me/subscription/renew", json={}, headers=riya).status_code == 409  # outside window / cancelled
    assert client.post("/me/subscription/resume", headers=riya).json()["cancelAtPeriodEnd"] is False
    client.post("/me/subscription/cancel", headers=riya)
    shift(sid, renews_at=M.now_ms() - 1000)
    assert client.get("/me/subscription", headers=riya).json()["subscription"] is None
    assert get(sid)[0] == "expired"
    assert client.get("/me/entitlements", headers=riya).json()["plan"] is None


def test_renewal_window_pay_extends_period(client, riya, admin):
    setup(client, admin); sid = buy()
    old = get(sid)[1]
    assert client.post("/me/subscription/renew", json={}, headers=riya).status_code == 409  # window not open yet
    shift(sid, renews_at=M.now_ms() + 2 * DAY)  # inside the 3-day notice window
    sub = client.get("/me/subscription", headers=riya).json()
    assert any(h["kind"] == "renewal_due" for h in sub["history"])
    r = client.post("/me/subscription/renew", json={}, headers=riya).json()
    assert r["payUrl"].startswith("https://rzp.example/")
    assert client.post("/me/subscription/renew", json={}, headers=riya).json()["reused"] is True  # same link, no duplicate order
    renews = get(sid)[1]; pay(r["orderId"])
    st, after, _ = get(sid)
    assert st == "active" and after == renews + 30 * DAY
    db = SessionLocal(); assert db.query(M.Subscription).filter_by(user_id="usr_riya").count() == 1; db.close()  # renewed, not duplicated


def test_past_due_grace_then_expiry_and_late_payment(client, riya, admin):
    setup(client, admin); sid = buy()
    shift(sid, renews_at=M.now_ms() - 1000)
    s = client.get("/me/subscription", headers=riya).json()["subscription"]
    assert s["status"] == "past_due" and s["graceUntil"] and s["entitlements"]["active"] and s["failedRenewals"] == 1
    r = client.post("/me/subscription/renew", json={}, headers=riya).json()
    # grace ends before payment → expired
    db = SessionLocal(); from app.routes_subs import SubLifecycle; db.get(SubLifecycle, sid).grace_until = M.now_ms() - 1; db.commit(); db.close()
    client.post("/admin/subscriptions/run", headers=admin)
    assert get(sid)[0] == "expired"
    pay(r["orderId"])  # late payment restarts a fresh period from now
    st, renews, _ = get(sid)
    assert st == "active" and renews > M.now_ms() + 29 * DAY


def test_plan_change_applies_at_renewal(client, riya, admin):
    setup(client, admin)
    db = SessionLocal(); db.add(M.Plan(id="plan_pro_test", name="Creator Pro", period="year", prices={"IN": 99900})); db.commit(); db.close()
    sid = buy()
    ch = client.post("/me/subscription/change", json={"planId": "plan_pro_test"}, headers=riya).json()
    assert ch["pendingPlan"]["id"] == "plan_pro_test" and ch["planId"] == "plan_backstage"
    shift(sid, renews_at=M.now_ms() + DAY)
    r = client.post("/me/subscription/renew", json={}, headers=riya).json()
    db = SessionLocal(); assert db.get(M.Order, r["orderId"]).amount == 99900; db.close()
    renews = get(sid)[1]; pay(r["orderId"])
    st, after, plan = get(sid)
    assert plan == "plan_pro_test" and after == renews + 365 * DAY
    client.put("/admin/subscriptions/settings", json={"allowPlanChange": False}, headers=admin)
    assert client.post("/me/subscription/change", json={"planId": "plan_backstage"}, headers=riya).status_code == 403


def test_admin_list_actions_events_and_rbac(client, riya, admin):
    setup(client, admin); sid = buy()
    assert client.get("/admin/subscriptions", headers=riya).status_code == 403
    from app.cache import cache; cache.clear()
    t = client.get("/admin/subscriptions/summary", headers=admin).json(); assert t["active"] >= 1 and t.keys() == {"active", "renewing7d", "late", "cancelled30d"}
    assert client.get("/admin/subscriptions/summary", headers=riya).status_code == 403
    rows = client.get("/admin/subscriptions?status=active", headers=admin).json()
    assert any(r["id"] == sid and r["handle"] for r in rows)
    e = client.post(f"/admin/subscriptions/{sid}/action", json={"action": "extend", "days": 10, "reason": "goodwill"}, headers=admin).json()
    assert e["status"] == "active"
    c = client.post(f"/admin/subscriptions/{sid}/action", json={"action": "cancel_now", "reason": "fraud"}, headers=admin).json()
    assert c["status"] == "cancelled" and c["entitlements"]["active"] is False
    assert client.post(f"/admin/subscriptions/{sid}/action", json={"action": "reactivate", "reason": "mistake"}, headers=admin).json()["status"] == "active"
    ev = [x["kind"] for x in client.get(f"/admin/subscriptions/{sid}/events", headers=admin).json()]
    assert ev[:3] == ["admin_reactivate", "admin_cancel_now", "admin_extend"]
    assert client.put("/admin/subscriptions/settings", json={"graceDays": 99}, headers=admin).status_code == 400
    assert client.put("/admin/subscriptions/settings", json={"graceDays": 5}, headers=admin).json()["graceDays"] == 5


def test_advance_all_lock_and_interval_setting(client, admin):
    setup(client, admin); sid = buy()
    shift(sid, renews_at=M.now_ms() - 1000)
    from app.routes_subs import advance_all, ADVANCE_LOCK
    from sqlalchemy import text
    holder = SessionLocal(); holder.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": ADVANCE_LOCK})
    db = SessionLocal(); assert advance_all(db) is None; db.close()  # another worker holds the lock → skip
    holder.rollback(); holder.close()
    db = SessionLocal(); r = advance_all(db); db.close()
    assert r["changed"].get(sid) == "past_due"
    assert client.put("/admin/subscriptions/settings", json={"advanceEverySec": 5}, headers=admin).status_code == 400
    assert client.put("/admin/subscriptions/settings", json={"advanceEverySec": 60}, headers=admin).json()["advanceEverySec"] == 60


def test_advance_all_takes_only_what_is_due_in_steps(client, admin, monkeypatch):
    from app import routes_subs as S
    setup(client, admin); monkeypatch.setattr(S, "AT_ONCE", 1)
    late, soon, far = buy(), buy(user="u4"), buy(user="u5"); now = M.now_ms()
    shift(late, renews_at=now - 1000); shift(soon, renews_at=now + DAY); shift(far, renews_at=now + 20 * DAY)
    seen = []; real = S.advance; monkeypatch.setattr(S, "advance", lambda db, s, now=None: (seen.append(s.id), real(db, s, now))[1])
    with SessionLocal() as db: r = S.advance_all(db)
    assert {late, soon} <= set(seen) and far not in seen and r["changed"].get(late) == "past_due" and get(soon)[0] == "active"
    seen.clear()
    with SessionLocal() as db: S.advance_all(db)
    assert not {late, soon, far} & set(seen)      # told once, and in its days of grace
    db = SessionLocal(); db.get(S.SubLifecycle, late).grace_until = now - 1; db.commit(); db.close()
    with SessionLocal() as db: assert S.advance_all(db)["changed"].get(late) == "expired"
    shift(soon, renews_at=now - 1000); shift(far, renews_at=now - 1000); monkeypatch.setattr(S, "AT_ONCE", 50)      # one that fails doesn't stop the one beside it
    def bad(db, s, now=None):
        if s.id == soon: raise ValueError("broken")
        return real(db, s, now)
    monkeypatch.setattr(S, "advance", bad)
    with SessionLocal() as db: r = S.advance_all(db)["changed"]
    assert r.get(far) == "past_due" and soon not in r and get(soon)[0] == "active" and get(far)[0] == "past_due"


def test_durations_trials_and_no_auto_renew(client, riya, admin):
    """India pricing spec §3: 1–365-day and custom durations, one-time plans, free trials that end without a charge,
    and archiving a plan keeps the rights people already have."""
    setup(client, admin)
    ps = client.get("/admin/money/plans", headers=admin).json()
    base = [{**{k: p[k] for k in ("id", "name", "perks", "prices", "sort")}, "active": True} for p in ps]
    from tests.conftest import plan_approved
    assert client.put("/admin/money/plans", headers=admin, json=[{**base[0], "period": "2000d"}]).status_code in (400, 422)
    r = client.put("/admin/money/plans", headers=admin, json=[{**base[0], "period": "15d", "trialDays": 7}, {**base[1], "period": "once"}])
    plan_approved(client, r)
    pub = {p["id"]: p for p in client.get("/money/plans", headers=riya).json()}
    assert pub["plan_backstage"]["period"] == "15d" and pub["plan_backstage"]["trialDays"] == 7 and pub["plan_backstage"]["autoRenew"] is False
    t = client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"}); assert t.status_code == 200, t.text
    assert client.get("/me/entitlements", headers=riya).json()["plan"] == "plan_backstage"
    shift(t.json()["id"], renews_at=1)                                                               # trial time is up
    e = client.get("/me/entitlements", headers=riya).json(); assert e["plan"] is None and e["status"] in ("expired", "none")   # safe fallback: no perks
    assert client.post("/me/subscription/trial", headers=riya, json={"planId": "plan_backstage"}).status_code == 409        # one trial per plan
    db = SessionLocal(); n = db.query(M.Order).filter(M.Order.user_id == "usr_riya", M.Order.kind == "subscription").count(); db.close()
    assert n == 0                                                                                    # nothing was charged
    from app.routes_subs import period_to_ms, DAY
    assert period_to_ms("7d") == 7 * DAY and period_to_ms("365d") == 365 * DAY and period_to_ms("once") >= 100 * 365 * DAY
    assert period_to_ms("quarter") == 91 * DAY      # L593: quarterly plans


def test_plan_unlocks_only_its_features(client, riya, admin):
    """Social spec §19 (vlq #336): a subscription never unlocks everything — only the features its plan lists."""
    setup(client, admin)
    ps = client.get("/admin/money/plans", headers=admin).json()
    base = [{**{k: p[k] for k in ("id", "name", "perks", "prices", "sort", "period")}, "active": True} for p in ps]
    assert client.put("/admin/money/plans", headers=admin, json=[{**base[0], "features": ["everything"]}]).status_code == 400
    assert client.put("/admin/money/plans", headers=admin, json=[{**base[0], "features": ["hd_download"]}, base[1]]).status_code == 200
    from app.routes_subs import has_feature
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    assert not has_feature(db, u, "hd_download"); db.close()
    buy("plan_backstage")
    f = client.get("/me/features", headers=riya).json()["features"]
    assert f["hd_download"] is True and f["watermark_free"] is False and f["magic_filters"] is False
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    assert has_feature(db, u, "hd_download") and not has_feature(db, u, "uhd_download") and not has_feature(db, u, "made_up"); db.close()
