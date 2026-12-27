"""The doors of the money switches (27 Dec): off = closed for a person; on = the main thing happens once; a wrong person is refused.
One table for the pages of money_next.py, one for every kind of payment (pay_*), and cash to a driver."""
import datetime as dt, io, zipfile
import pytest
from app import models as M, money_next as N, money_pauses as MP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.gst import TaxSnapshot as T
from tests.test_v6 import u

F = BASE["features"]
WHY = {"reason": "tried in a test"}
GST = "27AAPFU0939F1ZV"
# switch: the calls behind it (method, path, body), who may use it
ME = {
    "payReminder": [("get", "/me/wallet/unpaid"), ("post", "/me/wallet/unpaid/ord_d_open/later", {})],
    "upiAppMemory": [("get", "/me/wallet/upi-app"), ("put", "/me/wallet/upi-app", {"app": "bhim"})],
    "counterQr": [("get", "/shop/stores/mine/counter-qr?amount=5000")],
    "savedPayees": [("get", "/me/wallet/payees")],
    "trustBadge": [("get", "/me/orders/ord_d_paid/badge")],
    "gstinCheck": [("get", f"/gst/check-gstin?g={GST}")],
    "hsnFinder": [("get", "/gst/codes?q=rice")],
    "supplySplit": [("get", "/gst/split?buyerState=33&amount=11800")],
    "sellerStatement": [("get", "/me/wallet/statement/seller?month=2026-12")],
    "walletGoals": [("get", "/me/wallet/goals"), ("put", "/me/wallet/goals", {"items": []})],
    "familySpends": [("get", "/me/wallet/family"), ("post", "/me/wallet/family/share", {"handle": "rohan.plays"})],
}
STAFF = {
    "hsnFinder": [("put", "/admin/gst/codes", {"codes": [], **WHY})],
    "eInvoicePack": [("get", "/admin/gst/einvoice-pack?month=2026-12")],
    "yearPack": [("get", "/admin/money/year-pack?fy=2026")],
    "taxSchedule": [("get", "/admin/gst/schedule"), ("put", "/admin/gst/schedule", {"items": [], **WHY})],
    "cashForecast": [("get", "/admin/finance/forecast")],
    "budgetActual": [("get", "/admin/finance/budgets?month=2026-12"), ("put", "/admin/finance/budgets", {"budgets": {}, **WHY})],
}
def call(c, h, m, p, b=None): return getattr(c, m)(p, headers=h, **({"json": b} if b is not None else {}))
def ok(r): assert r.status_code == 200, (r.status_code, r.text[:300]); return r.json()
def order(db, i, who, status="paid", **k): db.merge(M.Order(**{"id": i, "user_id": who, "kind": "tip", "ref_id": "rf", "amount": 5000, "currency": "INR", "status": status, "provider": "razorpay", "test_mode": False, "at": M.now_ms(), "note": "", **k}))

@pytest.fixture
def on(monkeypatch): return lambda *ks: [monkeypatch.setitem(F, k, True) for k in ks]

@pytest.fixture
def orders(client):
    with SessionLocal() as db: order(db, "ord_d_open", "usr_riya", "created"); order(db, "ord_d_paid", "usr_riya"); db.commit()


@pytest.mark.parametrize("key", sorted({*ME, *STAFF}))
def test_off_is_closed_for_everybody_and_on_opens_only_its_own(client, riya, admin, orders, key, monkeypatch):
    for k in {*ME, *STAFF}: monkeypatch.setitem(F, k, k != key)      # everything else is on: only its own switch decides
    for h, calls in ((riya, ME.get(key, [])), (admin, STAFF.get(key, []))):
        for x in calls: assert call(client, h, *x).status_code == 404, x
    monkeypatch.setitem(F, key, True)
    for x in STAFF.get(key, []): assert call(client, riya, *x).status_code == 403 and call(client, admin, *x).status_code == 200, x      # a person without the finance right never gets it
    for x in ME.get(key, []): assert call(client, {}, *x).status_code == 401, x


def test_unpaid_orders_and_the_badge_are_the_persons_own(client, riya, orders, on):
    on("payReminder", "trustBadge", "savedPayees"); other = u(client, "u5")
    ids = lambda: [x["id"] for x in ok(client.get("/me/wallet/unpaid", headers=riya))["items"]]      # noqa: E731
    assert "ord_d_open" in ids() and "ord_d_paid" not in ids()
    assert client.post("/me/wallet/unpaid/ord_d_open/later", headers=other).status_code == 404 and "ord_d_open" in ids()
    ok(client.post("/me/wallet/unpaid/ord_d_open/later", headers=riya)); assert "ord_d_open" not in ids()
    assert ok(client.get("/me/orders/ord_d_paid/badge", headers=riya))["badge"] == "gateway" and ok(client.get("/me/orders/ord_d_open/badge", headers=riya))["badge"] is None
    assert client.get("/me/orders/ord_d_paid/badge", headers=other).status_code == 404
    mine = [x for x in ok(client.get("/me/wallet/payees", headers=riya))["items"] if x["ref"] == "rf"]; assert len(mine) == 1 and mine[0]["times"] == 1
    assert not [x for x in ok(client.get("/me/wallet/payees", headers=other))["items"] if x["ref"] == "rf"]


def test_upi_app_and_goals_keep_what_was_chosen_and_refuse_nonsense(client, riya, on):
    on("upiAppMemory", "walletGoals"); other = u(client, "u5")
    ok(client.put("/me/wallet/upi-app", headers=riya, json={"app": "bhim"})); assert ok(client.get("/me/wallet/upi-app", headers=riya))["app"] == "bhim" and ok(client.get("/me/wallet/upi-app", headers=other))["app"] is None
    assert client.put("/me/wallet/upi-app", headers=riya, json={"app": "someone@upi"}).status_code == 422
    g = {"name": "Bicycle", "target": 500000, "saved": 1000}; ok(client.put("/me/wallet/goals", headers=riya, json={"items": [g]}))
    for bad in ("five", -1, 1.5, True, [1]): assert client.put("/me/wallet/goals", headers=riya, json={"items": [{**g, "target": bad}]}).status_code == 422, bad
    assert ok(client.get("/me/wallet/goals", headers=riya))["items"] == [g] and ok(client.get("/me/wallet/goals", headers=other))["items"] == []


def test_the_counter_code_is_only_for_the_owner_of_the_store(client, riya, on, monkeypatch):
    from app import models_shop as S, pay_direct
    on("counterQr"); monkeypatch.setattr(pay_direct, "seller_vpa", lambda db, s: "selvi@upi" if s.owner_id == "usr_riya" else None)
    with SessionLocal() as db: db.merge(S.ShopStore(id="st_door", owner_id="usr_riya", name="Selvi & Co", kind="grocery")); db.commit()
    q = ok(client.get("/shop/stores/st_door/counter-qr?amount=12345", headers=riya)); assert "am=123.45&" in q["upi"] and "pn=Selvi%20%26%20Co&" in q["upi"] and q["amount"] == 12345
    r = client.get("/shop/stores/st_door/counter-qr?amount=12345", headers=u(client, "u5")); assert r.status_code == 404 and "selvi@upi" not in r.text
    assert client.get("/shop/stores/st_door/counter-qr?amount=-5", headers=riya).status_code == 422


def test_family_sees_a_total_only_after_a_yes_and_only_while_it_holds(client, riya, orders, on):
    on("familySpends"); parent = u(client, "u5")
    with SessionLocal() as db: ph, mh = db.get(M.User, "u5").handle, db.get(M.User, "usr_riya").handle
    seen = lambda: [x["handle"] for x in ok(client.get("/me/wallet/family", headers=parent))["items"]]      # noqa: E731
    share = lambda **b: client.post("/me/wallet/family/share", headers=riya, json={"handle": ph.lstrip("@").upper(), **b})      # noqa: E731
    assert seen() == []; ok(share()); ok(share()); assert seen() == [mh]      # twice is once
    x = ok(client.get("/me/wallet/family", headers=parent)); assert set(x["items"][0]) == {"handle", "spent30d"} and x["items"][0]["spent30d"] >= 5000 and x["sharedWith"] == []
    assert ok(client.get("/me/wallet/family", headers=riya))["sharedWith"] == [ph]      # she sees who sees it, to stop it
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u5")); db.commit()
    try: assert seen() == [] and share().status_code == 404; ok(share(on=False))      # blocked: neither seen nor shared, and stopping works
    finally:
        with SessionLocal() as db: db.delete(db.get(M.Edge, ("usr_riya", "block", "u5"))); db.commit()
    assert seen() == [] and ok(client.get("/me/wallet/family", headers=riya))["sharedWith"] == []
    with SessionLocal() as db: db.merge(M.KV(ns=N.NS, key="famshare:u5", value=[f"x{i}" for i in range(N.FAMILY_MOST)])); db.commit()
    assert share().status_code == 409      # a full list says so: before it said "shared" and wasn't
    with SessionLocal() as db: db.delete(db.get(M.KV, (N.NS, "famshare:u5"))); db.commit()


def test_what_a_person_kept_is_in_their_download_and_goes_with_the_account(client):
    from app import erase_extra as E, export_kv as X
    me = "usr_riya"
    with SessionLocal() as db:
        for k, v in {f"goals:{me}": {"items": [{"name": "Bicycle", "target": 5, "saved": 1}]}, f"limit:{me}": {"day": 100, "at": 1}, f"famshare:{me}": ["u2"], "famshare:u5": [me, "u2"], "goals:u5": {"items": []}}.items(): db.merge(M.KV(ns=N.NS, key=k, value=v))
        db.flush(); got = str(X.export(db, me)[0]["moneynext"]); assert "Bicycle" in got and "100" in got and "u2" not in got
        N.erase(db, me); E._kv_by_part(db, ["moneynext"], {me}); db.flush()
        assert "moneynext" in E.BY_PERSON and [db.get(M.KV, (N.NS, k)) for k in (f"goals:{me}", f"limit:{me}", f"famshare:{me}")] == [None] * 3
        assert db.get(M.KV, (N.NS, "famshare:u5")).value == ["u2"] and db.get(M.KV, (N.NS, "goals:u5")); db.rollback()


def test_gst_helpers_answer_right_and_refuse_nonsense(client, riya, admin, on, monkeypatch):
    from app import gst, tax_rules
    on("gstinCheck", "hsnFinder", "supplySplit"); monkeypatch.setattr(tax_rules, "rate_for", lambda db, c: 1800); was = gst.settings; monkeypatch.setattr(gst, "settings", lambda db: {**was(db), "stateCode": "29"})
    assert ok(client.get(f"/gst/check-gstin?g={GST}", headers=riya)) | {"why": ""} == {"ok": True, "why": "", "state": "27"} and ok(client.get(f"/gst/check-gstin?g={GST[:-1]}X", headers=riya))["ok"] is False
    a, b = (ok(client.get(f"/gst/split?buyerState={s}&amount=11800", headers=riya)) for s in ("29", "33"))
    assert (a["taxable"], a["cgst"], a["sgst"]) == (10000, 900, 900) and "igst" not in a and b["igst"] == 1800 and "cgst" not in b
    for s in ("99999", "98", "Atlantis"): assert client.get(f"/gst/split?buyerState={s}&amount=11800", headers=riya).status_code == 422, s
    put = lambda **x: client.put("/admin/gst/codes", headers=admin, json={"codes": [{"code": "1006", "words": "Rice", "rateBps": 500, **x}], **WHY})      # noqa: E731
    ok(put()); assert ok(client.get("/gst/codes?q=ric", headers=riya))["items"] == [{"code": "1006", "words": "Rice", "rateBps": 500}] and ok(client.get("/gst/codes?q=zz", headers=riya))["items"] == []
    for bad in ("five", -1, 4001, 2.5, True): assert put(rateBps=bad).status_code == 422, bad


def test_a_dated_rate_counts_from_its_day_and_only_while_on(client, admin, on, monkeypatch):
    on("taxSchedule"); now = M.now_ms()
    items = [{"category": "service", "rateBps": 500, "from": now - 1000}, {"category": "service", "rateBps": 1200, "from": now + N.DAY}]
    ok(client.put("/admin/gst/schedule", headers=admin, json={"items": items, **WHY})); assert client.put("/admin/gst/schedule", headers=admin, json={"items": [{**items[0], "rateBps": 9000}], **WHY}).status_code == 422
    with SessionLocal() as db:
        assert N.scheduled_rate(db, "service") == 500 and N.scheduled_rate(db, "tip") is None
    monkeypatch.setitem(F, "taxSchedule", False)
    with SessionLocal() as db: assert N.scheduled_rate(db, "service") is None; db.delete(db.get(M.KV, (N.NS, "taxsched"))); db.commit()


def test_finance_pages_count_live_money_once(client, riya, admin, on):
    on("eInvoicePack", "yearPack", "cashForecast", "budgetActual", "sellerStatement")
    month = "2031-05"; at = int(dt.datetime(2031, 5, 10, tzinfo=dt.timezone.utc).timestamp() * 1000); base = dict(source="subscription", party_id="usr_riya", place_of_supply="33", gross=11800, taxable=10000, rate_bps=1800, igst=1800, at=at)
    with SessionLocal() as db:
        for i, x in {"live": dict(buyer_gstin=GST), "person": {}, "test": dict(buyer_gstin=GST, test_mode=True), "back": dict(gross=-1800, taxable=-1525, igst=-275)}.items(): db.merge(T(id=f"tx_d_{i}", ref=f"door:{i}", **{**base, **x}))
        db.merge(M.Payout(id="po_door", creator_id="usr_riya", amount_paise=7000, status="paid", token_id="t", at=at)); db.commit()
    p = ok(client.get(f"/admin/gst/einvoice-pack?month={month}", headers=admin)); assert p["count"] == 1 and p["items"][0]["ValDtls"]["TotInvVal"] == 118 and p["items"][0]["BuyerDtls"]["Gstin"] == GST      # a company's, live, once
    s = ok(client.get(f"/me/wallet/statement/seller?month={month}", headers=riya)); assert (s["sales"], s["refunds"], s["paidOut"]) == (23600, 1800, 7000), s      # a test sale is no sale
    assert ok(client.get(f"/me/wallet/statement/seller?month={month}", headers=u(client, "u5"))) == {"month": month, "sales": 0, "refunds": 0, "paidOut": 0}
    r = client.get("/admin/money/year-pack?fy=2031", headers=admin); z = zipfile.ZipFile(io.BytesIO(r.content)); assert "Not made" not in z.read("README.txt").decode() and len(z.namelist()) > 1
    a = ok(client.get("/admin/finance/forecast", headers=admin))
    with SessionLocal() as db: db.merge(M.Payout(id="po_door2", creator_id="usr_riya", amount_paise=900, status="approved", token_id="t", at=at)); db.commit()
    b = ok(client.get("/admin/finance/forecast", headers=admin)); assert b["goingOut"] - a["goingOut"] == 900 == a["after"] - b["after"]
    ok(client.put("/admin/finance/budgets", headers=admin, json={"budgets": {"gateway_fees": 5000}, **WHY})); assert ok(client.get(f"/admin/finance/budgets?month={month}", headers=admin))["items"] == [{"account": "gateway_fees", "budget": 5000, "actual": 0, "over90": False}]
    assert client.put("/admin/finance/budgets", headers=admin, json={"budgets": {"gateway_fees": -1}, **WHY}).status_code == 422


@pytest.mark.parametrize("kind", MP.KINDS)
def test_each_kind_of_payment_has_its_own_door(client, kind, monkeypatch):
    """pay_subscription, pay_membership, pay_product, pay_shop, pay_tip, pay_gift, pay_ad_topup, pay_coaching, pay_service, pay_ticket, pay_shop_order, pay_shop_fee, pay_shop_wallet, pay_shop_banner,
    pay_lift_fee, pay_booking, pay_brief, pay_rji, pay_myday, pay_early, pay_apply_fee, pay_join_fee, pay_join_second, pay_edition_fee"""
    from app import first_release, pay_methods as PM, routes_money as RM, sandbox
    from app.pay_orders import PayError
    monkeypatch.setattr(PM, "ways", lambda db, k=None: ["upi"]); monkeypatch.setattr(first_release, "payments_closed", lambda: None); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in (MP.MAIN, *(f"pay_{k}" for k in MP.KINDS)): monkeypatch.setitem(F, k, True)
    def begin():
        with SessionLocal() as db:
            n = db.query(M.Order).count(); why = None
            try: RM.create_order(db, db.get(M.User, "usr_riya"), kind=kind, ref_id=f"door_{kind}", creator_id=None, amount=100, currency="INR", provider="razorpay", description="x")
            except PayError as e: why = e.code
            db.rollback(); return why, db.query(M.Order).count() - n
    def shown():
        with SessionLocal() as db: return MP.shown(db, db.get(M.User, "usr_riya"), kind), kind in MP.public(db, db.get(M.User, "usr_riya"))["shown"]
    monkeypatch.setitem(F, f"pay_{kind}", False); assert shown() == (False, False) and begin() == ("pay_off", 0)      # closed and not in the app's list; nothing is written
    with SessionLocal() as db: assert all(MP.shown(db, None, k) for k in MP.KINDS if k != kind)      # the others stay
    monkeypatch.setitem(F, f"pay_{kind}", True); monkeypatch.setitem(F, MP.MAIN, False); assert shown() == (False, False) and begin() == ("pay_off", 0)      # the main switch closes all
    monkeypatch.setitem(F, MP.MAIN, True); assert shown()[0] is True and begin() == (None, 1)      # open: one order, in the practice mode that reaches no payment company


def test_cash_to_a_driver_needs_its_switch_and_an_amount(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); most = {"driver": 0}; monkeypatch.setattr(MP, "cash_most", lambda db: {**{k: 0 for k in MP.CASH}, **most})
    def may(n=100):
        with SessionLocal() as db: return MP.cash(db, db.get(M.User, "usr_riya"), "driver", n)
    monkeypatch.setitem(F, "payments", True); monkeypatch.setitem(F, "cashDriver", False); most["driver"] = 500; assert not may()
    monkeypatch.setitem(F, "cashDriver", True); assert may() and may(500) and not may(501)
    most["driver"] = 0; assert not may(); most["driver"] = 500; monkeypatch.setitem(F, "payments", False); assert not may()
