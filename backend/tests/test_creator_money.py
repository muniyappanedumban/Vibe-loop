"""vlq #228 PRD monetisation extras: tip jar goal, pause, refund policy, fan LTV, forecast."""
from tests.conftest import login
from tests.test_earn import fake_provider, on as money, adult, pay  # noqa: F401  (fake_provider: autouse)
import pytest
def switches(client, admin, yes=True):
    base = client.get("/admin/config/layers", headers=admin).json(); base = (base.get("layers") or base)["base"]      # a save replaces the whole layer: what is on stays on
    r = client.put("/admin/config/base", headers=admin, json={**base, "features": {**base.get("features", {}), "creatorBooks": yes, "creatorSales": yes}}); assert r.status_code == 200, r.text
def on(client, admin): money(client, admin); switches(client, admin)
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def test_jar_pause_policy_fans_forecast(client, admin, riya):
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    assert client.put("/me/tip-jar", json={"title": "New mic", "goal": 10000}, headers=riya).json()["raised"] == 0
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 6000}, headers=fan).json()["orderId"])
    client.post("/money/tips", json={"to": "usr_riya", "amount": 9000}, headers=fan)  # unpaid: not counted
    j = client.get("/creators/usr_riya/tip-jar", headers=fan).json()["jar"]
    assert j["raised"] == 6000 and j["percent"] == 60 and not j["reached"]
    assert client.put("/me/tip-jar", json={"title": "x", "goal": 50}, headers=riya).status_code == 422
    client.put("/me/refund-policy", json={"days": 7, "text": "Ask within a week"}, headers=riya)
    client.put("/me/monetisation/pause", json={"paused": True}, headers=riya)
    g = client.get("/creators/usr_riya/tip-jar", headers=fan).json()
    assert g["paused"] and g["jar"] is None and g["refundPolicy"]["days"] == 7
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).status_code == 409
    client.put("/me/monetisation/pause", json={"paused": False}, headers=riya)
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).status_code == 200
    f = client.get("/me/earn/fans", headers=riya).json()
    assert f[0]["userId"] == "u4" and f[0]["lifetime"] == 6000 and f[0]["payments"] == 1
    assert client.get("/me/earn/fans", headers=fan).json() == []       # fans list is the creator's own only
    fc = client.get("/me/earn/forecast", headers=riya).json()
    assert len(fc["history"]) == 6 and "estimate" in fc["next"]
    assert client.delete("/me/tip-jar", headers=riya).json()["ok"]
    assert client.get("/creators/usr_riya/tip-jar", headers=fan).json()["jar"] is None


def test_costs_merch_credits(client, admin, riya):
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 7000}, headers=fan).json()["orderId"])
    import datetime as dt
    m = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    r = client.post("/me/earn/costs", json={"month": m, "amount": 2500, "note": "mic"}, headers=riya).json()
    assert 0 < r["revenue"] < 7000 and r["revenue"] + r["fee"] == 7000 and r["costs"] == 2500 and r["net"] == r["revenue"] - 2500
    assert client.get("/me/earn/costs?month=2026-13", headers=riya).status_code == 400
    assert client.put("/me/merch-links", json=[{"title": "Tee", "url": "http://x.in"}], headers=riya).status_code == 400
    client.put("/me/merch-links", json=[{"title": "Tee", "url": "https://shop.example.in/tee"}], headers=riya)
    assert client.post("/creators/usr_riya/merch/0/click", headers=fan).json()["url"].startswith("https://")
    assert "clicks" not in client.get("/creators/usr_riya/merch", headers=fan).json()[0]
    assert client.get("/creators/usr_riya/merch", headers=riya).json()[0]["clicks"] == 1
    other = login(client, "u5@demo.vibeloop.app")
    assert client.put("/creators/usr_riya/credits/me", json={"name": "X"}, headers=other).status_code == 403
    client.put("/creators/usr_riya/credits/me", json={"name": "Asha K"}, headers=fan)
    assert client.get("/creators/usr_riya/credits", headers=other).json()["names"] == ["Asha K"]
    client.put("/creators/usr_riya/credits/me", json={"show": False}, headers=fan)
    assert client.get("/creators/usr_riya/credits", headers=other).json()["names"] == []


def test_top_supporters_invite(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app"); other = login(client, "u5@demo.vibeloop.app")
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 9000}, headers=fan).json()["orderId"])
    with SessionLocal() as db: db.add(M.Loop(id="lsup", owner_id="usr_riya", title="Supporters cut", template="Comedy short", size_limit=8, members=[])); db.commit()
    assert client.post("/me/loops/lsup/invite-top-supporters", json={"top": 5}, headers=fan).status_code == 404   # not the owner
    assert client.post("/me/loops/lsup/invite-top-supporters", json={"top": 5}, headers=riya).json()["invited"] == 1
    assert client.post("/me/loops/lsup/invite-top-supporters", json={"top": 5}, headers=riya).json()["invited"] == 0  # no repeat
    with SessionLocal() as db: assert db.get(M.Loop, "lsup").members == []    # invited, not added
    assert client.post("/loops/lsup/accept-supporter-invite", headers=other).status_code == 404
    assert client.post("/loops/lsup/accept-supporter-invite", headers=fan).json()["members"] == 1
    assert client.post("/loops/lsup/accept-supporter-invite", headers=fan).status_code == 404   # used up


def test_coaching_slots(client, admin, riya):
    from app import models as M
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app"); other = login(client, "u5@demo.vibeloop.app")
    t = M.now_ms() + 2 * 86_400_000
    assert client.post("/me/coaching/slots", json={"startAt": M.now_ms() + 60_000, "minutes": 30, "price": 50000}, headers=riya).status_code == 400
    s = client.post("/me/coaching/slots", json={"startAt": t, "minutes": 30, "price": 50000}, headers=riya).json()
    assert client.post("/me/coaching/slots", json={"startAt": t + 10 * 60_000, "minutes": 30, "price": 50000}, headers=riya).status_code == 409
    assert client.get("/creators/usr_riya/coaching", headers=fan).json()[0]["state"] == "open"
    o = client.post(f"/creators/usr_riya/coaching/{s['id']}/book", json={}, headers=fan).json()
    assert client.post(f"/creators/usr_riya/coaching/{s['id']}/book", json={}, headers=other).status_code == 409   # held
    assert client.get("/creators/usr_riya/coaching", headers=other).json() == []
    pay(o["orderId"])
    mine = client.get("/creators/usr_riya/coaching", headers=riya).json()[0]
    assert mine["state"] == "booked" and mine["bookedBy"] == "u4"
    assert client.get("/me/earn/fans", headers=riya).json()[0]["lifetime"] == 50000


def test_loop_support_and_experiment_jar(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app"); other = login(client, "u5@demo.vibeloop.app")
    with SessionLocal() as db:
        db.add(M.Loop(id="lexp", owner_id="usr_riya", title="New format test", template="Comedy short", size_limit=8, members=[{"id": "u4", "name": "Fan"}])); db.commit()
    j = client.put("/me/tip-jar", json={"title": "Fund this experiment", "goal": 10000, "loopId": "lexp"}, headers=riya).json()
    assert j["loopId"] == "lexp" and j["raised"] == 0
    assert client.put("/me/tip-jar", json={"title": "x", "goal": 1000, "loopId": "l_nope"}, headers=riya).status_code == 404
    assert client.post("/loops/lexp/support", json={"amount": 3000}, headers=other).status_code == 404   # not a member
    pay(client.post("/loops/lexp/support", json={"amount": 3000, "note": "love it"}, headers=fan).json()["orderId"])
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).json()["orderId"])  # general tip: not for the experiment
    got = client.get("/creators/usr_riya/tip-jar", headers=other).json()["jar"]
    assert got["raised"] == 3000 and got["percent"] == 30


def test_collaborator_split_ledger_and_refund(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M, ledger as L
    from tests.test_ledger import money_on, _pay
    money_on(client, admin); switches(client, admin); client.post("/admin/commission/defaults", headers=admin)
    from tests.test_shoptags import _file
    r = client.post("/store/products", headers=riya, json={"title": "Preset pack", "price": 10000, "mediaUrl": _file(), "rightsDeclared": True}); assert r.status_code == 200, r.text; p = r.json()
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/me/store/products/{p['id']}/split", json=[{"userId": "u4", "bps": 9500}], headers=riya).status_code == 422
    assert client.put(f"/me/store/products/{p['id']}/split", json=[{"userId": "usr_riya", "bps": 1000}], headers=riya).status_code == 400
    client.put(f"/me/store/products/{p['id']}/split", json=[{"userId": "u4", "bps": 2500}], headers=riya)
    def sale():
        with SessionLocal() as db:
            o = M.Order(id=M.nid("ord"), user_id="u5", kind="product", ref_id=p["id"], creator_id="usr_riya", amount=10000, provider="razorpay"); db.add(o); db.commit(); return o.id
    first = sale(); _pay(first)   # not accepted yet: creator keeps all
    with SessionLocal() as db: assert db.query(L.LedgerEntry).filter_by(order_id=first, creator_id="u4").count() == 0
    assert client.post(f"/store/products/{p['id']}/split/accept", headers=u4, json={"bps": 2500}).json()["accepted"]
    assert client.get(f"/store/products/{p['id']}/split", headers=riya).json()["creatorKeepsBps"] == 7500
    oid = sale(); _pay(oid)
    with SessionLocal() as db:
        rows = {(e.creator_id, e.kind): e.net for e in db.query(L.LedgerEntry).filter_by(order_id=oid, account="creator")}
    share = sum(rows.values())
    assert rows[("u4", "digital")] == share * 2500 // 10000 and rows[("usr_riya", "digital")] == share - rows[("u4", "digital")]
    r = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 10000}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "rf_split"}, headers=admin)
    with SessionLocal() as db:
        net = {}
        for e in db.query(L.LedgerEntry).filter_by(order_id=oid, account="creator"): net[e.creator_id] = net.get(e.creator_id, 0) + e.net
    assert net == {"usr_riya": 0, "u4": 0}
    run = client.post("/admin/money/reconcile", headers=admin).json()
    assert not [i for i in run["issues"] if i.get("severity") == "error"], run["issues"]


def test_loop_metrics(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    import datetime as dt
    on(client, admin); adult("usr_riya")
    base = client.get("/me/earn/loop-metrics", headers=riya).json()
    with SessionLocal() as db:
        for i, st in enumerate(("released", "released", "archived", "testing")):
            db.add(M.Loop(id=f"lm{i}", owner_id="usr_riya", title="t", template="x", status=st))
        db.commit()
    fan = login(client, "u4@demo.vibeloop.app")
    pay(client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).json()["orderId"])
    client.post("/me/earn/costs", json={"month": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m"), "amount": 3000}, headers=riya)
    r = client.get("/me/earn/loop-metrics", headers=riya).json()
    assert r["loops"]["released"] == base["loops"]["released"] + 2 and r["loops"]["finished"] == base["loops"]["finished"] + 3
    assert r["verifiedRelationships"] >= 1 and r["costPerVerifiedRelationship"] == 3000 // r["verifiedRelationships"]


def test_coaching_needs_an_eligible_coach(client, admin, riya):
    from app import models as M
    from app.db import SessionLocal
    on(client, admin); adult("usr_riya")
    fan = login(client, "u4@demo.vibeloop.app")
    s = client.post("/me/coaching/slots", json={"startAt": M.now_ms() + 3 * 86_400_000, "minutes": 30, "price": 50000}, headers=riya).json()
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    try:
        r = client.post(f"/creators/usr_riya/coaching/{s['id']}/book", json={}, headers=fan)
        assert r.status_code == 409 and "paid bookings" in r.json()["detail"]   # EM-13-115: teens never earn
    finally:
        adult("usr_riya")


def test_off_until_the_switch_and_a_no_is_always_possible(client, admin, riya):
    on(client, admin); fan = login(client, "u4@demo.vibeloop.app")
    from app.db import SessionLocal
    from app import models as M, routes_creator_money as C
    with SessionLocal() as db:
        db.merge(M.Product(id="prd_off", creator_id="usr_riya", title="Zine", price=5000)); C._put(db, "split:usr_riya:prd_off", [{"userId": "u4", "bps": 500, "accepted": False}])
        C._put(db, "credits:usr_riya", {"u4": "Asha"}); db.commit()
    switches(client, admin, False)
    for m, path, j in (("GET", "/me/earn/fans", None), ("GET", "/me/earn/forecast", None), ("GET", "/me/earn/costs?month=2026-01", None), ("DELETE", "/me/earn/costs/1", None), ("PUT", "/me/merch-links", []),
                       ("GET", "/creators/u4/merch", None), ("GET", "/creators/u4/coaching", None), ("GET", "/creators/u4/credits", None), ("GET", "/loops/x/supporter-invite", None)):
        assert client.request(m, path, json=j, headers=riya).status_code == 404, path
    assert client.post("/store/products/prd_off/split/accept", json={"bps": 500}, headers=fan).status_code == 404
    assert client.post("/store/products/prd_off/split/decline", headers=fan).status_code == 200
    assert client.put("/creators/usr_riya/credits/me", json={"name": "B"}, headers=fan).status_code == 404
    assert client.put("/creators/usr_riya/credits/me", json={"show": False}, headers=fan).status_code == 200
    with SessionLocal() as db: assert C._get(db, "credits:usr_riya") == {}


def test_a_cost_can_be_taken_away(client, admin, riya):
    on(client, admin)
    for n in (100, 200): r = client.post("/me/earn/costs", json={"month": "2025-04", "amount": n}, headers=riya).json()
    a, b = r["items"]; assert a["at"] != b["at"] and r["costs"] == 300
    assert client.delete(f"/me/earn/costs/{a['at']}", headers=riya).json()["costs"] == 200
    assert client.delete(f"/me/earn/costs/{a['at']}", headers=riya).status_code == 404


def test_a_paid_session_is_told_and_a_taken_one_stays(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M, routes_creator_money as C
    on(client, admin); adult("usr_riya"); fan = login(client, "u4@demo.vibeloop.app"); t = M.now_ms() + 5 * 86_400_000
    s, spare = (client.post("/me/coaching/slots", json={"startAt": t + i * 86_400_000, "minutes": 30, "price": 50000, "title": "Edit review"}, headers=riya).json()["id"] for i in (0, 1))
    assert client.delete(f"/me/coaching/slots/{spare}", headers=riya).status_code == 200
    o = client.post(f"/creators/usr_riya/coaching/{s}/book", json={}, headers=fan).json()["orderId"]
    assert client.delete(f"/me/coaching/slots/{s}", headers=riya).status_code == 409
    pay(o); pay(o)
    told = lambda w: sum("Edit review" in n.title for n in SessionLocal().query(M.Notice).filter_by(user_id=w))
    assert told("usr_riya") == 1 and told("u4") == 1
    row = next(x for x in client.get("/creators/usr_riya/coaching", headers=fan).json() if x["id"] == s); assert row["mine"] and row["state"] == "booked"
    # paid after the time was taken away: staff are told, nobody gets a "booked"
    late = client.post("/me/coaching/slots", json={"startAt": t + 9 * 86_400_000, "minutes": 30, "price": 50000, "title": "Late one"}, headers=riya).json()["id"]
    o = client.post(f"/creators/usr_riya/coaching/{late}/book", json={}, headers=fan).json()["orderId"]
    with SessionLocal() as db: C._put(db, "slots:usr_riya", []); db.commit()
    pay(o)
    with SessionLocal() as db:
        assert not db.query(M.Notice).filter(M.Notice.title.contains("Late one")).count() and any("no longer theirs" in n.body for n in db.query(M.Notice).filter_by(title="A payment needs checking"))


def test_an_invite_is_seen_and_refused_only_by_who_was_invited(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M, routes_creator_money as C
    on(client, admin); fan, other = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    with SessionLocal() as db: db.add(M.Loop(id="linv", owner_id="usr_riya", title="Cut two", template="x", size_limit=8, members=[])); C._put(db, "loopinv:linv", {"u4": M.now_ms() + 99_999}); db.commit()
    assert client.get("/loops/linv/supporter-invite", headers=other).status_code == 404
    assert client.get("/loops/linv/supporter-invite", headers=fan).json()["title"] == "Cut two"
    assert client.delete("/loops/linv/supporter-invite", headers=fan).status_code == 200
    assert client.get("/loops/linv/supporter-invite", headers=fan).status_code == 404
