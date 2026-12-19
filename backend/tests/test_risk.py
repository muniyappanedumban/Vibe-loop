from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app import models_recon as R
from app.routes_money import mark_paid
from tests.conftest import login

H, DAY = 3_600_000, 86_400_000


def money(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "holdDays": 0}, headers=admin)

def order(payer, creator, amount=1000, kind="tip", at=None):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id=payer, kind=kind, ref_id="x", creator_id=creator, amount=amount, provider="razorpay", test_mode=False)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay")
    if at: o.paid_at = at
    db.commit(); oid = o.id; db.close(); return oid

def flags(c, admin, **q): return c.get("/admin/risk/flags", params=q, headers=admin).json()


def test_velocity_and_dedupe(client, admin, riya):
    money(client, admin)
    client.put("/admin/risk/settings", json={"velocityOrdersPerHour": 3}, headers=admin)
    for _ in range(3): order("u4", "usr_riya")
    assert client.post("/admin/risk/scan", headers=riya).status_code == 403
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"].get("payment_velocity") == 1
    assert client.post("/admin/risk/scan", headers=admin).json()["newFlags"] == 0  # same day → deduped
    f = flags(client, admin, kind="payment_velocity")[0]
    assert f["subjectId"] == "u4" and f["evidence"]["ordersLastHour"] == 3


def test_circular_tipping_auto_holds_and_dismiss_releases(client, admin, riya):
    money(client, admin)
    order("u4", "usr_riya"); order("usr_riya", "u4")
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["circular_money"] == 2 and r["autoHolds"] == 2
    assert client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["onHold"] is True
    f = next(x for x in flags(client, admin, kind="circular_money") if x["subjectId"] == "usr_riya")
    assert f["action"] == "auto_hold"
    client.post(f"/admin/risk/flags/{f['id']}/resolve", json={"action": "dismiss", "note": "siblings, legit"}, headers=admin)
    assert client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["onHold"] is False
    s = client.get("/admin/risk/summary", headers=admin).json()
    assert s["riskHolds"] == 1 and s["open"]["high"] == 1  # the other side still open + held


def test_creator_refund_ratio_and_repeat_refunds(client, admin):
    money(client, admin)
    client.put("/admin/risk/settings", json={"creatorRefundMinSales": 3, "creatorRefundRatio": 0.5, "repeatRefunds30d": 2, "autoHoldOnHigh": False}, headers=admin)
    oids = [order("u4", "u1") for _ in range(4)]
    db = SessionLocal()
    for oid in oids[:2]: db.add(R.Refund(order_id=oid, amount=1000, status="processed", requested_by="t"))
    db.commit(); db.close()
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["creator_refunds"] == 1 and r["byKind"]["repeat_refunds"] == 1 and r["autoHolds"] == 0


def test_shared_device_and_new_account_spike(client, admin):
    money(client, admin)
    client.put("/admin/risk/settings", json={"newAccountEarnings": 5000, "autoHoldOnHigh": False}, headers=admin)
    db = SessionLocal()
    for uid in ("u4", "u5"): db.add(M.AuthSession(user_id=uid, device_id="dev-shared-1"))
    u5 = db.get(M.User, "u5"); u5.created_at = M.now_ms() - DAY; db.commit(); db.close()
    order("u4", "u5", amount=10000)
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["shared_device"] == 1 and r["byKind"]["earnings_spike"] >= 1


def test_fake_engagement_and_suspend(client, admin, riya):
    client.put("/admin/risk/settings", json={"fakeEngagementMinReactions": 3}, headers=admin)
    pid = client.post("/posts", json={"kind": "thought", "text": "boost me"}, headers=riya).json()["id"]
    db = SessionLocal()
    for i in range(4):
        db.add(M.User(id=f"bot{i}", email=f"bot{i}@x.test", handle=f"@bot{i}", name=f"Bot {i}", role="fan", hue=1, password_hash="x", created_at=M.now_ms() - H))
        db.flush(); db.add(M.PostReaction(user_id=f"bot{i}", post_id=pid, key="heart"))
    db.commit(); db.close()
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["fake_engagement"] == 1
    f = flags(client, admin, kind="fake_engagement")[0]
    assert f["evidence"]["authorId"] == "usr_riya"
    assert client.post(f"/admin/risk/flags/{f['id']}/resolve", json={"action": "suspend", "note": "bought likes"}, headers=admin).json()["status"] == "confirmed"
    db = SessionLocal(); assert db.get(M.User, "usr_riya").suspended; db.close()


def test_settings_validation(client, admin):
    assert client.put("/admin/risk/settings", json={"bogus": 1}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"creatorRefundRatio": 2}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"scanEveryMin": 1}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"enabled": False}, headers=admin).json()["enabled"] is False


def test_a_flag_gives_no_more_power_than_the_users_page(client, admin):
    """Finance staff could suspend anyone through a flag, the owner too, and decide flags about themselves."""
    from app.routes_risk import RiskFlag
    db = SessionLocal(); fin = db.get(M.User, "u4"); fin.role = "finance_admin"; db.get(M.User, "u5").role = "moderator"; email = fin.email
    boss = db.query(M.User).filter(M.User.role == "owner").first().id
    for uid in ("u1", "u4", "u5", boss): db.add(RiskFlag(id=f"rf_p{uid}", kind="earnings_spike", severity="medium", subject_type="creator", subject_id=uid, dedupe=f"p{uid}"))
    db.add(RiskFlag(id="rf_ppost", kind="fake_engagement", severity="medium", subject_type="post", subject_id="po_x", evidence={"authorId": "u4"}, dedupe="ppost"))
    db.commit(); db.close(); h = login(client, email)
    def act(fid, action, who): return client.post(f"/admin/risk/flags/rf_p{fid}/resolve", json={"action": action, "note": "a test"}, headers=who).status_code
    assert [act(x, "suspend", h) for x in (boss, "u5", "u1")] == [403, 403, 403]          # finance staff hold no users.write
    assert [act("u4", x, h) for x in ("dismiss", "release", "suspend")] == [403] * 3 and act("post", "dismiss", h) == 403     # about themselves
    assert act("u1", "hold", h) == 200 and act("u1", "release", h) == 200                   # what finance staff are there for
    db = SessionLocal(); db.get(M.User, "u4").role = "super_admin"; db.commit(); db.close()   # holds users.write
    assert [act(x, "suspend", h) for x in (boss, "u5", "u1")] == [403, 403, 200] and act(boss, "suspend", admin) == 403 and act("u5", "suspend", admin) == 200
    db = SessionLocal(); assert not db.get(M.User, boss).suspended and db.get(M.User, "u5").suspended; db.close()


def test_a_state_limit_covers_the_person_behind_a_flag(client):
    from types import SimpleNamespace as N
    from app.routes_risk import RiskFlag
    from app.staff_security import people_named
    with SessionLocal() as db:
        db.add(RiskFlag(id="rf_z1", kind="x", severity="low", subject_type="user", subject_id="u1", dedupe="z1"))
        db.add(RiskFlag(id="rf_z2", kind="x", severity="low", subject_type="post", subject_id="po_1", evidence={"authorId": "u4"}, dedupe="z2")); db.flush()
        ask = lambda i: people_named(db, N(query_params={}, path_params={"fid": i}, _json={}), f"/admin/risk/flags/{i}/resolve")
        assert ask("rf_z1") == {"u1"} and ask("rf_z2") == {"u4"}; db.rollback()


def test_a_failed_query_loses_only_its_own_flags(client, admin, monkeypatch):
    from sqlalchemy import text
    from app import routes_risk as K
    def good(i): return lambda db, cfg, now: [K.flag(db, "repeat_refunds", "low", "user", f"u{i}", {}, cfg, key="sql")]
    def bad(db, cfg, now): K.flag(db, "repeat_refunds", "low", "user", "u9", {}, cfg, key="sql"); db.execute(text("SELECT 1/0"))
    g1, g2 = good(1), good(2); monkeypatch.setattr(K, "DETECTORS", [g1, bad, g2])
    assert client.post("/admin/risk/scan", headers=admin).json()["newFlags"] == 2
    db = SessionLocal(); got = {f.subject_id for f in db.query(K.RiskFlag).filter(K.RiskFlag.dedupe.endswith(":sql"))}; db.close()
    assert got == {"u1", "u2"}


def test_one_coupon_paid_by_several_accounts_on_one_device(client, admin):
    """A code counts once per person: several accounts on one phone are the way round it. OFF until staff turn it on."""
    now = M.now_ms()
    with SessionLocal() as db:
        for i, (u, dev, code) in enumerate((("u1", "phone", "SAVE10"), ("u4", "phone", "SAVE10"), ("u5", "phone", "SAVE10"), ("u6", "phone", "OTHER1"), ("u2", "", "SAVE10"), ("u3", "own", "SAVE10"))):      # u4 used it for the joining fee: every kind that takes a code counts
            db.add(M.AuthSession(user_id=u, device_id=dev)); db.add(M.AuthSession(user_id=u, device_id=dev))       # signed in twice: still one account
            db.add(M.Order(id=f"ord_cp{i}", user_id=u, kind="join_fee" if u == "u4" else "subscription", ref_id="pro", amount=100, provider="razorpay", test_mode=False, status="paid", note=f"coupon:{code}", paid_at=now - H if u != "u5" else now - 9 * DAY))
        db.commit()
    scan = lambda: client.post("/admin/risk/scan", headers=admin).json()["byKind"].get("coupon_abuse", 0)
    assert scan() == 0
    client.put("/admin/risk/settings", json={"couponCheck": True, "couponAccounts": 4}, headers=admin); assert scan() == 0
    client.put("/admin/risk/settings", json={"couponAccounts": 3}, headers=admin); assert scan() == 2 and scan() == 0      # u5 paid long ago: counted, not flagged
    got = flags(client, admin, kind="coupon_abuse")
    assert {f["subjectId"] for f in got} == {"u1", "u4"} and got[0]["evidence"] == {"coupon": "SAVE10", "accountsOnDevice": 3}
