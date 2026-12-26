"""Day one of payments, rehearsed on the test database (owner, 26 Dec: "once I on work need all payments"). Everything is switched on the way the owner does it, in admin; no switch is patched.
Our own UPI ID needs one tap, like a payment company; "Stop all payments" holds for it too."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.money_pauses import KINDS
from app import pay_open as PO
from tests.conftest import login
from tests.test_admin_roles import as_role
from tests.test_pay_activate import Links  # noqa: F401

UPI = "company@examplebank"; KEPT = (("config", "base"), *(("money", k) for k in ("goLive", "livePayments", "recheckLive", "modes", "direct", "upis", "settings")), ("connect", "routes"))


@pytest.fixture()
def day(client, admin, monkeypatch):
    """As the live server on that day: the server's own lock is off, everything about money is OFF in the settings."""
    monkeypatch.delenv("NO_PAYMENTS", raising=False)
    for k in ("payments", "money", "subscriptions", "payDirectUpi"): monkeypatch.setitem(BASE["features"], k, False)
    with SessionLocal() as db:
        kept = {k: (dict(r.value) if (r := db.get(M.KV, k)) else None) for k in KEPT}
        for k in KEPT: (r := db.get(M.KV, k)) and db.delete(r)
        db.commit()
    cache.clear(); yield client
    with SessionLocal() as db:
        for k, v in kept.items():
            r = db.get(M.KV, k)
            if v is None: r and db.delete(r)
            elif r: r.value = v
            else: db.add(M.KV(ns=k[0], key=k[1], value=v))
        db.commit()
    cache.clear()


def add_upi(c, admin): r = c.post("/admin/money/upis", headers=admin, json={"upiId": UPI, "payee": "LoopVib"}); assert r.status_code == 200, r.text
def tap(c, who, **k): return c.post("/admin/money/activate", headers=who, json={"gateway": "upi", "ours": True, **k})
def seen(c, h): return c.get("/app-config", headers=h).json()["pay"]
def plan(n):
    with SessionLocal() as db: p = M.Plan(name=n, prices={"IN": 4900}, period="month", active=True); db.add(p); db.commit(); return p.id
def buy(c, h, pid): return c.post("/money/subscribe", headers=h, json={"planId": pid})


def test_our_own_upi_id_is_one_tap(day, admin, riya, monkeypatch):
    c = day; pid = plan("Day one"); assert seen(c, riya)["shown"] == [] and buy(c, riya, pid).status_code in (403, 409)
    assert tap(c, admin).status_code == 409      # no UPI ID yet
    add_upi(c, admin); assert seen(c, riya)["shown"] == []      # an ID alone opens nothing
    assert tap(c, riya).status_code == 403 and tap(c, as_role(c, "finance_admin")).status_code == 403 and tap(c, admin, ours=False).status_code == 409
    monkeypatch.setenv("NO_PAYMENTS", "1"); assert "locked on the server" in tap(c, admin).json()["detail"] and seen(c, riya)["shown"] == []; monkeypatch.delenv("NO_PAYMENTS")
    r = tap(c, admin); assert r.status_code == 200, r.text
    assert r.json()["live"] and r.json()["upi"] == {"set": True, "upiId": UPI, "on": True, "stopped": False, "kinds": len(KINDS), "of": len(KINDS)}
    s = seen(c, riya)
    with SessionLocal() as db: priced = set(KINDS) - PO.hidden(db)
    assert set(s["shown"]) == set(s["own"]) == priced and "subscription" in priced
    o = buy(c, riya, pid); assert o.status_code == 200 and o.json()["direct"]["upiId"] == UPI and o.json()["status"] == "created", o.text


def test_saving_the_fee_does_not_close_payments_again(day, admin, riya):
    """The money settings keep their own copy of the switches. It must not put an old "off" back."""
    c = day; add_upi(c, admin); assert tap(c, admin).status_code == 200 and c.get("/admin/money/settings", headers=admin).json()["money"] is True
    assert c.put("/admin/money/settings", headers=admin, json={"holdDays": 5}).status_code == 200 and buy(c, riya, plan("After the fee")).status_code == 200


def test_stop_all_payments_stops_our_own_upi_id_too(day, admin, riya):
    c = day; add_upi(c, admin); tap(c, admin); a, b = plan("Before"), plan("After"); oid = buy(c, riya, a).json()["orderId"]; fin = as_role(c, "finance_admin")
    assert c.put("/admin/money/live", headers=fin, json={"on": False}).status_code == 200
    assert buy(c, riya, b).status_code == 409 and seen(c, riya)["shown"] == [] and c.get("/admin/money/live", headers=admin).json()["upi"]["stopped"]
    assert c.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "412345678901"}).status_code == 200      # begun and paid before the stop: still taken
    assert c.put("/admin/money/live", headers=fin, json={"on": True}).status_code == 403 and c.put("/admin/money/live", headers=admin, json={"on": True}).status_code == 200
    assert buy(c, riya, b).status_code == 200


def test_the_main_money_switch_closes_our_own_upi_id(day, admin, riya):
    c = day; add_upi(c, admin); tap(c, admin); c.put("/admin/money/settings", headers=admin, json={"money": False})
    assert buy(c, riya, plan("Money off")).status_code == 403 and not c.get("/admin/money/live", headers=admin).json()["live"]


# ---------------------------------------------------------------- every kind, through the address people really use
from sqlalchemy import select  # noqa: E402
from app import sandbox  # noqa: E402
from app.journal import JournalEntry as JE, JournalLine as JL  # noqa: E402
from tests.test_lift import lift  # noqa: E402,F401
from tests.test_shop_drivers import people  # noqa: E402,F401
from tests.test_shop_orders import shop as store  # noqa: E402,F401
from tests.test_shop_banners import arjun, shop as two_stores  # noqa: E402,F401

FAN = "u4@demo.vibeloop.app"
def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:500]); return r.json()
def adults():
    with SessionLocal() as db:
        for u in db.scalars(select(M.User)): u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}
        db.commit()
def bizness(c, admin, h):
    from tests.test_adworks import BIZ
    a = ok(c.post("/business/account", json=BIZ, headers=h)); ok(c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin))
def later(days=2): return M.now_ms() + days * 86_400_000

# before: what staff and sellers have ready. Prices only through the admin addresses. begin: (payer, the answer of the paying address)
def before(kind, c, admin):
    adults()
    if kind == "subscription": ok(c.put("/admin/money/plan-slots/all", headers=admin, json={"name": "All", "price": 9900, "active": True, "features": [], "perks": [], "trialDays": 0}))
    if kind == "service": ok(c.get("/admin/prices", headers=admin))      # the price book is there from the first look at it
    if kind == "gift": ok(c.post("/admin/earn/gifts/defaults", headers=admin))
    if kind == "rji": ok(c.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 9900, "on": True}}))
    if kind == "myday": ok(c.put("/admin/myday/prices", headers=admin, json={"plan": {"on": True, "month": 9900}, "reason": "the price"}))
    if kind == "early": ok(c.put("/admin/early-access/settings", headers=admin, json={"pricePaise": 4900, "maxHours": 24}))
    if kind == "apply_fee": ok(c.put("/admin/leads/settings", headers=admin, json={"billing": {"applyFeeOn": True, "applyFeePaise": 4900}, "reason": "the price"}))
    if kind == "membership": ok(c.put("/admin/earn/settings", headers=admin, json={"memberships": True}))

def approve(c, admin, riya, what): c.post("/me/earn/apply", json={"features": [what]}, headers=riya); ok(c.post("/admin/earn/creators/usr_riya", json={"status": "approved"}, headers=admin))
def b_subscription(c, admin, riya, fan): return fan, ok(c.post("/money/subscribe", headers=fan, json={"planId": next(p["id"] for p in ok(c.get("/admin/money/plan-slots", headers=admin))["plans"] if p["slot"] == "all")}))
def b_gift(c, admin, riya, fan): approve(c, admin, riya, "gifts"); g = ok(c.get("/admin/earn/gifts", headers=admin))[0]["id"]; return fan, ok(c.post("/earn/gifts/send", headers=fan, json={"to": "usr_riya", "giftId": g}))
def b_membership(c, admin, riya, fan): approve(c, admin, riya, "memberships"); t = ok(c.post("/me/earn/tiers", headers=riya, json={"name": "Inner Circle", "price": 9900, "perks": ["Early"]}))["id"]; return fan, ok(c.post("/earn/memberships/join", headers=fan, json={"tierId": t}))
def b_tip(c, admin, riya, fan): return fan, ok(c.post("/money/tips", headers=fan, json={"to": "usr_riya", "amount": 5000}))
def b_product(c, admin, riya, fan):
    with SessionLocal() as db: db.merge(M.Product(id="prd_day", creator_id="usr_riya", title="Guide", kind="digital", price=9900, active=True)); db.commit()
    return fan, ok(c.post("/store/orders", headers=fan, json={"productId": "prd_day"}))
def b_shop(c, admin, riya, fan):
    from tests.test_biz_tools import chat
    bizness(c, admin, riya); cid = chat("u4", "usr_riya"); rid = ok(c.post(f"/conv/{cid}/pay-request", headers=riya, json={"amount": 49900, "note": "2 pots"}))["ref"]["payRequest"]["id"]; return fan, ok(c.post(f"/pay-requests/{rid}/pay", headers=fan))
def b_ad_topup(c, admin, riya, fan): bizness(c, admin, riya); return riya, ok(c.post("/business/wallet/topup", headers=riya, json={"amount": 100000}))
def b_coaching(c, admin, riya, fan): s = ok(c.post("/me/coaching/slots", headers=riya, json={"startAt": later(), "minutes": 30, "price": 50000}))["id"]; return fan, ok(c.post(f"/creators/usr_riya/coaching/{s}/book", headers=fan, json={}))
def b_service(c, admin, riya, fan): q = ok(c.post("/pricing/quote", headers=fan, json={"items": [{"code": "credit_packs.basic_package"}]})); return fan, ok(c.post(f"/pricing/quotes/{q['id']}/confirm", headers=fan, json={}))
def b_ticket(c, admin, riya, fan): i = ok(c.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": M.now_ms() + 3_600_000}))["id"]; ok(c.put(f"/live/{i}/ticket", headers=riya, json={"price": 5000})); return fan, ok(c.post(f"/live/{i}/ticket/buy", headers=fan, json={}))
def b_early(c, admin, riya, fan): p = ok(c.post("/posts", headers=riya, json={"kind": "thought", "text": "first look"}))["id"]; ok(c.put(f"/posts/{p}/early-access", headers=riya, json={"hours": 5})); return fan, ok(c.post(f"/posts/{p}/early-access/buy", headers=fan, json={}))
def b_rji(c, admin, riya, fan): return fan, ok(c.post("/rji/subscribe", headers=fan, json={"tier": "plus", "period": "month"}))
def b_myday(c, admin, riya, fan): return fan, ok(c.post("/myday/subscribe", headers=fan, json={"what": "plan"}))
def b_booking(c, admin, riya, fan):
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); db.commit()
    h = c.get("/me", headers=riya).json()["handle"]; s = ok(c.put("/me/services", headers=riya, json=[{"title": "Mock interview", "durationMin": 60, "pricePaise": 49900}]))["items"][0]["id"]
    m = ok(c.post(f"/users/{h}/services/{s}/book", headers=fan, json={"startsAt": later(1)}))["meetingId"]; ok(c.post(f"/meetings/{m}/respond", headers=riya, json={"response": "accept"})); return fan, ok(c.post(f"/meetings/{m}/pay", headers=fan))
def b_brief(c, admin, riya, fan):
    from tests.test_marketplace import brief
    bizness(c, admin, riya); b = brief(c, riya)["id"]; ok(c.post(f"/briefs/{b}/open", headers=riya)); a = ok(c.post(f"/briefs/{b}/apply", headers=fan, json={"pitch": "I review chai every week for my followers"}))["id"]; ok(c.post(f"/applications/{a}/accept", headers=riya, json={}))
    p = ok(c.post("/posts", headers=fan, json={"kind": "thought", "text": "Loving this chai #ad"}))["id"]; ok(c.post(f"/applications/{a}/deliver", headers=fan, json={"postId": p})); ok(c.post(f"/applications/{a}/verify", headers=riya, json={})); return riya, ok(c.post(f"/applications/{a}/pay", headers=riya, json={}))
def b_apply_fee(c, admin, riya, fan):
    from tests.test_lead_forms import FORM
    f = ok(c.post("/lead-forms", headers=riya, json=FORM))["id"]; code = ok(c.post(f"/lead-forms/{f}/placements", headers=riya, json=[{"kind": "web"}]))[0]["code"]; return fan, ok(c.post(f"/f/{code}/fee", headers=fan, json={}))
def b_shop_wallet(c, admin, riya, fan): return riya, ok(c.post("/shop/wallet/add", headers=riya, json={"side": "store", "amount": 20000, "key": "day-one-wallet"}))
BEGIN = {k[2:]: v for k, v in list(globals().items()) if k.startswith("b_")}

def money_in(c, admin, h, oid, way, net):
    """Our own UPI ID: the button proves nothing; the 12 digits, then a person who saw it in the bank. A gateway: only what the gateway answers."""
    n = f"{abs(hash(oid)) % 10**12:012d}"; state = lambda: ok(c.get(f"/me/orders/{oid}", headers=h))["status"]      # noqa: E731
    if way == "upi":
        assert UPI in ok(c.get(f"/me/orders/{oid}", headers=h))["direct"]["intent"].replace("%40", "@"); ok(c.post(f"/me/orders/{oid}/utr", headers=h, json={"utr": n})); assert state() != "paid"
        ok(c.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "seen in the bank"}))
    else:
        from app.pay_pages import sig
        back = f"/pay/back/{oid}?t={sig(oid)}"; assert "Payment received" not in c.get(back).text and state() != "paid"
        with SessionLocal() as db: net.paid.add(db.get(M.Order, oid).provider_ref)
        assert "Payment received" in c.get(back).text
    return state()

def given(kind, db, o):
    """What was bought is there (True), or gone again after the money went back."""
    from app import special_accounts as SA, live_tickets as T, my_day as MD, rji_plans as RP, routes_store as RS, early_access as EA
    from app.models_earn import Gift, Membership
    u = db.get(M.User, o.user_id)
    return {"subscription": lambda: db.scalar(select(M.Subscription.id).where(M.Subscription.order_id == o.id, M.Subscription.status == "active")), "myday": lambda: MD.plan_of(db, u), "rji": lambda: (s := RP.current(db, u.id)) and s.order_id == o.id,
            "ticket": lambda: T.holds(T.ticket(db, o.ref_id), u.id), "early": lambda: EA.has_paid(db, u.id, o.ref_id), "product": lambda: RS.owns(db, u, db.get(M.Product, o.ref_id)), "gift": lambda: db.scalar(select(Gift.id).where(Gift.order_id == o.id)),
            **{k: lambda: ((r := db.get(M.KV, ("join", u.id))) and r.value.get("state")) == "open" for k in ("join_fee", "join_second")}, "edition_fee": lambda: any(o.id in (v.get("orders") or {}) for v, _ in SA.running(db, u)),
            "membership": lambda: db.scalar(select(Membership.id).where(Membership.creator_id == "usr_riya", Membership.member_id == u.id, Membership.status == "active"))}.get(kind)

def walk(c, admin, h, r, way, net, kind):
    r = r.get("pay") if isinstance(r.get("pay"), dict) else r; oid = r["orderId"]; assert (r["payUrl"] is None) == (way == "upi"), r
    with SessionLocal() as db: o = db.get(M.Order, oid); assert (o.kind, o.provider, o.status) == (kind, "upi_direct" if way == "upi" else "razorpay", "created"); amount = o.amount; g = given(kind, db, o); assert not g or not g()
    assert money_in(c, admin, h, oid, way, net) == "paid"
    with SessionLocal() as db:
        o = db.get(M.Order, oid); g = given(kind, db, o); assert o.status == "paid" and (not g or g()), "paid, and what was bought isn't there"
        books = {a: n for a, n in db.execute(select(JL.account, JL.amount).join(JE, JE.id == JL.entry_id).where(JE.ref == oid, JL.amount > 0))}; assert books.get("bank" if way == "upi" else "gateway_clearing") == amount, books
    d = ok(c.get(f"/me/invoices/{oid}", headers=h)); assert (d["orderId"], d["amount"]) == (oid, amount)      # the bill
    if kind in ("shop_wallet",): return oid      # money kept for the store goes back when the wallet is closed, not as a refund of the payment
    rid = ok(c.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "the rehearsal"}))["id"]; ok(c.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "note": "sent by hand", "providerRef": f"{abs(hash(rid)) % 10**12:012d}"}))
    with SessionLocal() as db: o = db.get(M.Order, oid); g = given(kind, db, o); assert o.status == "refunded" and (kind in ("gift", "join_fee", "join_second") or not g or not g()), "the money went back and what was bought is still there"      # a gift was given; an account stays open, staff decide
    return oid

@pytest.fixture()
def open_day(day, admin, monkeypatch):
    """One tap for a way, with the parts of these kinds ticked. The test payment page of the servers is off: nothing can pass through it."""
    from app import resilience
    from app.providers import razorpay
    resilience.reset(); net = Links(); monkeypatch.setattr(razorpay, "httpx", net); monkeypatch.setattr(sandbox, "enabled", lambda: False); monkeypatch.setattr(sandbox, "base_url", lambda: "https://api.example")
    def go(way, *kinds):
        monkeypatch.setattr(sandbox, "enabled", lambda: False)
        if way == "upi": add_upi(day, admin)
        else: ok(day.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_test_a", "keySecret": "s", "webhookSecret": "w"}}))
        ok(day.post("/admin/money/activate", headers=admin, json={"gateway": "upi" if way == "upi" else "razorpay", "ours": True, "parts": list(kinds)})); return net
    yield go
    with SessionLocal() as db: (r := db.get(M.KV, ("integrations", "razorpay"))) and db.delete(r); db.commit()


@pytest.mark.parametrize("way", ["upi", "gateway"])
@pytest.mark.parametrize("kind", sorted(BEGIN))
def test_a_kind_from_the_price_to_the_refund(day, admin, riya, open_day, monkeypatch, kind, way):
    if kind == "shop_wallet": shop_ready(monkeypatch, "shopWallet")
    c = day
    if kind == "ticket":      # Live's own page of the app is off by itself: the list says it, and it is switched on where it belongs
        assert "Live page" in next(x for x in ok(c.get("/admin/money/live/kinds", headers=admin))["items"] if x["kind"] == kind)["blocked"]; monkeypatch.setitem(BASE["screens"], "Live", True); cache.clear()
    before(kind, c, admin); fan = login(c, FAN); assert seen(c, fan)["shown"] == []
    net = open_day(way, kind); assert kind in seen(c, fan)["shown"] and (kind in seen(c, fan)["own"]) == (way == "upi")
    row = next(x for x in ok(c.get("/admin/money/live/kinds", headers=admin))["items"] if x["kind"] == kind); assert row["open"] and row["missing"] == [] and row["price"] != "missing", row
    h, r = BEGIN[kind](c, admin, riya, fan); walk(c, admin, h, r, way, net, kind)
    ok(c.put("/admin/money/live", headers=admin, json={"on": False})); assert seen(c, fan)["shown"] == []      # one tap: closed again


def test_the_list_says_what_is_missing_and_hides_what_has_no_price(day, admin, riya):
    c = day; add_upi(c, admin); rows = lambda: {x["kind"]: x for x in ok(c.get("/admin/money/live/kinds", headers=admin))["items"]}      # noqa: E731
    assert set(rows()) == set(KINDS) and not any(x["open"] for x in rows().values())
    with SessionLocal() as db:
        for k in (("rji", "plans"), ("money", "early_access"), ("myday", "config")): (r := db.get(M.KV, k)) and db.delete(r)
        db.commit()
    tap(c, admin, parts=["rji", "early", "myday"]); r = rows(); pay = seen(c, riya)["shown"]
    for k in ("rji", "early", "myday"): assert r[k]["price"] == "missing" and r[k]["missing"] == ["Price missing"] and not r[k]["open"] and k not in pay
    ok(c.put("/admin/rji/plans", headers=admin, json={"plus": {"month": 9900, "on": True}})); assert rows()["rji"]["open"] and "rji" in seen(c, riya)["shown"]      # the price alone, at once
    assert tap(c, admin, parts=["nothing"]).status_code == 422


# ---------------------------------------------------------------- the shop, lifts and what an account costs: each needs its own ground first
R = "the price, by the owner"
def desk(c, admin, which, rid, action, /, **v): return ok(c.post(f"/admin/shop/desks/{which}/{rid}", headers=admin, json={"action": action, "reason": R, "values": v}))
def shop_ready(mp, *keys):
    """"Before the shop opens" (GST, the agreement, the officer…) was ticked off: only then may these switches go on, and no tap goes round it."""
    for k in ("shop", *keys): mp.setitem(BASE["features"], k, True)
def rehearse(c, admin, h, open_day, kind, way, begin):
    """The same walk: hidden, one tap, open in the list, pay, confirm, bill, books, money back, one tap: closed."""
    assert seen(c, h)["shown"] == []; net = open_day(way, kind); s = seen(c, h); assert kind in s["shown"] and (kind in s["own"]) == (way == "upi")
    row = next(x for x in ok(c.get("/admin/money/live/kinds", headers=admin))["items"] if x["kind"] == kind); assert row["open"] and row["missing"] == [], row
    walk(c, admin, h, begin(), way, net, kind); ok(c.put("/admin/money/live", headers=admin, json={"on": False})); assert seen(c, h)["shown"] == []
WAYS = pytest.mark.parametrize("way", ["upi", "gateway"])

@WAYS
def test_an_order_from_a_shop(day, admin, store, open_day, monkeypatch, way):
    from tests.test_shop_orders import buy as order, put
    row = lambda: next(x for x in ok(day.get("/admin/money/live/kinds", headers=admin))["items"] if x["kind"] == "shop_order")      # noqa: E731
    assert "GST" in row()["blocked"]; add_upi(day, admin); assert tap(day, admin, parts=["shop_order"]).status_code == 409 and not ok(day.get("/admin/money/live", headers=admin))["live"]
    with SessionLocal() as db: [db.delete(r) for k in ("upis", "direct") if (r := db.get(M.KV, ("money", k)))]; db.commit()
    shop_ready(monkeypatch, "shopUpi"); assert row()["blocked"] is None; ok(put(store, store.dal, 1)); rehearse(day, admin, store.buyer, open_day, "shop_order", way, lambda: order(store, payWay="upi"))

@WAYS
def test_a_shop_plan(day, admin, store, open_day, way):
    pid = desk(day, admin, "plans", "new", "add", side="store", name="Store basic", days=30)["id"]; desk(day, admin, "plans", pid, "change", price=11800); desk(day, admin, "plans", pid, "open")
    def begin():
        it = next(x for x in ok(day.get("/shop/plans", headers=store.seller, params={"side": "store", "storeId": store.sid}))["items"] if x["id"] == pid)
        return ok(day.post(f"/shop/plans/{pid}/take", headers=store.seller, json={"key": f"day-one-plan-{way}", "storeId": store.sid, "pay": "online", "total": it["cost"]["total"]}))
    rehearse(day, admin, store.seller, open_day, "shop_fee", way, begin)

@WAYS
def test_a_banner_in_the_shop(day, admin, riya, two_stores, open_day, way):
    from tests.test_shop_banners import act, body
    url = f"/shop/stores/{two_stores[0]}/banners"; desk(day, admin, "banner-prices", "new", "add", unit="day", amount=10000)
    def begin(): b = ok(day.post(url, json=body(day, riya, f"day-{way}", start=1), headers=riya)); return b if b.get("orderId") else ok(day.post(f"{url}/{b['id']}/pay", headers=riya))
    rehearse(day, admin, riya, open_day, "shop_banner", way, begin)

@WAYS
def test_the_fee_of_a_lift(day, admin, lift, open_day, monkeypatch, way):  # noqa: F811
    from app import lift as F, lift_money as LM
    from tests.test_lift import pick, want, yes
    monkeypatch.setattr(F, "money", lambda: LM); LM.ready(); fee = desk(day, admin, "lift-fees", "new", "add", kind="lift_person", amount=500)
    def begin(): o = want(lift); yes(lift, o); return pick(lift, o)
    try: rehearse(day, admin, lift.u, open_day, "lift_fee", way, begin)
    finally:
        from app.models_shop import ShopFeeRule as FR
        with SessionLocal() as db: r = db.get(FR, fee["id"]); r.until_at = 2; db.commit()

@pytest.fixture()
def words(day, admin, monkeypatch):
    """The legal texts are published and the prices typed in the price book."""
    from app import join_fee as J, legal_versions as LV
    monkeypatch.setattr(LV, "published_version", lambda db, s: 1); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(J, "_first", {"at": 0.0, "ms": None}); J._open.clear()
    with SessionLocal() as db:
        was = db.get(M.KV, ("join", "settings")); was = dict(was.value) if was else None
        for s in J.TEXTS:
            p = db.get(M.Page, s)
            if not p: db.add(M.Page(slug=s, title=s, body="words"))
            elif "[DRAFT" in (p.body or ""): p.body = "words"
        db.merge(M.KV(ns="join", key="settings", value={"places": {"all": True}})); db.commit()
    yield J
    with SessionLocal() as db:
        from app.price_book import PriceItem as PI
        for i in db.scalars(select(PI).where(PI.code.like("join.%"))): i.price, i.active, i.draft = 0, False, None      # as before: nobody typed a price
        r = db.get(M.KV, ("join", "settings"))
        if was is None: db.delete(r)
        else: r.value = was
        db.commit()

def price(c, admin, code, paise):
    """Typed by one person, published by a second one: the rule of the price book since 29 Nov."""
    from tests.test_price_book import second
    kind = {"joining_fee": "join_fee", "another_account": "join_second"}.get(code.split(".")[1], "edition_fee"); why = lambda: next(x for x in ok(c.get("/admin/money/live/kinds", headers=admin))["items"] if x["kind"] == kind)["missing"]      # noqa: E731
    ok(c.put(f"/admin/prices/{code}", headers=admin, json={"price": paise, "active": True})); assert "Price typed. It counts when a second person publishes it" in why(); second(c, c.post("/admin/prices/publish", headers=admin, json={"note": R})); assert not any("rice" in x for x in why())

@WAYS
@pytest.mark.parametrize("kind", ["join_fee", "join_second"])
def test_what_it_costs_to_open_an_account(day, admin, riya, words, open_day, monkeypatch, kind, way):
    from tests.test_join_fee import accept, person
    if kind == "join_second": monkeypatch.setattr(words, "kind_of", lambda db, u: "second")      # the number has a first account already
    price(day, admin, "join.joining_fee" if kind == "join_fee" else "join.another_account", 50_000); net = open_day(way, kind); assert kind in seen(day, riya)["shown"]; uid, h = person(day); accept(uid)
    pay = lambda: ok(day.post("/me/join/pay", headers=h, json={"amount": 50_000}))      # noqa: E731
    a = pay(); assert pay()["orderId"] == a["orderId"]; walk(day, admin, h, a, way, net, kind)      # a second tap is the same payment

@WAYS
def test_an_edition(day, admin, riya, words, open_day, monkeypatch, way):
    from tests.test_special_accounts import WHY, _proved
    monkeypatch.setitem(BASE["features"], "specialAccounts", True); me = day.get("/me", headers=riya).json()["id"]; adults(); _proved(me, True); price(day, admin, "join.creator_edition", 9900); net = open_day(way, "edition_fee")
    was = [{k: v for k, v in x.items() if k != "people"} for x in ok(day.get("/admin/special/levels", headers=admin))["items"] if not x["name"].startswith("Day one")]
    new = {"name": f"Day one {way}", "kinds": ["creator"], "tools": ["priority_support"], "open": True, "fee": "creator", "feeDays": 30, "auto": True, "needs": {"phone": False, "email": False, "papers": False}, "terms": "Be fair"}
    lid = ok(day.put("/admin/special/levels", headers=admin, json={"items": [*was, new], **WHY}))["items"][-1]["id"]; e = ok(day.post("/me/special/ask", headers=riya, json={"level": lid, "kind": "creator", "agree": True}))
    walk(day, admin, riya, ok(day.post(f"/me/special/{e['id']}/pay", headers=riya, json={"amount": 9900})), way, net, "edition_fee"); ok(day.post(f"/me/special/{e['id']}/leave", headers=riya))


# ---------------------------------------------------------------- the server's lock is off and payments are OFF: the state the live server is in before the owner's tap
@pytest.mark.parametrize("kind", sorted(BEGIN))
def test_closed_means_nobody_can_pay(day, admin, riya, monkeypatch, kind):
    """Our UPI ID, a payment company, the price and the part itself are all there. Only the tap is missing: no order is made and nothing is shown."""
    from sqlalchemy import func
    c = day; before(kind, c, admin); add_upi(c, admin); ok(c.put("/admin/integrations", headers=admin, json={"razorpay": {"keyId": "rzp_test_a", "keySecret": "s", "webhookSecret": "w"}}))
    for k in PO.PART.get(kind, ()): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setitem(BASE["screens"], "Live", True); cache.clear()
    def n():
        with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Order))
    fan = login(c, FAN); had = n(); assert seen(c, fan)["shown"] == []
    try:
        with pytest.raises(AssertionError) as e: BEGIN[kind](c, admin, riya, fan)
        assert any(f"({x}, " in str(e.value) for x in (403, 404, 409)), str(e.value)[:300]
        assert n() == had and not ok(c.get("/admin/money/live", headers=admin))["live"]
    finally:
        with SessionLocal() as db: (r := db.get(M.KV, ("integrations", "razorpay"))) and db.delete(r); db.commit()
