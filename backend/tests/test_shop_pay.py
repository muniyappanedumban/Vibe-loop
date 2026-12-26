"""The shop's money, kept: wallets, plans, bills, money back, money to stores. The journal must add up after every step, and nothing is taken that the admin didn't set."""
import pytest
from sqlalchemy import func, select
from app import models as M, models_shop as S, shop_admin as SA, shop_money as MO, shop_pay as SP, shop_base as B, shop_orders as SO, sandbox
from app.config_resolver import BASE
from app.db import SessionLocal
from app.journal import JournalEntry as E, JournalLine as L
from app.kvutil import kv_put
R = "checked for the test"; N = M.nid

@pytest.fixture
def on(monkeypatch, dated):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr("app.feature_center.may", lambda db, u, part=None, *a, **k: BASE["features"].get(part) is True)
    for k in ("shop", "shopWallet", "shopOffers", "shopDrivers", "shopCash"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield monkeypatch
    cache.clear()

@pytest.fixture
def shop(client, riya, on):
    """Riya's store, with one LoopVib delivery fee, one fee on sales and one buyer's fee."""
    with SessionLocal() as db:
        me = client.get("/me", headers=riya).json()["id"]; s = S.ShopStore(owner_id=me, name="Selvi Foods", kind="grocery", state="open", address="1 Car Street", pin="636701", town="Dharmapuri", district="TN:dharmapuri", state_code="TN", services=["standard", "collect"], order_ways=["loopvib"]); db.add(s); db.flush()
        out = {"id": s.id, "owner": me}; db.commit()
    yield out
    with SessionLocal() as db:
        for r in db.scalars(select(S.ShopFeeRule)): r.until_at = 1
        for x in db.scalars(select(S.ShopPlan)): x.active = False
        if x := db.get(M.KV, ("shop", "money")): db.delete(x)
        db.commit()

def bank(db, uid, state="verified"):
    """The person's payout details, as our staff checked them on the Payouts page."""
    from app.payouts import CreatorKyc
    db.merge(CreatorKyc(creator_id=uid, legal_name="Test", pan_enc="x", status=state)); db.flush()

RULES = [{"kind": "sale_fee", "bps": 1000, "gstBps": 1800, "on": True}, {"kind": "delivery", "amount": 4000, "gstBps": 1800, "on": True}, {"kind": "buyer_fee", "amount": 500, "gstBps": 1800, "on": True}, {"kind": "packing", "amount": 1000, "on": True}]
def order(db, shop, pay="upi", service="standard", own=False, offers=(), qty=2) -> tuple:
    """An order as shop_orders.make() keeps it."""
    q = MO.quote([{"store": shop["id"], "service": service, "selfDelivery": own, "items": [{"id": "p1", "name": "Idli batter", "qty": qty, "price": 10000, "gstBps": 500}]}], [{**r, "id": r["kind"], "from": 0} for r in RULES], {}, 1, offers)
    f = q["buyerFee"]; u2 = db.scalar(select(M.User.id).where(M.User.id == "u4")) or shop["owner"]
    o = S.ShopOrder(number=N("LV")[:20], buyer_id=u2, key=N("k"), way="loopvib", total=q["total"], costs=[{"key": "goods", "name": "Products", "amount": q["goods"]}, {"key": "fee", "name": "LoopVib fee", "amount": f["gross"], "tax": f["tax"], "bps": f["bps"]}], pay_way=pay, pay_state="paid" if pay != "cash" else "none", address=B.seal({"name": "Meena", "phone": "1", "text": "2 Temple Road"}), place={"state": "TN", "pin": "636701", "town": "Dharmapuri"}); db.add(o); db.flush()
    p = S.ShopOrderPart(order_id=o.id, store_id=shop["id"], seller_id=shop["owner"], service=service, total=q["parts"][0]["total"], quote=q["parts"][0]); db.add(p); db.flush()
    if pay != "cash":
        x = M.Order(user_id=u2, kind="shop_order", ref_id=o.id, amount=o.total, provider="sandbox", provider_ref="sbx_" + o.id, test_mode=False, status="paid", paid_at=M.now_ms()); db.add(x); db.flush(); o.pay_order_id = x.id
        SP.post(db, "shop_order", [("gateway_clearing", None, o.total), (SP.HELD, None, -o.total)], f"shoporder:{x.id}", x.id)
    return o, p
def step(db, o, p, *to):
    for t in to: frm = p.state; p.state = t; SP.on_move(db, o, p, frm, t)
def books(db, *refs):
    """account -> sum over these entries' refs; every entry adds up."""
    assert not db.execute(select(L.entry_id).group_by(L.entry_id).having(func.sum(L.amount) != 0)).all()
    return {a: int(n) for a, n in db.execute(select(L.account, func.sum(L.amount)).join(E, E.id == L.entry_id).where(E.ref.in_(refs)).group_by(L.account)).all() if n}

def test_a_paid_order_is_held_then_shared_when_it_is_delivered(shop):
    with SessionLocal() as db:
        o, p = order(db, shop); assert o.total == 20000 + 1000 + 4000 + 500
        step(db, o, p, "packed"); ds = SP.papers(db, p); assert [d["who"] for d in ds] == [shop["id"], "loopvib"] and sum(d["total"] for d in ds) == o.total and p.bill_no and all(d["title"] == "Bill" and d["tax"] == 0 for d in ds)      # nobody has a GST number here
        assert "Meena" not in str(db.get(M.KV, (SP.BILL, p.id)).value) and SP._buyer(db, o, ds[0])["buyer"]["name"] == "Meena"
        step(db, o, p, "delivered"); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); assert r.amount == 20000 + 1000 - 2000 and r.state == "waiting"
        b = books(db, o.pay_order_id, p.id, o.id); assert SP.HELD not in b and b["shop_payable"] == -19000 and b["gateway_clearing"] == o.total and -b["revenue_commission"] - b["tax_payable"] == 2000 + 4000 + 500
        step(db, o, p, "delivered"); assert books(db, o.pay_order_id, p.id, o.id) == b; db.rollback()

@pytest.mark.parametrize("pay,service,own", [("upi", "standard", False), ("cash", "standard", False), ("cash", "collect", False), ("cash", "standard", True), ("upi", "collect", False)])
@pytest.mark.parametrize("offer", [None, {"by": "loopvib", "amount": 3000, "freeDelivery": True}, {"by": "store", "bps": 1500, "freeDelivery": True}])
def test_the_books_add_up_for_every_way_with_money_back(shop, pay, service, own, offer):
    with SessionLocal() as db:
        o, p = order(db, shop, pay, service, own, [{"id": "o", "on": True, **offer}] if offer else (), qty=3); step(db, o, p, "packed", "delivered"); q = p.quote
        r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); before = r.amount; at_store = pay == "cash" and (service == "collect" or own); assert (offer and offer["by"] == "loopvib") or (before < 0) == at_store
        a = SP.money_back(db, p.id, {"p1": 1}, "One was spoilt", "problem-1", "u1"); assert SP.money_back(db, p.id, {"p1": 1}, "One was spoilt", "problem-1", "u1") == a and r.sums["times"] == 2
        SP.money_back(db, p.id, None, "The rest too", "problem-2", "u1", extras=True); back = (db.get(M.KV, (SP.BACK, p.id)).value)["refunds"]; assert sum(x["gross"] for x in back) == q["total"] and r.sums["fee"] == 0
        b = books(db, p.id); assert b.get("shop_payable", 0) == -r.sums["toStore"] - (500 if at_store else 0) if at_store else b.get("shop_payable", 0) == -r.amount
        with pytest.raises(Exception, match="went back already"): SP.money_back(db, p.id, None, "Again", "problem-3", "u1")
        ds = SP.papers(db, p); assert sum(d["total"] * (-1 if d["kind"] == "credit" else 1) for d in ds) == 500
        if pay != "cash":
            from app.models_recon import Refund
            rf = list(db.scalars(select(Refund).where(Refund.order_id == o.pay_order_id))); assert sum(x.amount for x in rf) == q["total"] and {x.status for x in rf} == {"requested"}
            from app.routes_recon import finalize
            for x in rf: finalize(db, x, "processed", "bank-1", "test")
            assert o.pay_state == "back_part" and books(db, o.pay_order_id, o.id, p.id, *[x.id for x in rf]).get(SP.HELD, 0) == 0
        db.rollback()

def test_a_refused_order_gives_everything_back_with_our_fee(shop):
    with SessionLocal() as db:
        o, p = order(db, shop); step(db, o, p, "refused"); x = db.get(M.KV, (SP.BACK, p.id)).value["refunds"][0]; assert x["gross"] + x["buyerFee"] == o.total and x["refundId"]
        o, p = order(db, shop, "cash"); step(db, o, p, "refused"); assert not db.get(M.KV, (SP.BACK, p.id)); o, p = order(db, shop, "cash"); step(db, o, p, "packed", "cancelled"); ds = SP.papers(db, p); assert sum(d["total"] * (-1 if d["kind"] == "credit" else 1) for d in ds) == 0; db.rollback()

def test_a_store_is_paid_once_and_owes_after_later_money_back(shop):
    with SessionLocal() as db:
        o, p = order(db, shop); step(db, o, p, "packed", "delivered"); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id))
        with pytest.raises(Exception, match="Nothing is ready"): SP.send(db, shop["id"], "UTR-1", "anu")
        r.state = "ready"; bank(db, shop["owner"], "pending")
        with pytest.raises(Exception, match="isn't checked yet"): SP.send(db, shop["id"], "UTR-1", "anu")      # 27 Dec: no money is written down as sent to an account nobody checked
        assert r.amount == 19000 and r.state == "ready"; bank(db, shop["owner"]); assert SP.send(db, shop["id"], "UTR-1", "anu") == 19000 and r.state == "paid" and r.amount == 0 and "shop_payable" not in books(db, p.id, shop["id"])
        SP.money_back(db, p.id, {"p1": 1}, "Spoilt", "problem-9", "u1"); assert r.state == "ready" and r.amount == -9000
        with pytest.raises(Exception, match="Nothing is ready"): SP.send(db, shop["id"], "UTR-2", "anu")
        db.rollback()

def test_plans_trial_wallet_and_opening_back(client, riya, admin, shop, on):
    on.setattr(sandbox, "enabled", lambda: True)
    def act(desk, rid, action, **v): return client.post(f"/admin/shop/desks/{desk}/{rid}", headers=admin, json={"action": action, "reason": R, "values": v})
    pid = act("plans", "new", "add", side="store", name="Store basic", days=30).json()["id"]; assert act("plans", pid, "open").status_code == 409      # no price yet, and none is made up
    assert act("plans", pid, "change", price=11800).status_code == 200 and act("plans", pid, "open").status_code == 200 and act("fees", "new", "add", kind="checking", amount=5000, gstBps=1800).status_code == 200
    ls = client.get("/shop/plans", headers=riya, params={"side": "store", "storeId": shop["id"]}).json(); it = next(x for x in ls["items"] if x["id"] == pid); assert it["cost"]["total"] == 16800 and it["cost"]["backIfNo"] == 16800
    key = N("take"); w = {"key": key, "storeId": shop["id"], "pay": "wallet"}; assert client.post(f"/shop/plans/{pid}/take", headers=riya, json=w).status_code == 409
    a = client.post("/shop/wallet/add", headers=riya, json={"side": "store", "amount": 20000, "key": N("add")}); assert a.status_code == 200 and a.json()["testMode"], a.text
    t = a.json()["payUrl"].split("t=")[1]; assert client.post(f"/sandbox/pay/{a.json()['orderId']}", params={"t": t}, data={"action": "pay", "outcome": "pay", "t": t}).status_code < 400
    assert client.get("/shop/wallet", headers=riya, params={"side": "store"}).json()["left"] == 20000
    b = client.post(f"/shop/plans/{pid}/take", headers=riya, json={**w, "total": 16800}); assert b.status_code == 200 and b.json()["use"]["state"] == "live", b.text
    assert client.post(f"/shop/plans/{pid}/take", headers=riya, json=w).json()["use"]["id"] == b.json()["use"]["id"] and client.get("/shop/wallet", headers=riya, params={"side": "store"}).json()["left"] == 3200
    with SessionLocal() as db:
        assert SP.opening_back(db, shop["owner"], "store", shop["id"], "staff", "Papers are missing") == 16800 and SP.opening_back(db, shop["owner"], "store", shop["id"], "staff", "Again") == 0; db.commit(); books(db)
        assert -sum(n for a, n in db.execute(select(L.account, L.amount).join(E, E.id == L.entry_id).where(L.account == "shop_wallet", L.party_id == shop["owner"])).all()) == 20000
    r = client.post("/shop/wallet/leave", headers=riya, json={"side": "store"}); assert r.json()["goesBack"] == 20000 and client.post("/shop/wallet/add", headers=riya, json={"side": "store", "amount": 500, "key": N("add")}).status_code == 409
    assert act("wallets", f"store:{shop['owner']}", "sent", ref="UTR-77").status_code == 200 and act("wallets", f"store:{shop['owner']}", "sent", ref="UTR-78").status_code == 409

@pytest.fixture
def plan(client, admin, on):
    """A plan of ₹118 and ₹50 for the check, as staff set them. Nothing is really paid: the test payment page."""
    on.setattr(sandbox, "enabled", lambda: True)
    def act(desk, rid, action, **v): r = client.post(f"/admin/shop/desks/{desk}/{rid}", headers=admin, json={"action": action, "reason": R, "values": v}); assert r.status_code == 200, r.text; return r.json()
    pid = act("plans", "new", "add", side="store", name="Store basic", days=30, price=11800)["id"]; act("plans", pid, "open"); act("fees", "new", "add", kind="checking", amount=5000, gstBps=1800); return pid

def pay(client, a): t = a["payUrl"].split("t=")[1]; assert client.post(f"/sandbox/pay/{a['orderId']}", params={"t": t}, data={"action": "pay", "outcome": "pay", "t": t}).status_code < 400
def left(client, h): return client.get("/shop/wallet", headers=h, params={"side": "store"}).json()["left"]
def state(sid, to):
    with SessionLocal() as db: db.get(S.ShopStore, sid).state = to; db.commit()

def test_a_no_of_our_staff_brings_the_opening_back(client, riya, admin, shop, plan):
    """The plans page promises it: "If we say no, it comes back to you"."""
    sid = shop["id"]; take = lambda way="wallet": client.post(f"/shop/plans/{plan}/take", headers=riya, json={"key": N("take"), "storeId": sid, "pay": way, "total": 16800}); no = lambda: client.post(f"/admin/shop/desks/sellers/{sid}", headers=admin, json={"action": "no", "reason": "The licence can not be read"})
    uses = lambda db: list(db.scalars(select(S.ShopPlanUse).where(S.ShopPlanUse.store_id == sid).order_by(S.ShopPlanUse.from_at)))
    pay(client, client.post("/shop/wallet/add", headers=riya, json={"side": "store", "amount": 20000, "key": N("add")}).json()); had = left(client, riya)
    state(sid, "waiting"); assert take().status_code == 200 and left(client, riya) == had - 16800
    r = no(); assert r.status_code == 200 and r.json()["said"] == "Sent back. ₹168.00 goes back to them", r.text
    assert left(client, riya) == had
    with SessionLocal() as db: assert [u.state for u in uses(db)] == ["stopped"] and db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == shop["owner"], M.Notice.title == "Your money is back")) >= 1; books(db)
    # paid online: it waits on the refunds page, staff send it
    state(sid, "waiting"); a = take("online").json(); pay(client, a); r = no(); assert r.json()["said"].endswith("₹168.00 goes back to them") and left(client, riya) == had
    from app.models_recon import Refund
    with SessionLocal() as db: assert [(x.amount, x.requested_by) for x in db.scalars(select(Refund).where(Refund.order_id == a["orderId"]))] == [(16800, "system:shop")]
    # a yes uses it: a no after a later change gives nothing back
    state(sid, "waiting"); assert take().status_code == 200
    from app.shop_desks import ON_STORE
    with SessionLocal() as db: [f(db, db.get(S.ShopStore, sid), "yes") for f in ON_STORE]; db.commit()
    state(sid, "waiting"); assert no().json()["said"] == "Sent back" and left(client, riya) == had - 16800
    with SessionLocal() as db: assert [u.state for u in uses(db)] == ["stopped", "stopped", "live"]

def test_a_closed_wallet_never_stops_a_no(client, riya, admin, shop, plan):
    sid = shop["id"]
    with SessionLocal() as db:
        u = S.ShopPlanUse(owner_id=shop["owner"], store_id=sid, plan_id=plan, state="live", from_at=M.now_ms(), until_at=M.now_ms() + SP.DAY, key=N("k")); db.add(u); db.flush(); kv_put(db, SP.PAID, u.id, {"lines": [{"kind": "plan", "gross": 11800, "tax": 1800}], "total": 11800, "tax": 1800, "how": "wallet", "backIfNo": 11800}); db.commit()
        ls = SP.wallet(db, shop["owner"], "store")
        if not ls or ls[-1]["kind"] != "leave": SP.put(db, shop["owner"], "store", "add", 100, N("k")); SP.leave(db, shop["owner"], "store", "u"); db.commit()
    state(sid, "waiting"); r = client.post(f"/admin/shop/desks/sellers/{sid}", headers=admin, json={"action": "no", "reason": "The licence can not be read"}); assert r.status_code == 200 and "send ₹118.00 by hand" in r.json()["said"], r.text

def test_a_store_that_needs_a_plan_has_one_before_we_look(client, riya, admin, shop, plan, on):
    sid = shop["id"]; on.setattr("app.shop_needs.look", lambda db, s, kinds=None: {"ok": True, "closed": False, "papers": [], "by": "person"}); send = lambda: client.post(f"/shop/stores/{sid}/send", headers=riya)
    with SessionLocal() as db: s = db.get(S.ShopStore, sid); s.state = "draft"; s.hours = {"mon": [["09:00", "18:00"]]}; kv_put(db, "shop", "money", {"needPlanStore": True}); db.commit()
    r = send(); assert r.status_code == 409 and r.json()["detail"] == "Choose a plan first", r.text
    state(sid, "waiting"); r = client.post(f"/admin/shop/desks/sellers/{sid}", headers=admin, json={"action": "yes", "reason": R}); assert r.status_code == 409 and "The store still has to do this: Choose a plan first" in r.json()["detail"], r.text
    state(sid, "draft"); pay(client, client.post(f"/shop/plans/{plan}/take", headers=riya, json={"key": N("take"), "storeId": sid, "pay": "online"}).json()); r = send(); assert r.status_code == 200 and r.json()["state"] == "waiting", r.text
    assert client.post(f"/admin/shop/desks/sellers/{sid}", headers=admin, json={"action": "yes", "reason": R}).status_code == 200
    with SessionLocal() as db: assert SP.opening_back(db, shop["owner"], "store", sid, "staff", "Later") == 0

def test_a_driver_needs_what_the_admin_set_and_nothing_else(client, admin, shop):
    with SessionLocal() as db:
        assert SP.may_work(db, shop["owner"]) is None; kv_put(db, "shop", "money", {"needWalletDriver": True, "smallestDriver": 5000}); assert SP.may_work(db, shop["owner"]) == "Add ₹50.00 to your wallet first"; db.rollback()
    assert client.put("/admin/shop/desks/plans", headers=admin, json={"reason": R, "values": {"bannerStopBps": 20_000}}).status_code == 422
    assert client.put("/admin/shop/desks/plans", headers=admin, json={"reason": R, "values": {"graceDays": 3, "bannerStopBps": None}}).status_code == 200

def test_a_penalty_is_decided_by_a_person_and_stops_new_orders_only(shop):
    with SessionLocal() as db:
        s = db.get(S.ShopStore, shop["id"]); uid = shop["owner"]; c = {"id": N("scs"), "warnings": [1, 2], "proof": ["x"], "toldAt": M.now_ms(), "answer": "", "decidedBy": "staff", "decidedAt": M.now_ms(), "amount": 1000, "most": 2000, "why": "Late"}
        with pytest.raises(Exception, match="7 days"): SP.penalise(db, uid, "store", c)
        with pytest.raises(Exception, match="not set"): SP.penalise(db, uid, "store", {**c, "answer": "Sorry", "most": None})
        c["answer"] = "Sorry"; had = MO.left(SP.wallet(db, uid, "store")); assert SP.penalise(db, uid, "driver", c) and not SP.penalise(db, uid, "driver", c) and MO.left(SP.wallet(db, uid, "driver")) == -1000 and "owed" in SP.may_work(db, uid) and had >= 0
        assert SP.give_back(db, uid, "driver", f"penalty:{c['id']}", 1000, "right", "The objection was right", "staff") and SP.may_work(db, uid) is None and SP.may_sell(db, s) is None; books(db); db.rollback()

def test_money_comes_after_the_days_and_a_complaint_holds_one_order(shop, on):
    with SessionLocal() as db:
        kv_put(db, "shop", "money", {"settleFor": "kind:grocery=1"}); s = db.get(S.ShopStore, shop["id"]); assert SP.settle_days(db, SP.settings(db), s) == 1 and SP.read_days("store:a=0, kind:food=4") == {"store:a": 0, "kind:food": 4}
        with pytest.raises(Exception, match="write it like"): SP.read_days("food=1")
        a, b = order(db, shop), order(db, shop); rs = []
        for o, p in (a, b): step(db, o, p, "packed", "delivered"); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); r.at -= 2 * SP.DAY; rs.append(r)
        pr = S.ShopProblem(part_id=b[1].id, buyer_id=b[0].buyer_id, what="spoilt", want="money"); db.add(pr); db.flush(); SP.sweep(db); assert [r.state for r in rs] == ["waiting", "waiting"]      # its day hasn't come
        for r in rs: r.sums = {**r.sums, "comes": 1}
        db.flush(); SP.sweep(db); assert [r.state for r in rs] == ["ready", "waiting"]; pr.state = "agreed"; SP.on_problem(db, *b, pr); SP.on_problem(db, *b, pr); db.flush(); SP.sweep(db); assert rs[1].state == "ready" and rs[1].amount == 0 and not bank(db, shop["owner"]) and SP.send(db, shop["id"], N("UTR"), "anu") == 19000
        for r in rs: db.delete(r)
        db.commit()

def test_banner_prices_plans_and_money_back(client, riya, admin, shop):
    from types import SimpleNamespace as NS
    from app import shop_banner_money as BM
    def add(**v): r = client.post("/admin/shop/desks/banner-prices/new", headers=admin, json={"action": "add", "reason": R, "values": v}); assert r.status_code == 200, r.text; return r.json()["id"]
    t = M.now_ms() + SP.DAY
    with SessionLocal() as db:
        s = db.get(S.ShopStore, shop["id"]); q = lambda d=3, unit="day", **k: BM.quote(db, s, slot=k.pop("slot", "home"), from_at=t, until_at=t + d * SP.DAY, unit=unit, area="TN:dharmapuri", **k)  # noqa: E731
        assert q()["price"] is None and q()["why"] == "No price yet"
        add(unit="day", amount=10000, gstBps=1800, gstOnTop=True); add(unit="day", amount=20000, media="video"); add(unit="views", amount=5000); add(unit="day", amount=7000, for_area="TN"); pk = add(unit="pack", amount=50000, name="Basic", days=10)
        db.rollback(); assert q()["total"] == 21000 and q(video=True)["total"] in (21000, 60000) and q(unit="views", count=3000)["total"] == 15000 and q(unit="week")["total"] is None and q(unit="pack", package=pk)["total"] == 50000 and q(unit="dates", d=2)["total"] == 14000
        with pytest.raises(Exception, match="for 10 days"): q(d=11, unit="pack", package=pk)
        pl = S.ShopPlan(side="store", name="Gold", days=60, price=0, active=True, what={"level": "Gold", "bannerDays": 5}); db.add(pl); db.flush(); db.add(S.ShopPlanUse(owner_id=s.owner_id, store_id=s.id, plan_id=pl.id, state="live", from_at=M.now_ms(), until_at=M.now_ms() + 60 * SP.DAY, key=N("k"))); db.flush()
        assert q()["inPlan"] and q()["total"] == 0 and not q(d=6)["inPlan"] and not q(video=True)["inPlan"]
        b = NS(id="b1", store_id=s.id, from_at=t, until_at=t + 3 * SP.DAY, quote=q(), in_plan=False, price=None, pay_state="none", pay_order_id=None); BM.use(db, b); BM.use(db, b); assert b.in_plan and not q()["inPlan"] and q(d=2)["inPlan"]; BM.back(db, b, "Full"); BM.back(db, b, "Full"); assert q()["inPlan"]
        x = M.Order(user_id=s.owner_id, kind="shop_banner", ref_id="b2", amount=21000, provider="sandbox", status="paid", paid_at=1); db.add(x); db.flush(); b = NS(id="b2", store_id=s.id, from_at=t, until_at=t + 3 * SP.DAY, quote={"total": 21000}, in_plan=False, price=21000, pay_state="paid", pay_order_id=x.id)
        assert not BM.may_cancel(db, b) and BM.stopped(db, b, "Stopped") == 0; BM.back(db, b, "Refused by staff"); BM.back(db, b, "Again"); from app.routes_recon import LIVE, refunded_sum; assert refunded_sum(db, x.id, LIVE) == 21000 and b.pay_state == "back_all"; db.rollback()
    assert client.get(f"/shop/stores/{shop['id']}/level", headers=riya).json()["packages"][0]["name"] == "Basic"

def test_offers_wait_for_a_yes_and_codes_are_taken_once(client, riya, admin, shop, monkeypatch):
    c = "T" + N("x")[-8:].replace("_", "0"); url = f"/shop/stores/{shop['id']}/offers"; b = {"name": "Ten off", "code": c, "rule": {"amount": 1000, "scope": {"pin": ["636701"]}}}; x = client.post(url, headers=riya, json=b); assert x.status_code == 200 and x.json()["state"] == "waiting", x.text
    assert client.post(url, headers=riya, json=b).status_code == 409 and client.post(url, headers=riya, json={**b, "code": None, "rule": {"amount": 5, "scope": {"person": "u"}}}).status_code == 422 and client.post(url, headers=riya, json={**b, "code": None, "rule": {}}).status_code == 422
    assert client.post(f"/admin/shop/desks/offers/{x.json()['id']}", headers=admin, json={"action": "yes", "reason": R}).status_code == 200 and client.get(url, headers=riya).json()["items"][0]["state"] == "live"
    monkeypatch.setitem(BASE["features"], "shopOffers", False); assert client.post(url, headers=riya, json={**b, "code": None}).status_code == 404 and client.post(f"{url}/{x.json()['id']}/stop", headers=riya).json()["state"] == "ended"

def test_cash_book_bills_and_reports_as_files(client, riya, admin, shop):
    from tests.test_v6 import u; kiran = u(client, "u4")
    url = f"/shop/stores/{shop['id']}"; import datetime as dt; from app.shop_papers import IST
    day = dt.datetime.now(IST).date().isoformat(); k = N("cash")
    for _ in range(2): assert client.post(f"{url}/cash", headers=riya, json={"kind": "cash_in", "amount": 5000, "key": k}).status_code == 200
    assert client.post(f"{url}/cash", headers=riya, json={"kind": "we_owe", "amount": 900, "key": N("cash")}).status_code == 422 and client.post(f"{url}/cash", headers=riya, json={"kind": "we_owe", "amount": 900, "who": "Milk man", "key": N("cash")}).status_code == 200
    j = client.get(f"{url}/cash", headers=riya, params={"day": day}).json(); assert j["box"] == 5000 and j["weOwe"] == {"Milk man": 900} and client.get(f"{url}/cash", headers=kiran, params={"day": day}).status_code == 404
    with SessionLocal() as db: o, p = order(db, shop, "cash"); step(db, o, p, "packed", "delivered"); SP.money_back(db, p.id, {"p1": 1}, "Spoilt", "pr", "u"); db.commit(); oid, pid, num = o.id, p.id, o.number
    s = client.get(f"{url}/orders/{pid}/bill", headers=riya).json(); assert len(s["papers"]) == 2 and s["papers"][1]["credit"] and client.get(f"{url}/orders/{pid}/bill", headers=riya, params={"format": "pdf"}).content[:4] == b"%PDF" and client.get(f"/shop/orders/{oid}/bill", headers=admin).status_code == 404
    for n in SP.MINE:
        for f in ("json", "csv", "xlsx", "pdf"): r = client.get(f"{url}/reports/{n}", headers=riya, params={"day": day, "format": f}); assert r.status_code == 200, (n, f, r.text[:300])
    t = client.get(f"{url}/reports/store_sales", headers=riya, params={"day": day}).json(); assert t["total"][3:] == ["200.00", "100.00", "100.00"], t
    from app.shop_papers import REPORTS
    for n in REPORTS: r = client.get(f"/admin/shop/reports/{n}", headers=admin, params={"day": day}); assert r.status_code == (404 if n == "cash_book" else 200), (n, r.text[:300])
    for d in ("fees", "driver-fees", "plans", "wallets", "to-stores", "to-drivers", "banner-prices", "collected", "reports", "offers"): r = client.get(f"/admin/shop/desks/{d}", headers=admin); assert r.status_code == 200, (d, r.text[:300])
    assert num in client.get("/admin/shop/desks/collected", headers=admin).text and client.get(f"/admin/shop/desks/to-stores/{shop['id']}", headers=admin).json()["table"]["rows"]

from tests.test_shop_orders import shop as real  # noqa: E402,F401
def test_a_real_order_has_its_bill_for_the_buyer_and_the_store(real, monkeypatch):
    """From the cart to the bill and the money back, through the addresses people use. No store number: no GST on the paper. LoopVib's fee is on LoopVib's own bill."""
    from app import shop_base
    from tests.test_shop_orders import buy, do, ok, photo, put
    x = real
    with SessionLocal() as db: r = S.ShopFeeRule(kind="buyer_fee", rule={"amount": 500, "on": True, "scope": {"store": [x.sid], "way": ["loopvib"]}}, from_at=1, by_id="t"); g = S.ShopFeeRule(kind="buyer_fee", rule={"amount": 500, "on": True, "scope": {}}, from_at=1, by_id="t"); db.add_all([r, g]); db.commit(); ids = [r.id, g.id]
    try:
        for gst in (None, "29ABCDE1234F1Z5"):
            monkeypatch.setattr(shop_base, "gst_no", lambda db, s, n=gst: n); ok(put(x, x.rice, 2)); o = buy(x); p = o["parts"][0]["id"]; url = f"/shop/orders/{o['id']}/bill"; assert o["total"] == 10500 and x.c.get(url, headers=x.buyer).status_code == 404 and not o["parts"][0]["hasBill"]
            do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); b = ok(x.c.get(url, headers=x.buyer)); assert [(d["soldBy"], d["total"]) for d in b["papers"]] == [("Selvi Foods", 10000), (b["papers"][1]["soldBy"], 500)] and b["papers"][0]["gstin"] == gst and b["papers"][0]["title"] == ("Bill of supply" if gst else "Bill")
            mine = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert mine["hasBill"] and x.c.get(url, headers=x.other).status_code == 404 and x.c.get(url, headers=x.buyer, params={"format": "pdf"}).content[:4] == b"%PDF"
            s = ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}/bill", headers=x.seller)); assert len(s["papers"]) == 1 and x.c.get(f"/shop/stores/{x.sid}/orders/{p}/bill", headers=x.other).status_code == 404
            do(x, p, "picked_up"); do(x, p, "delivered", code=mine["doorCode"]); ok(x.c.post(f"/shop/orders/{o['id']}/parts/{p}/problem", headers=x.buyer, json={"what": "damaged", "want": "money", "lineId": mine["lines"][0]["id"]})); pr = do(x, p, "delivered")["problems"][0]
            ok(x.c.post(f"/shop/stores/{x.sid}/orders/{p}/problem/{pr['id']}/answer", headers=x.seller, json={"text": "Sorry", "agree": True})); b = ok(x.c.get(url, headers=x.buyer)); assert [d["total"] for d in b["papers"] if d["credit"]] == [10000]
            with SessionLocal() as db: r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p)); assert r.amount == -500; books(db)      # the store took the cash with our fee in it
    finally:
        with SessionLocal() as db:
            for i in ids: db.get(S.ShopFeeRule, i).until_at = 2
            db.commit()


def test_tax_rates_come_from_the_one_tax_page(client):
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="tax_rules", value={"tcsBps": 50, "tdsBps": 10})); db.commit()
        assert SP.tax_rates(db) == (None, None) and not {"tcsBps", "tdsBps"} & set(SP.SET)      # switch taxRules is OFF: nothing is taken off
        from unittest.mock import patch
        with patch("app.tax_rules.on", lambda _db: True): assert SP.tax_rates(db) == (50, 10)

# ---- safety review of 16 Dec (SAFETY_23): 1, 3, 5, 8 and the two small ones
def _topup(db, uid, side, n, test=False):
    o = M.Order(user_id=uid, kind="shop_wallet", ref_id=uid, amount=n, note=f"{side}:{N('key')}", provider="sandbox", provider_ref=N("sbx"), status="paid", paid_at=M.now_ms(), test_mode=test); db.add(o); db.flush(); SP.on_paid(db, o); return o
def _fresh(db):
    u = M.User(id=N("usr_sw")[:40], handle="@" + N("sw")[:20], name="Wallet", email=N("sw") + "@example.com", password_hash="!"); db.add(u); db.flush(); return u.id
def _act(client, admin, desk, rid, action, **v): return client.post(f"/admin/shop/desks/{desk}/{rid}", headers=admin, json={"action": action, "reason": R, "values": v})

def test_the_desk_says_what_is_written_down(client, admin, shop):
    with SessionLocal() as db:
        ps = []
        for _ in range(2): o, p = order(db, shop); step(db, o, p, "packed", "delivered"); db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)).state = "ready"; ps.append(p.id)
        pr = S.ShopProblem(part_id=ps[0], buyer_id=o.buyer_id, what="damaged", text="broken", want="money", state="open"); db.add(pr); bank(db, shop["owner"]); db.commit()
    v = client.get(f"/admin/shop/desks/to-stores/{shop['id']}", headers=admin).json(); assert [f[2]["paise"] for f in v["facts"] if isinstance(f[2], dict)] == [19000, 19000] and "Waits for a complaint" in {r[5] for r in v["table"]["rows"]}
    row = next(r for r in client.get("/admin/shop/desks/to-stores", headers=admin).json()["rows"] if r["id"] == shop["id"]); assert [c["paise"] for c in row["cells"][3:5]] == [19000, 19000]
    old = _act(client, admin, "to-stores", shop["id"], "sent", ref=N("UTR"), amount=38000); assert old.status_code == 409 and "190.00 now" in old.text
    with SessionLocal() as db:
        kv_put(db, "shop", "sending", {"least": 20000}); db.commit()
    assert _act(client, admin, "to-stores", shop["id"], "sent", ref=N("UTR"), amount=19000).status_code == 409 and not any(a["key"] == "sent" for a in client.get(f"/admin/shop/desks/to-stores/{shop['id']}", headers=admin).json()["actions"])
    with SessionLocal() as db: db.delete(db.get(M.KV, ("shop", "sending"))); db.commit()
    assert _act(client, admin, "to-stores", shop["id"], "sent", ref=N("UTR"), amount=19000).status_code == 200
    with SessionLocal() as db: assert sum(x.sums["sent"] for x in db.scalars(select(S.ShopSettlement).where(S.ShopSettlement.part_id.in_(ps)))) == 19000

def test_a_closed_wallet_goes_back_once(client, admin, on):
    def ask(oid, n): return client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": n, "reason": "asked for it back"})
    with SessionLocal() as db: a, b, c = (_fresh(db) for _ in range(3)); oa, ob, oc = (_topup(db, u, "store", 20000).id for u in (a, b, c)); db.commit()
    with SessionLocal() as db: [SP.leave(db, u, "store", u) for u in (a, b)]; db.commit()
    assert _act(client, admin, "wallets", f"store:{a}", "sent", ref="UTR-A1").status_code == 200 and ask(oa, 20000).status_code == 409 and _act(client, admin, "wallets", f"store:{a}", "sent", ref="UTR-A2").status_code == 409
    r = ask(ob, 5000); assert r.status_code == 200, r.text      # the other way round: only the rest is sent by hand
    v = client.get(f"/admin/shop/desks/wallets/store:{b}", headers=admin).json(); assert ["To send back", "", {"paise": 15000}] in v["facts"] and _act(client, admin, "wallets", f"store:{b}", "sent", ref="UTR-B1", amount=20000).status_code == 409
    assert client.put(f"/admin/money/refunds/{r.json()['id']}", headers=admin, json={"status": "processed", "providerRef": "rf_b"}).status_code == 200
    assert _act(client, admin, "wallets", f"store:{b}", "sent", ref="UTR-B1", amount=15000).status_code == 200
    r = ask(oc, 5000); assert r.status_code == 200
    with SessionLocal() as db:      # counted before closing, and then it fails: the person still gets it
        from app import models_recon as RR
        assert SP.leave(db, c, "store", c) == 15000 and SP.to_send_back(db, c, "store") == 15000; db.get(RR.Refund, r.json()["id"]).status = "failed"; db.flush(); assert SP.to_send_back(db, c, "store") == 20000; db.rollback()
        for u in (a, b): assert not db.scalar(select(func.sum(L.amount)).where(L.account == "shop_wallet", L.party_id == u))      # nothing owed, nothing twice

def test_the_same_press_gives_a_fee_back_once(client, admin, on):
    with SessionLocal() as db: u = _fresh(db); _topup(db, u, "store", 20000); SP.take(db, u, "store", "fee", 5000, 0, "wrongfee", "A fee"); db.commit()
    line = client.get(f"/admin/shop/desks/wallets/store:{u}", headers=admin).json()["actions"][0]["fields"][0]["choices"][0][0]
    for _ in range(2): assert _act(client, admin, "wallets", f"store:{u}", "back", line=line, amount=1000).status_code == 200
    with SessionLocal() as db: assert MO.left(SP.wallet(db, u, "store")) == 16000

def test_the_days_are_kept_in_one_place(client, admin, shop):
    assert not {"settleDays", "driverDays"} & {x["key"] for x in client.get("/admin/shop/desks/plans", headers=admin).json()["settings"]}
    put_ = lambda **v: client.put("/admin/shop/desks/sending", headers=admin, json={"values": v, "reason": R}).status_code  # noqa: E731
    try:
        assert put_(storeDays=9, driverDays=4, newDays=12, goldDays=1, stopOwing=False) == 200
        with SessionLocal() as db:
            v = SP.settings(db); s = db.get(S.ShopStore, shop["id"]); assert (v["settleDays"], v["driverDays"]) == (9, 4) and SP.settle_days(db, v, s) == 12
            s.decided_at = M.now_ms() - 40 * SP.DAY; db.flush(); assert SP.settle_days(db, v, s) == 9
            pl = S.ShopPlan(side="store", name="Gold", days=30, price=0, active=False, what={"level": "Gold"}); db.add(pl); db.flush(); db.add(S.ShopPlanUse(plan_id=pl.id, owner_id=shop["owner"], store_id=s.id, key=N("k"), state="live", from_at=1, until_at=M.now_ms() + SP.DAY)); db.flush(); assert SP.settle_days(db, v, s) == 1
            kv_put(db, "shop", "times", {f"store:{s.id}": {"storeDays": 5}}); assert SP.settle_days(db, v, s) == 5
            u = _fresh(db); SP.put(db, u, "driver", "fee", 700, "owes"); assert SP.may_work(db, u) is None; kv_put(db, "shop", "sending", {"stopOwing": True}); assert "owed" in SP.may_work(db, u); db.rollback()
    finally:
        with SessionLocal() as db: db.delete(db.get(M.KV, ("shop", "sending"))); db.commit()

def test_test_money_stays_a_test_in_the_books(shop):
    with SessionLocal() as db:
        u, w = _fresh(db), _fresh(db); _topup(db, u, "driver", 50000, True); _topup(db, w, "driver", 50000)
        for x in (u, w): k = f"t{x}"[:60]; SP.take(db, x, "driver", "fee", 1000, 0, k, "a fee"); SP.give_back(db, x, "driver", k, 500, "b" + k, "wrong", "staff"); db.flush()
        assert {x: set(db.scalars(select(E.test_mode).where(E.idem.startswith(f"shopwal:driver:{x}:")))) for x in (u, w)} == {u: {True}, w: {False}}
        from app.models_shop_drivers import ShopJob as J
        js = []
        for test in (True, False): o, p = order(db, shop); db.get(M.Order, o.pay_order_id).test_mode = test; j = J(order_ref=p.id, work="stores", store_id=shop["id"], driver_id=u, state="delivered", pay_paise=500, over_at=1); db.add(j); db.flush(); js.append(j.id)
        with pytest.raises(Exception, match="isn't checked yet"): SP.send_driver(db, u, N("UTR"), "anu")
        kv_put(db, "money", "kyc", {"required": False}); assert SP.bank_ok(db, u); kv_put(db, "money", "kyc", {"required": True}); assert not SP.bank_ok(db, u); bank(db, u)      # the one way round that was there: finance, two people
        assert SP.send_driver(db, u, N("UTR"), "anu") == 1000 and [db.scalar(select(E.test_mode).where(E.idem == "shopjob:" + i)) for i in js] == [True, False]; db.rollback()


def test_our_gst_shows_everywhere_or_nowhere(client, admin, shop, on):
    """A fee rule with no rate takes our own one; with our GST off no fee has any. Tax booked for the shop is said beside the GST list, which doesn't hold it."""
    from app import gst; from app.shop_base import fee_rules
    with SessionLocal() as db:
        me = shop["owner"]; a, b = (S.ShopFeeRule(kind=k, rule={"on": True, "amount": 1180, "scope": {}, **r}, from_at=1, by_id="t") for k, r in (("checking", {}), ("opening", {"gstBps": 500}))); db.add_all([a, b]); db.flush(); get = lambda: {r["id"]: r.get("gstBps") for r in fee_rules(db)}      # noqa: E731
        on.setattr(gst, "on", lambda db: False); assert get()[a.id] is None and get()[b.id] is None
        on.setattr(gst, "on", lambda db: True); assert get()[a.id] == (gst.settings(db)["rateBps"] or 0) and get()[b.id] == 500
        was = gst.shop_booked(db, 0, M.now_ms() + 1); SP.put(db, me, "driver", "add", 5000, "order:gst-1"); SP.take(db, me, "driver", "fee", 1180, 180, "gst-fee-1", "A fee"); db.flush(); assert gst.shop_booked(db, 0, M.now_ms() + 1) - was == 180; db.rollback()

def test_a_delivery_person_is_paid_by_the_rule_and_hands_over_the_cash(client, admin, shop, on):
    """The admin's rule is kept on the job when it is packed. Cash from a door is ours: it shows until staff write it down, never more than there is, never twice, and never off the pay."""
    from app import shop_orders as SO; from app.models_shop_drivers import ShopJob as J
    fee = lambda **v: client.post("/admin/shop/desks/driver-fees/new", headers=admin, json={"action": "add", "reason": R, "values": {"kind": "driver_pay", "on": True, **v}})  # noqa: E731
    assert fee(amount=3000, for_person="u4").status_code == 422 and client.post("/admin/shop/desks/fees/new", headers=admin, json={"action": "add", "reason": R, "values": {"kind": "driver_pay", "amount": 1}}).status_code == 422
    with SessionLocal() as db:
        s = db.get(S.ShopStore, shop["id"]); o, p = order(db, shop, "cash"); SO._driver(db, o, p, s, "accepted", "packed"); assert db.scalar(select(J).where(J.order_ref == p.id)).pay_paise is None; db.rollback()      # no rule: not set, never a guess
    assert fee(amount=3000).status_code == 200
    with SessionLocal() as db:
        s = db.get(S.ShopStore, shop["id"]); u = _fresh(db); o, p = order(db, shop, "cash"); SO._driver(db, o, p, s, "accepted", "packed"); j = db.scalar(select(J).where(J.order_ref == p.id)); assert (j.pay_paise, j.cash_paise) == (3000, o.total)
        j.driver_id, j.state, j.cash_taken, j.over_at = u, "delivered", j.cash_paise, 1; step(db, o, p, "packed", "delivered"); b = books(db, p.id, o.id); assert b["receivable"] == o.total == SP.cash_with(db, u)[u]
        bank(db, u); assert SP.send_driver(db, u, N("UTR"), "anu") == 3000 and SP.cash_with(db)[u] == o.total; db.commit(); total = o.total
    cash = lambda n, ref: client.post(f"/admin/shop/desks/to-drivers/{u}", headers=admin, json={"action": "cash", "reason": R, "values": {"amount": n, "ref": ref}}).status_code  # noqa: E731
    ref = N("slip"); assert cash(total + 1, ref) == 409 and cash(0, ref) == 409 and cash(1000, ref) == 200 and cash(1000, ref) == 409
    d = client.get(f"/admin/shop/desks/to-drivers/{u}", headers=admin).json(); assert d["facts"][1][2] == {"paise": total - 1000} and cash(total - 1000, N("slip")) == 200
    with SessionLocal() as db: assert u not in SP.cash_with(db) and books(db, u)["receivable"] == -total; db.execute(__import__("sqlalchemy").delete(J).where(J.driver_id == u)); db.commit()

def _by_driver(db, shop, u, own):
    """A cash order brought to the door by u, through the real steps of the job."""
    from app import shop_drivers as D, shop_orders as SO; from app.models_shop_drivers import ShopDriver, ShopJob as J
    s = db.get(S.ShopStore, shop["id"]); o, p = order(db, shop, "cash"); p.state = "packed"; step(db, o, p, "packed"); db.merge(ShopDriver(user_id=u, state="open", vehicle="two", works=["stores"], allowed=["stores"], pin="636701", km=5, store_id=shop["id"] if own else None, version=1)); db.flush()
    SO._driver(db, o, p, s, "accepted", "packed"); j = db.scalar(select(J).where(J.order_ref == p.id)); j.driver_id = u; D._step(db, j, "taken", "driver"); D._step(db, j, "picked", "driver"); D._step(db, j, "at_door", "driver"); j.cash_taken = j.cash_paise; D._step(db, j, "delivered", "driver"); db.flush(); return o, p, j

def test_the_stores_own_person_gives_the_cash_to_the_store_when_the_admin_says_so(shop, on):
    """Not set: as before, the cash is LoopVib's. Yes: the store has it, is not paid for it again, and owes only our fees."""
    from app import shop_drivers as D; from app.models_recon import Refund  # noqa: F401
    with SessionLocal() as db:
        u = _fresh(db); row = lambda p: db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id))  # noqa: E731
        o, p, j = _by_driver(db, shop, u, True); assert D.cash_to(j) == "loopvib" and SP.cash_with(db, u) == {u: o.total} and row(p).amount > 0
        kv_put(db, "shop", "settings", {"ownDriverCash": 1}); o2, p2, j2 = _by_driver(db, shop, u, True); b = books(db, p2.id, o2.id)
        assert D.cash_to(j2) == "store" and D.job_view(j2, False)["cashTo"] == "store" and SP.cash_with(db, u) == {u: o.total}      # only the first one is ours
        assert row(p2).amount < 0 and b["shop_payable"] == -row(p2).amount and "receivable" not in b and row(p2).sums["tookCash"] == o2.total
        kv_put(db, "shop", "settings", {}); SP.settle(db, o2, p2); assert books(db, p2.id, o2.id) == b      # a later change of the rule changes nothing
        w = _fresh(db); kv_put(db, "shop", "settings", {"ownDriverCash": 1}); o3, p3, j3 = _by_driver(db, shop, w, False); assert D.cash_to(j3) == "loopvib" and SP.cash_with(db, w) == {w: o3.total}; db.rollback()      # LoopVib's person: always ours

@pytest.mark.parametrize("by", ["loopvib", "driver", "store"])
def test_money_back_of_a_cash_order_is_written_down_once(shop, on, by):
    import datetime as dt; from fastapi import HTTPException; from app.shop_papers import IST
    day = dt.datetime.now(IST).date().isoformat(); old = (dt.datetime.now(IST) - dt.timedelta(days=3)).date().isoformat()
    with SessionLocal() as db:
        u = _fresh(db); o, p, j = _by_driver(db, shop, u, False); SP.money_back(db, p.id, {"p1": 1}, "Spoilt", "pr1", "store"); k = {"pid": p.id, "key": "pr1", "n": 10000, "by": by, "how": "cash", "day": day, "ref": ""}; se = lambda: db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)).amount; had = se()  # noqa: E731
        for bad in ({"n": 9999}, {"by": "me"}, {"how": "upi"}, {"day": old}, {"key": "x"}):
            with pytest.raises(HTTPException): SP.may_pay_back(db, **{**k, **bad})
        assert SP.pay_back(db, **k, staff="anu") == 10000 and SP.owed_back(db, p) == []
        with pytest.raises(HTTPException): SP.pay_back(db, **k, staff="anu")
        left = SP.cash_with(db, u)[u]; assert left == o.total - (10000 if by == "driver" else 0) and se() == had + (10000 if by == "store" else 0)
        b = books(db, p.id, o.id, u); assert b["receivable"] == left and b.get("bank", 0) == {"loopvib": -10000, "driver": 0, "store": 0}[by] and b["shop_payable"] == -se(); db.rollback()      # what is still owed by the driver is exactly the cash they have

def test_a_store_that_has_the_cash(client, admin, shop, on):
    """Paid back by the store itself: nothing changes. Paid by LoopVib: the store owes it. And the admin's page does it."""
    import datetime as dt; from app.shop_papers import IST
    day = dt.datetime.now(IST).date().isoformat()
    with SessionLocal() as db:
        out = []
        for _ in range(2): o, p = order(db, shop, "cash", own=True); step(db, o, p, "packed", "delivered"); SP.money_back(db, p.id, {"p1": 1}, "Spoilt", "pr1", "store"); out.append((p.id, db.scalar(select(S.ShopSettlement.amount).where(S.ShopSettlement.part_id == p.id)), o.id))
        db.commit()
    for (pid, had, oid), by, more in zip(out, ("store", "loopvib"), (0, -10000)):
        url = f"/admin/shop/desks/cash-back/{pid}"; v = {"which": "pr1", "amount": 10000, "by": by, "how": "upi", "day": day, "ref": N("UTR")}; go = lambda v: client.post(url, headers=admin, json={"action": "paid", "reason": R, "values": v}).status_code  # noqa: E731,B023
        assert pid in str(client.get("/admin/shop/desks/cash-back", headers=admin).json()["rows"]) and go({**v, "by": "driver"}) == 409 and go(v) == 200 and go(v) == 409
        d = client.get(url, headers=admin).json(); assert not d["actions"] and d["table"]["rows"][0][3] == SP.PAID_BY[by]
        with SessionLocal() as db: assert db.scalar(select(S.ShopSettlement.amount).where(S.ShopSettlement.part_id == pid)) == had + more and books(db, pid, oid)["shop_payable"] == -(had + more)
