"""RAJI "why is this closed for me?" and the staff's morning note (raji_why.py). Both OFF until switched on; both only read."""
import pytest
from app import models as M, raji_why as W
from app.config_resolver import BASE
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def on(monkeypatch):
    def go(**k):
        for n, v in k.items(): monkeypatch.setitem(BASE["features"], n, v)
    return go

def _why(client, h, **b): return client.post("/raji/why", headers=h, json=b)

def test_both_are_off(client, riya, admin):
    assert BASE["features"]["rajiWhy"] is False and BASE["features"]["rajiMorning"] is False
    assert _why(client, riya, text="why is party closed").status_code == 404 and client.get("/admin/rji/morning", headers=admin).status_code == 404

def test_the_question_is_understood():
    for q in ("Why is the live map closed?", "why can't I use live map", "What do I need for the live map?", "How do I unlock live map"): assert W.WHY.search(q) and W.find(q), q
    for q in ("remind me at 8", "live map please", "what is the weather"): assert not W.WHY.search(q), q
    assert W.find("why is it closed") is None and W.find("why is my zzz closed") is None

def test_the_reason_is_the_real_one(client, riya, on):
    on(rajiWhy=True, liveMap=False); assert _why(client, riya, text="why is the xyzzy closed?").json()["why"] == "which"
    assert _why(client, riya, feature="rajiMorning").json()["why"] == "switch_off" and _why(client, riya, feature="no_such_part").json()["why"] == "which"
    r = _why(client, riya, feature="uhd_download").json(); assert r["why"] == "plan" and r["open"] == "Subscription" and "₹" not in r["say"]
    assert _why(client, riya, feature="rajiWhy").json()["why"] == "open"

def test_a_switch_without_halves_is_read_as_it_is(client, riya, on):
    from app.access import access
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"]); assert access(db, u, "rajiWhy")["why"] == "switch_off"
    on(rajiWhy=True)
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"]); assert access(db, u, "rajiWhy")["allowed"] and access(db, u, "rajiWhy", "hush")["allowed"]

def test_a_closed_part_says_who_to_ask_and_never_the_staffs_words(client, riya, admin, on):
    on(rajiWhy=True, access_v2=True); uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        from app.access import AccessGrant
        db.add(AccessGrant(id="ag_why", subject="user", subject_id=uid, feature="rajiWhy", model="denied", start_at=1, reason="secret staff words", by_admin="@boss")); db.commit()
    r = _why(client, riya, feature="rajiWhy").json(); assert r["why"] == "denied" and "secret" not in str(r) and "boss" not in str(r) and r["open"] == "ContactSupport"
    with SessionLocal() as db: db.delete(db.get(AccessGrant, "ag_why")); db.commit()

def test_the_chat_gives_the_same_answer(client, riya, on):
    on(rajiWhy=True)
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"]); assert W.why_answer(db, u, "why is 4k download closed for me?")["why"] == "plan" and W.why_answer(db, u, "why is the sky blue") is None and W.why_answer(db, u, "why is my account closed?")["why"] == "which"
        u.suspended = True; assert W.why_answer(db, u, "why is my account closed?")["why"] == "stopped"; db.rollback()

def test_the_morning_note_adds_up_and_names_nobody(client, riya, admin, on):
    on(rji=True, rjiAdmin=True, rajiMorning=True); uid = client.get("/me", headers=riya).json()["id"]; assert client.get("/admin/rji/morning", headers=riya).status_code in (401, 403)
    from app import finance_close as F
    with SessionLocal() as db:
        now = M.now_ms(); before = {x["id"]: x for x in W.note(db, now)["lines"]}; s, _ = F._span(W.note(db, now)["day"]); o = dict(user_id=uid, kind="subscription", ref_id="p", provider="razorpay", test_mode=False, at=s + 1000)
        db.add(M.Order(id="o_w1", amount=49900, status="paid", paid_at=s + 2000, **o)); db.add(M.Order(id="o_w2", amount=100, status="failed", **o)); db.add(M.Order(id="o_w3", amount=100, status="unknown", **o))
        db.add(M.Order(id="o_w4", amount=77700, status="paid", paid_at=s + 2000, **{**o, "test_mode": True})); db.flush()
        n = W.note(db, now); x = {l["id"]: l for l in n["lines"]}; num = lambda d, i: d["from"][i]["n"]
        got = lambda d: next((f["paise"] for f in d["in"]["from"] if f["what"] == "subscription"), 0); assert got(x) - got(before) == 49900      # the test payment isn't money
        assert num(x["failed"], 0) - num(before["failed"], 0) == 3 and num(x["failed"], 1) - num(before["failed"], 1) == 1 and num(x["waiting"], 0) - num(before["waiting"], 0) == 1
        assert uid not in str(n) and "o_w1" not in str(n) and all(l["from"] for l in n["lines"] if l["id"] in ("in", "failed", "waiting", "ending", "checks")) and "UPI reference" in x["checks"]["say"]; db.rollback()
    assert [l["id"] for l in client.get("/admin/rji/morning", headers=admin).json()["lines"] if l["id"] != "joining"] == ["in", "failed", "waiting", "odd", "ending", "checks"]

def test_an_account_that_waits_is_told_the_facts_only(client, riya, on, monkeypatch):
    on(rajiWhy=True); say = lambda **j: (monkeypatch.setattr(W, "_join", lambda db, u: {"state": "wait", "amount": 12345, "need": None, "payment": None, **j}), _why(client, riya, feature="uhd_download").json())[1]
    r = say(); assert r["why"] == "join_fee" and "₹123.45" in r["say"] and r["open"] == "JoinFee"
    assert "don't pay again" in say(payment="checking")["say"] and say(payment="failed")["why"] == "join_failed" and say(need="birthDate")["why"] == "join_birth" and say(amount=None)["say"].count("₹") == 0
    assert say(state="open")["why"] == "plan"      # an open account: the part's own reason

def test_no_plan_is_named_while_paying_is_off(client, riya, on, monkeypatch):
    from app import raji_paywords as P
    on(rajiWhy=True); monkeypatch.setattr(P, "shown", lambda db, u, k: False); r = _why(client, riya, feature="uhd_download").json(); assert r == {"kind": "part", "say": P.CLOSED, "why": "not_open", "open": None}

# ---- help with a payment (Z6)
def _orders(db, uid, *rows):
    for i, (st, k) in enumerate(rows): db.add(M.Order(**{**dict(id=f"ord_pz{i}", user_id=uid, kind="product", ref_id="p1", provider="razorpay", test_mode=False, amount=49900, status=st, at=M.now_ms() - i * 1000, paid_at=M.now_ms() if st == "paid" else None), **k}))
    db.flush()

@pytest.mark.parametrize("q,rows,why", [
    ("where is my payment?", [("paid", {})], "paid"), ("I have a screenshot that my payment went through, is my payment done?", [("unknown", {})], "waiting"), ("did my last payment go through", [("failed", {})], "failed"),
    ("why can't I pay again?", [("failed", {}), ("unknown", {})], "waiting"), ("I was charged twice", [("paid", {}), ("paid", {})], "double"), ("I was charged twice", [("paid", {}), ("paid", {"ref_id": "p2"})], "double_none"),
    ("money deducted two times", [("paid", {}), ("unknown", {})], "double_waiting"), ("where is my refund", [("paid", {})], "no_refund"), ("what is my payment status", [], "no_payment")])
def test_the_answer_is_what_the_server_recorded(client, riya, on, q, rows, why):
    on(rajiWhy=True)
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"])
        for o in db.query(M.Order).filter(M.Order.user_id == u.id): o.status = "voided"      # what the demo person bought before; rolled back below
        db.flush(); _orders(db, u.id, *rows); before = db.query(M.Order).count(); tickets = db.query(M.Ticket).count()
        r = W.pay_answer(db, u, q); assert r and r["why"] == why, r
        if why in ("paid", "waiting", "failed"):      # RAJI says the payment page's own words, and calls nothing a success that isn't paid
            from app import pay_words as P
            o = db.get(M.Order, r["params"]["orderId"]); assert P.of(db, o)["say"] in r["say"] and ("success" in r["say"].lower()) == (why == "paid"), r
        assert not db.new and db.query(M.Order).count() == before and db.query(M.Ticket).count() == tickets and "razorpay" not in str(r).lower(); db.rollback()

def test_a_secret_is_refused_and_not_repeated(client, riya, on):
    on(rajiWhy=True)
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"])
        for q in ("my cvv is 123, pay it", "UPI PIN 4321", "card 4111 1111 1111 1111"): r = W.pay_answer(db, u, q); assert r["why"] == "secret" and not any(x in r["say"] for x in ("123", "4321", "4111")), q
        for q in ("my pin code is 600001", "why is the sky blue", "pay 500 to Meena"): assert W.pay_answer(db, u, q) is None, q

def test_both_chats_answer_it_and_stay_quiet_when_off(client, riya, on):
    from app.rji_ai import ENGINES
    on(rajiWhy=True, rji=True, raji01=True, **{k: True for k in ENGINES}); q = "why is 4k download closed for me?"
    a = client.post("/raji/ask", headers=riya, json={"text": q, "rulesOnly": True}).json(); assert a["why"] == "plan" and a["kind"] == "part"
    c = client.post("/rji/chat", headers=riya, json={"text": q}); assert c.status_code == 200 and c.json()["reply"]["intent"] == "why" and a["say"] in c.json()["reply"]["text"], c.text
    on(rajiWhy=False); assert client.post("/raji/ask", headers=riya, json={"text": q, "rulesOnly": True}).json().get("why") is None

# ---- with the joining fee, hidden payments and bills really there (no stand-ins); left out where one of them isn't joined yet
def test_together_with_the_other_parts(client, riya, admin, on):
    J = pytest.importorskip("app.join_fee"); T = pytest.importorskip("app.transactions")
    from app import raji_bills as B, raji_paywords as P
    assert P.part("join_fee", "facts") is J.facts and P.part("join_fee", "totals") is J.totals
    on(rji=True, rajiWhy=True, rajiBills=True, money=True, transactions=True, payments=False, rjiAdmin=True, rajiMorning=True)
    r = _why(client, riya, feature="uhd_download").json(); assert r["why"] == "not_open" and r["open"] is None and "plan" not in r["say"].lower()      # payments are hidden: no plan is named
    on(payments=True)
    with SessionLocal() as db:
        u = db.get(M.User, client.get("/me", headers=riya).json()["id"]); assert J.facts(db, u)["state"] == "open" and W.account(db, u) is None      # an old account never pays
        _orders(db, u.id, ("paid", {})); assert any(x for x in T.mine(db, u, None, 50)); b = B.bill_answer(db, u, "show my bills"); assert b and "razorpay" not in str(b).lower(); db.rollback()
    assert "joining" in [l["id"] for l in client.get("/admin/rji/morning", headers=admin).json()["lines"]]
