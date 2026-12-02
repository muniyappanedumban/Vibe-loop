import pytest
from app.db import SessionLocal
from app import models as M
from app import journal as J
from app import spark_boost as SB
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

H = 3_600_000


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def on(c, admin, **kw):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    assert c.put("/admin/boosts/settings", json={"enabled": True, **kw}, headers=admin).status_code == 200

def creator_wallet(c, admin, email="u5@demo.vibeloop.app", amount=100000):
    h = login(c, email)
    a = c.post("/business/account", json={"businessName": "Creator Biz", "email": "c@b.co", "category": "other"}, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    o = c.post("/business/wallet/topup", json={"amount": amount}, headers=h).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    return h, a

def post(uid, text="hello", audience="public", age_h=1):
    db = SessionLocal(); p = M.Post(id=M.nid("p"), author_id=uid, kind="thought", text=text, interest="Life", mood="Happy",
                                     at=M.now_ms() - int(age_h * H), audience=audience)
    db.add(p); db.commit(); i = p.id; db.close(); return i

def item(c, h, pid, mode="foryou"):
    for it in c.get(f"/feed/v2?mode={mode}", headers=h).json()["items"]:
        if it["id"] == pid: return it
    return None


def test_paid_boost_labelled_capped_billed_and_reported(client, admin, riya):
    on(client, admin)
    h5, adv = creator_wallet(client, admin)
    pid = post("u5", "boost me")
    r = client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000, "multiplier": 3.0}, headers=h5).json()
    assert r["multiplier"] == 1.5 and r["label"] == "Boosted" and r["kind"] == "paid"          # capped by admin max
    assert client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h5).status_code == 409
    it = item(client, riya, pid)
    assert it["boosted"] and it["boostLabel"] == "Boosted" and it["boostKind"] == "paid"
    item(client, riya, pid)                                                                     # same viewer same day: charged once
    db = SessionLocal()
    from app.routes_advertisers import wallet
    assert wallet(db, adv["id"]) == 100000 - 10 and db.get(SB.SparkBoost, r["id"]).spent == 10
    assert J.balances(db, include_test=True)["revenue_ads"] == -10
    db.add(__import__("app.models_signals", fromlist=["PostView"]).PostView(post_id=pid, viewer_id="u3", day="2026-11-26")); db.commit(); db.close()
    rep = client.get(f"/boosts/{r['id']}", headers=h5).json()
    assert rep["paid"] == {"impressions": 1, "reach": 1} and rep["organic"]["reach"] == 1          # paid vs organic kept apart
    assert client.get(f"/boosts/{r['id']}", headers=riya).status_code == 404
    q = client.get("/boosts/quote?budget=10000", headers=h5).json()
    assert q["pricePerImpression"] == 10 and q["estimatedImpressions"] == 1000
    client.post("/admin/promotions/kill", headers=admin)  # Promotion Centre kill switch: no boosted reach, nothing charged
    v2 = login(client, "u4@demo.vibeloop.app")
    assert not (item(client, v2, pid) or {}).get("boosted")
    assert "boost" not in [d["code"] for d in client.get(f"/posts/{pid}/why", headers=v2).json()["details"]]
    db = SessionLocal(); assert db.get(SB.SparkBoost, r["id"]).spent == 10; db.close()
    client.post("/admin/promotions/unkill", headers=admin)
    it = item(client, v2, pid); assert it and it["boosted"]


def test_switch_teens_and_eligibility(client, admin, riya):
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    h5, _ = creator_wallet(client, admin)
    pid = post("u5")
    assert client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h5).status_code == 403  # admin switch off
    on(client, admin)
    circle = post("u5", audience="circle")
    assert client.post("/boosts", json={"targetKind": "post", "targetId": circle, "budget": 10000}, headers=h5).status_code == 400  # public only
    assert client.post("/boosts", json={"targetKind": "post", "targetId": post("u4"), "budget": 10000}, headers=h5).status_code == 404  # not yours
    db = SessionLocal(); t = db.get(M.User, "u6"); t.profile = {**(t.profile or {}), "teen": True}; db.commit(); db.close()
    teen = login(client, "u6@demo.vibeloop.app")
    assert client.post("/boosts", json={"targetKind": "post", "targetId": post("u6"), "budget": 10000}, headers=teen).status_code == 403
    assert client.get("/boosts/quote?budget=10000", headers=teen).json()["canBuy"] is False
    assert client.put("/admin/boosts/settings", json={"enabled": False}, headers=riya).status_code == 403


def test_never_overrides_blocks_dial_or_mode(client, admin, riya):
    on(client, admin)
    h5, _ = creator_wallet(client, admin)
    pid = post("u5")
    client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h5)
    assert item(client, riya, pid, "fresh").get("boosted") is None                              # chronological tabs: never boosted
    client.put("/me/feed-dial", json={"friends": 0.5, "hype": 0.5, "boosts": False}, headers=riya)
    it = item(client, riya, pid); assert it is None or not it.get("boosted")                    # viewer turned boosts off
    client.put("/me/feed-dial", json={"friends": 0.95, "hype": 0.5}, headers=riya)              # 'boosts' kept off when omitted
    assert client.get("/me/feed-dial", headers=riya).json()["boosts"] is False
    client.put("/me/feed-dial", json={"friends": 0.95, "hype": 0.5, "boosts": True}, headers=riya)
    it = item(client, riya, pid); assert it is None or not it.get("boosted")                    # 'people you know': stranger boost ignored
    v4 = login(client, "u4@demo.vibeloop.app")
    db = SessionLocal(); db.add(M.Edge(user_id="u4", kind="block", target="u5")); db.commit(); db.close()
    assert item(client, v4, pid) is None                                                        # blocks win over boosts
    db = SessionLocal(); p = db.get(M.Post, pid); p.hidden = True; db.commit(); db.close()
    assert item(client, login(client, "u3@demo.vibeloop.app"), pid) is None                     # hidden by safety: gone


def test_multiplier_is_capped_in_ranking():
    class P:  # minimal post stand-in
        def __init__(s, i): s.id, s.author_id, s.audience = i, "x", "public"
    b = SB.SparkBoost(target_kind="post", target_id="a", author_id="x", kind="awarded", multiplier_bps=30000, by="t", starts_at=0, ends_at=10**15)
    db = SessionLocal(); db.merge(M.KV(ns="boost", key="settings", value={"enabled": True, "maxMultiplier": 1.2})); db.commit()
    orig_live, orig_ok = SB.live, SB.viewer_ok
    SB.live = lambda db, kind, ids, now=None: {"a": b}; SB.viewer_ok = lambda *a, **k: True
    try:
        out, used = SB.apply(db, M.User(id="v"), [(10.0, P("a")), (10.0, P("b")), (-10.0, P("c"))], {})
        assert dict((p.id, s) for s, p in out) == {"a": 12.0, "b": 10.0, "c": -10.0} and set(used) == {"a"}
    finally:
        SB.live, SB.viewer_ok = orig_live, orig_ok; db.close()


def test_awarded_boost_audited_capped_and_stoppable(client, admin, riya):
    on(client, admin, maxAwardImpressions=100)
    pid = post("u5", "community pick")
    assert client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid, "impressions": 1, "reason": "x"}, headers=admin).status_code == 422
    assert client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid, "impressions": 500, "reason": "too many"}, headers=admin).status_code == 400
    assert client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid, "impressions": 1, "reason": "community pick"}, headers=riya).status_code == 403
    r = client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid, "impressions": 1, "reason": "community pick"}, headers=admin).json()
    assert r["kind"] == "awarded" and r["spent"] == 0
    assert item(client, riya, pid)["boostKind"] == "awarded"
    db = SessionLocal()
    assert db.get(SB.SparkBoost, r["id"]).status == "completed"                                 # impression cap reached
    assert db.query(M.Audit).filter(M.Audit.action == "boost.award").count() == 1
    assert db.query(M.Notice).filter(M.Notice.user_id == "u5", M.Notice.title == "Your post got a Spark Boost").count() == 1
    db.close()
    pid2 = post("u4", "another")
    r2 = client.post("/admin/boosts/award", json={"targetKind": "post", "targetId": pid2, "impressions": 50, "reason": "featured"}, headers=admin).json()
    assert client.post(f"/admin/boosts/{r2['id']}/stop", json={"reason": "reported"}, headers=admin).json()["status"] == "stopped"
    it = item(client, riya, pid2); assert it is None or not it.get("boosted")


def test_blink_boost_leads_tray_labelled(client, admin, riya):
    on(client, admin)
    h5, _ = creator_wallet(client, admin)
    db = SessionLocal()
    old = M.Spark(author_id="u5", hue=10, text="boost my blink", at=M.now_ms() - 20 * H); db.add(old)
    for i in range(3): db.add(M.Spark(author_id="u4", hue=20, text=f"newer {i}", at=M.now_ms() - i * 1000))
    db.commit(); sid = old.id; db.close()
    assert client.post("/boosts", json={"targetKind": "blink", "targetId": sid, "budget": 10000}, headers=h5).status_code == 200
    sp = client.get("/bootstrap", headers=riya).json()["social"]["sparks"]
    assert sp[0]["id"] == sid and sp[0]["boosted"] and sp[0]["boostLabel"] == "Boosted"
    assert not any(x.get("boosted") for x in sp[1:])
