"""The joining fee and "payments only where switched on": everything is OFF, old accounts never pay, the server refuses by itself, and one payment opens one account once."""
import ast, glob
import pytest
from app import billing_rules, join_fee as J, legal_versions as LV, models as M, money_limits as ML, money_pauses as MP, price_book as PB
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_makerchecker import finance_staff
F = BASE["features"]
WHY = {"reason": "the owner asked for it"}

@pytest.fixture
def open_(client, admin, monkeypatch):
    """Payments active, the fee on at 500 rupees everywhere, the words published."""
    from app import sandbox
    from tests.test_ledger import money_on
    money_on(client, admin); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("payments", "joinFee"): monkeypatch.setitem(F, k, True)
    monkeypatch.setattr(J, "missing", lambda db: []); monkeypatch.setattr(J, "_first", {"at": 0.0, "ms": None}); J._open.clear()
    with SessionLocal() as db:
        PB.ensure(db); i = db.get(PB.PriceItem, "join.joining_fee"); i.price, i.active = 50_000, True
        for s in J.TEXTS:
            if not db.get(M.Page, s): db.add(M.Page(slug=s, title=s, body="words"))
        db.merge(M.KV(ns="join", key="settings", value={"places": {"all": True}})); db.commit()
    monkeypatch.setattr(LV, "published_version", lambda db, s: 1)

N = [0]
def person(client, birth="1995-05-05", **h):
    """A new account through the real address, then proved."""
    N[0] += 1; n = f"newone{N[0]}"; r = client.post("/auth/register", headers=h, json={"handle": n, "name": "New", "email": f"{n}@example.com", "birthDate": birth}); assert r.status_code == 200, r.text
    J._first["at"] = 0.0
    from app.security import make_access
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.email == f"{n}@example.com").one(); u.verified = True; db.commit(); return u.id, {"Authorization": f"Bearer {make_access(u)}"}

def accept(uid):
    with SessionLocal() as db:
        for s in J.TEXTS: db.merge(M.KV(ns=LV.ACC, key=f"{s}:{uid}", value={"version": 1, "at": 1}))
        db.commit()

def pay(client, uid, h, amount=50_000, done=True):
    accept(uid); r = client.post("/me/join/pay", headers=h, json={"amount": amount}); assert r.status_code == 200, r.text
    if done:
        from app.routes_money import mark_paid
        with SessionLocal() as db: o = db.get(M.Order, r.json()["orderId"]); mark_paid(db, o.id, o.provider); db.commit()
    return r.json()

def yes(client, r):
    assert r.status_code == 202, r.text
    x = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=finance_staff(client), json={}); assert x.json()["status"] == "executed", x.text

# ---------------------------------------------------------------- payments only where switched on
def test_everything_is_off_and_every_kind_is_listed(client, riya):
    assert F["payments"] is False and not any(F[k] for k in ("joinFee", "joinSecond", "joinEditions", "joinCoupons", "cashDelivery", "cashDriver", "cashHelper"))
    p = client.get("/app-config", headers=riya).json()["pay"]; assert p["shown"] == [] == p["cash"] and p["see"] == list(MP.SEE)
    assert set(billing_rules.ITEM_TYPES) == set(MP.KINDS)
    kinds = set()
    for f in glob.glob("app/**/*.py", recursive=True):
        for c in ast.walk(ast.parse(open(f).read())):
            if isinstance(c, ast.Call) and getattr(c.func, "id", getattr(c.func, "attr", "")) in ("create_order", "Order"):
                kinds |= {k.value.value for k in c.keywords if k.arg == "kind" and isinstance(k.value, ast.Constant)}
    from app import lead_billing, lift_money, service_pay
    assert len(kinds) > 10 and kinds | {lead_billing.FEE_KIND, lift_money.KIND, service_pay.KIND} <= set(MP.KINDS)
    from app.routes_my_orders import LABEL
    assert {"join_fee", "join_second", "edition_fee"} <= set(LABEL)

def test_activate_opens_every_kind_and_one_can_be_switched_off(client, admin, riya, open_, monkeypatch):
    shown = lambda: client.get("/app-config", headers=riya).json()["pay"]["shown"]  # noqa: E731
    from app import pay_open
    with SessionLocal() as db: none = pay_open.hidden(db)      # nobody typed a price: people don't see it
    assert set(shown()) == set(MP.KINDS) - none and "join_fee" in shown() and "gift" in none
    tip = lambda: client.post("/money/tips", headers=riya, json={"to": "u4", "amount": 500})  # noqa: E731
    first = tip(); assert first.status_code == 200, first.text
    monkeypatch.setitem(F, "pay_tip", False); assert "tip" not in shown()
    r = client.post("/money/tips", headers=riya, json={"to": "u4", "amount": 700}); assert (r.status_code, r.json()["code"]) == (409, "pay_off")
    from app.routes_money import mark_paid      # what was under way is finished
    with SessionLocal() as db: o = db.get(M.Order, first.json()["orderId"]); mark_paid(db, o.id, o.provider); db.commit(); assert o.status == "paid"
    monkeypatch.setitem(F, "payments", False); assert shown() == []
    assert client.get("/money/plans", headers=riya).json() == [] and client.get("/me/invoices", headers=riya).json()["items"]
    with SessionLocal() as db: assert MP.shown(db, None, "something_new") is False

def test_ways_for_one_kind_and_none_left(client, admin, riya, open_):
    put = lambda **k: client.put("/admin/money/methods", headers=admin, json=k)  # noqa: E731
    assert put(kinds={"tip": ["upi"]}).status_code == 200 and put(kinds={"nosuch": ["upi"]}).status_code == 400 and put(kinds={"tip": ["cash"]}).status_code == 400
    p = client.get("/app-config", headers=riya).json()["pay"]; assert p["ways"] == {"tip": ["upi"]}
    assert put(kinds={"tip": []}).status_code == 200 and "tip" not in client.get("/app-config", headers=riya).json()["pay"]["shown"]
    r = client.post("/money/tips", headers=riya, json={"to": "u4", "amount": 500}); assert r.status_code == 409

def test_cash_needs_its_switch_and_a_highest_amount(client, admin, riya, open_, monkeypatch):
    ok = lambda n: _cash(n)  # noqa: E731
    def _cash(n):
        with SessionLocal() as db: return MP.cash(db, db.get(M.User, "usr_riya"), "delivery", n)
    assert not ok(100); monkeypatch.setitem(F, "cashDelivery", True); assert not ok(100)
    yes(client, client.put("/admin/money/cash/delivery", headers=admin, json={"most": 50_000, **WHY}))
    assert ok(50_000) and not ok(50_001) and client.get("/app-config", headers=riya).json()["pay"]["cash"] == [{"what": "delivery", "most": 50_000}]
    assert client.put("/admin/money/cash/delivery", headers=admin, json={"most": 0, **WHY}).status_code == 200 and not ok(100)
    monkeypatch.setitem(F, "payments", False); assert not ok(100)

def test_hiding_receipts_takes_two_people_and_only_counts_while_payments_are_off(client, admin, riya, open_, monkeypatch):
    r = client.put("/admin/money/see/receipts", headers=admin, json={"visible": False, **WHY}); assert client.get("/app-config", headers=riya).json()["pay"]["see"] == list(MP.SEE)
    yes(client, r); assert client.get("/me/invoices", headers=riya).status_code == 200      # payments are on
    monkeypatch.setitem(F, "payments", False); assert client.get("/me/invoices", headers=riya).status_code == 409 and "receipts" not in client.get("/app-config", headers=riya).json()["pay"]["see"]
    assert client.put("/admin/money/see/receipts", headers=admin, json={"visible": True, **WHY}).status_code == 200 and client.get("/me/invoices", headers=riya).status_code == 200

def test_times_per_kind(client, admin, open_):
    with SessionLocal() as db: was = ML.link_ttl_ms(db)
    assert client.put("/admin/money/pay-times/tip", headers=admin, json={"page": 5, **WHY}).status_code == 422
    yes(client, client.put("/admin/money/pay-times/tip", headers=admin, json={"page": 20, **WHY}))
    yes(client, client.put("/admin/money/pay-times/subscription", headers=admin, json={"notice": 7, "grace": 5, **WHY}))
    from app.routes_subs import sub_settings
    with SessionLocal() as db: assert ML.link_ttl_ms(db, "tip") == 1_200_000 and ML.link_ttl_ms(db, "gift") == was == ML.link_ttl_ms(db) and (sub_settings(db)["renewalNoticeDays"], sub_settings(db)["graceDays"]) == (7, 5)
    ks = client.get("/admin/money/pay-kinds", headers=admin).json(); assert ks["main"] is True and {k["kind"] for k in ks["kinds"]} == set(MP.KINDS) and next(k for k in ks["kinds"] if k["kind"] == "tip")["page"] == 20
    assert client.get("/admin/money/pay-kinds", headers=login(client, "riya@vibeloop.app")).status_code == 403

# ---------------------------------------------------------------- the joining fee
def test_off_nothing_is_asked_or_written(client, riya):
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["state"] == "open" and client.get("/me/join", headers=riya).json()["why"] == "old"
    with SessionLocal() as db: assert db.query(M.KV).filter(M.KV.ns == "join").count() == 0

def test_a_new_account_waits_pays_once_and_is_open(client, admin, riya, open_):
    uid, h = person(client); j = client.get("/me/join", headers=h).json()
    assert (j["state"], j["kind"], j["need"], j["fee"]["amount"]) == ("wait", "join", None, 50_000) and j["refund"] is None
    r = client.get("/notices", headers=h)
    assert r.status_code == 403 and r.json()["code"] == "join_fee" and r.headers["x-error-code"] == "join_fee"
    for p in ("/me", "/me/orders", "/app-config", "/me/join/access"): assert client.get(p, headers=h).status_code == 200, p
    assert client.get("/notices", headers=riya).status_code != 403
    assert client.post("/me/join/pay", headers=h, json={"amount": 50_000}).json()["code"] == "accept_texts"
    accept(uid); assert client.post("/me/join/pay", headers=h, json={"amount": 100}).json()["code"] == "price_changed"
    a = pay(client, uid, h, done=False); assert pay(client, uid, h, done=False)["orderId"] == a["orderId"]      # never a second page
    v = client.get("/me/join", headers=h).json()["pay"]; assert v["status"] == "created" and v["until"] > v["at"] and v["phase"] == "unpaid"
    with SessionLocal() as db: o = db.get(M.Order, a["orderId"]); was = (o.provider, o.pay_url); o.provider, o.pay_url = "upi_direct", None; db.commit()
    v = client.get("/me/join", headers=h).json()["pay"]; assert (v["status"], v["phase"], v["until"], v["payUrl"]) == ("created", "unpaid", None, None)      # our own UPI ID: no page that closes
    with SessionLocal() as db: o = db.get(M.Order, a["orderId"]); o.provider, o.pay_url = was; db.commit()
    from app.routes_money import mark_paid
    for _ in range(2):
        with SessionLocal() as db: o = db.get(M.Order, a["orderId"]); mark_paid(db, o.id, o.provider); db.commit()
    j = client.get("/me/join", headers=h).json(); assert (j["state"], j["why"], j["paid"]["orderId"]) == ("open", "paid", a["orderId"])
    assert client.get("/notices", headers=h).status_code != 403 and client.post("/me/join/pay", headers=h, json={"amount": 50_000}).json()["code"] == "already_open"
    with SessionLocal() as db: at = db.get(M.KV, ("join", uid)).value["openAt"]
    assert at and next(x for x in client.get("/admin/join/people?show=all", headers=admin).json()["items"] if x["id"] == uid)["openAt"] == at      # staff see the day it was opened
    assert [i["orderId"] if "orderId" in i else i["id"] for i in client.get("/me/invoices", headers=h).json()["items"]] == [a["orderId"]]

def test_the_websocket_and_optional_sign_in(client, open_):
    from app.realtime import _auth_claims
    from app.security import signed_in
    uid, h = person(client); assert _auth_claims(h["Authorization"][7:])[2] == 4402
    from app.v2common import PATH
    t = PATH.set("/glow/x")
    try:
        with SessionLocal() as db: assert signed_in(db, h["Authorization"]) is None
    finally: PATH.reset(t)

def test_switch_off_and_on_again_leaves_who_waited_open(client, admin, open_, monkeypatch):
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["state"] == "wait"
    with SessionLocal() as db: J.turned_off(db, "base", {"features": {"joinFee": True}}, {"features": {"joinFee": False}}); db.commit()
    j = client.get("/me/join", headers=h).json(); assert (j["state"], j["why"]) == ("open", "off")      # the switch is on the whole time here: only the moment counts
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["state"] == "wait"
    monkeypatch.setitem(F, "payments", False); assert client.get("/me/join", headers=h).json()["why"] == "off"

def test_nobody_waits_when_nobody_can_pay(client, open_, monkeypatch):
    from app import sandbox
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["state"] == "wait"
    monkeypatch.setattr(sandbox, "SANDBOX_MONEY", False); j = client.get("/me/join", headers=h).json(); assert (j["state"], j["why"]) == ("open", "off")      # no gateway answers
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["why"] == "old"      # and no new account is asked

def test_each_account_follows_its_own_kind(client, open_, monkeypatch):
    uid, h = person(client); monkeypatch.setitem(F, "joinSecond", True); monkeypatch.setitem(F, "joinFee", False)
    assert client.get("/me/join", headers=h).json()["why"] == "off"

def test_minor_and_store_are_free_until_the_admin_says_otherwise(client, admin, open_):
    uid, h = person(client, **{"X-App-Channel": "play"}); assert client.get("/me/join", headers=h).json()["why"] == "store"
    uid, h = person(client)      # somebody under 18 who was let in by a rule of the admin
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()
    assert client.get("/me/join", headers=h).json()["why"] == "minor"
    yes(client, client.put("/admin/join/settings", headers=admin, json={"store": True, "refund": {"days": 7, "percent": 100}, **WHY}))
    uid, h = person(client, **{"X-App-Channel": "play"}); j = client.get("/me/join", headers=h).json(); assert j["state"] == "wait" and j["refund"]["days"] == 7

def test_places(client, admin, open_):
    put = lambda **k: yes(client, client.put("/admin/join/settings", headers=admin, json={**k, **WHY}))  # noqa: E731
    put(places={"all": False}); uid, h = person(client); assert client.get("/me/join", headers=h).json()["why"] == "free"      # nothing chosen: nobody pays
    put(places={"states": ["TN"]}); uid, h = person(client); j = client.get("/me/join", headers=h).json(); assert (j["state"], j["need"], j["placeFields"]) == ("wait", "place", ["state"])
    assert client.put("/me/join/place", headers=h, json={"state": "TN"}).json()["fee"]["amount"] == 50_000 and client.put("/me/join/place", headers=h, json={"state": "KL"}).json()["code"] == "place_set"
    uid, h = person(client); assert client.put("/me/join/place", headers=h, json={"state": "KL"}).json()["why"] == "free"
    put(placeCounts="checked"); uid, h = person(client); assert client.put("/me/join/place", headers=h, json={"state": "KL"}).json()["need"] == "placeCheck"
    ps = client.get("/admin/join/people?show=place", headers=admin).json()["items"]; assert [p["id"] for p in ps] == [uid] and client.get("/admin/join", headers=admin).json()["counts"]["placeCheck"] == 1
    assert client.post(f"/admin/join/people/{uid}/place", headers=admin, json={"ok": True, **WHY}).status_code == 200 and client.get("/me/join", headers=h).json()["why"] == "free"
    assert client.put("/admin/join/settings", headers=admin, json={"places": {"pins": ["12"]}, **WHY}).status_code == 422

def test_prices_person_city_state(client, admin, open_):
    uid, h = person(client); url = "/admin/prices/join.joining_fee/rules"
    from tests.test_price_book import second
    for b in ({"price": 20_000, "states": ["TN"]}, {"price": 10_000, "cities": ["Chennai"]}): second(client, client.post(url, headers=admin, json={**b, "note": "start"}))
    assert client.get("/me/join", headers=h).json()["placeFields"] == ["state", "city"] and client.put("/me/join/place", headers=h, json={"state": "TN"}).json()["code"] == "place_more"
    assert client.put("/me/join/place", headers=h, json={"state": "TN", "city": "chennai"}).json()["fee"]["amount"] == 10_000
    second(client, client.post(url, headers=admin, json={"price": 0, "people": [uid], "note": "a guest"})); assert client.get("/me/join", headers=h).json()["why"] == "free"
    assert client.post("/admin/prices/jobs.individual_job_posting/rules", headers=admin, json={"price": 100, "cities": ["x"], "note": "start"}).status_code == 202

def test_a_refund_leaves_it_open_and_staff_decide(client, admin, open_):
    uid, h = person(client); a = pay(client, uid, h)
    with SessionLocal() as db: J.money_gone(db, db.get(M.Order, a["orderId"])); db.commit()
    assert client.get("/me/join", headers=h).json()["state"] == "open"
    assert [p["id"] for p in client.get("/admin/join/people?show=refunded", headers=admin).json()["items"]] == [uid]
    go = lambda to: client.post(f"/admin/join/people/{uid}", headers=admin, json={"to": to, **WHY})  # noqa: E731
    assert go("wait").status_code == 200 and client.get("/me/join", headers=h).json()["state"] == "wait" and go("open").status_code == 200 and client.get("/me/join", headers=h).json()["why"] == "staff"
    assert client.get("/admin/join", headers=h).status_code == 403

def test_the_switch_needs_the_words(client, admin):
    with SessionLocal() as db:
        for s in J.TEXTS:
            if p := db.get(M.Page, s): p.body = "[DRAFT] words"
        db.commit()
    r = client.put("/admin/config/base", headers=admin, json={"features": {"joinFee": True}}); assert r.status_code == 409 and "Company and legal" in r.text
    assert client.get("/admin/join", headers=admin).json()["missing"]

def test_editions(client, riya, open_, monkeypatch):
    monkeypatch.setitem(F, "joinEditions", True); got = []; monkeypatch.setattr(J, "_PAID", {}); monkeypatch.setattr(J, "_BACK", {})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False}; assert J.quote(db, u, "creator") is None
        i = db.get(PB.PriceItem, "join.creator_edition"); i.price, i.active = 30_000, True; db.commit()
        J.when_paid("creator", lambda db, o: got.append(("paid", o.ref_id)), lambda db, o: got.append(("back", o.ref_id)))
        assert J.quote(db, u, "creator")["amount"] == 30_000; r = J.start(db, u, "creator", "ref1", 30_000)
        from app.routes_money import mark_paid
        o = db.get(M.Order, r["orderId"]); mark_paid(db, o.id, o.provider); db.commit(); J.money_gone(db, o); assert got == [("paid", "ref1"), ("back", "ref1")]

# ---------------------------------------------------------------- the joining fee in the finance pages that were there already (JNF-13, 14, 30, 32)
def test_the_fee_in_the_books_the_list_and_the_reports(client, admin, open_):
    from sqlalchemy import select
    from app import journal as JR
    uid, h = person(client); o = pay(client, uid, h)["orderId"]
    def books():
        with SessionLocal() as db: return {e.idem: (e.id, sorted((l.account, l.amount) for l in db.scalars(select(JR.JournalLine).where(JR.JournalLine.entry_id == e.id)))) for e in db.scalars(select(JR.JournalEntry).where(JR.JournalEntry.ref.in_([o, uid]) | (JR.JournalEntry.idem == f"sale:{o}")))}
    was = books(); assert was[f"sale:{o}"][1] == [("gateway_clearing", 50_000), ("revenue_commission", -50_000)]
    got = client.get("/admin/money/orders?kind=join_fee", headers=admin).json(); assert got["total"] == 1 and got["orders"][0]["id"] == o
    assert client.get("/admin/money/orders-by?kind=join_fee", headers=admin).json()["kind"][0] | {"paidRate": 1} == {"key": "join_fee", "name": "Verification amount", "orders": 1, "paid": 1, "paidRate": 1, "value": 50_000}
    url = "/admin/finance/sales?months=1&includeTest=true&kind="; r = client.get(url + "join_fee", headers=admin).json()
    assert [(x["name"], x["orders"], x["collected"]) for x in r["byKind"]] == [("Verification amount", 1, 50_000)] and [x["state"] for x in r["byState"]] == ["Other"]      # one buyer never shows a state
    assert client.get(url + "membership", headers=admin).json()["byKind"] == []
    for f, start in (("csv", b"\xef\xbb\xbfPart"), ("xlsx", b"PK"), ("pdf", b"%PDF")):
        x = client.get(f"{url}join_fee&format={f}", headers=admin); assert x.status_code == 200 and x.content.startswith(start), f
    assert "Verification amount" in client.get(url + "join_fee&format=csv", headers=admin).text
    r = client.post("/admin/money/refunds", headers=admin, json={"orderId": o, "amount": 20_000, "reason": "asked for a part"}); assert r.status_code in (200, 202), r.text
    if r.status_code == 202: yes(client, r)
    now = books(); assert now[f"sale:{o}"] == was[f"sale:{o}"]      # money back is a new line; the first one stays as it was

def test_a_fee_price_needs_a_second_person(client, admin, open_):
    assert client.put("/admin/prices/join.joining_fee", headers=admin, json={"price": 70_000}).status_code == 200
    r = client.post("/admin/prices/publish", headers=admin, json={"note": "a new joining fee"}); assert r.status_code == 202, r.text
    uid, h = person(client); assert client.get("/me/join", headers=h).json()["fee"]["amount"] == 50_000
    yes(client, r); assert client.get("/me/join", headers=h).json()["fee"]["amount"] == 70_000
