"""Money books, bills of a business and the books of our brands (money_book.py, money_bills.py, brand_books.py)."""
import datetime as dt
import pytest
from sqlalchemy import func, select
from app import brand_books as BB, models as M, money_bills as MD, money_book as MB, statements as ST
from app.activity import today
from app.brands import Brand
from app.config_resolver import BASE
from app.db import SessionLocal
from app.money_book import MoneyBook as B, MoneyEntry as E, MoneyMember as P
from tests.conftest import login

@pytest.fixture
def arjun(client): return login(client, "u4@demo.vibeloop.app")

DAY = lambda n=0: (dt.date.fromisoformat(today()) + dt.timedelta(days=n)).isoformat()  # noqa: E731
def turn(mp, *on):
    for k in ("moneyBook", "moneyTogether", "bizBills", "bizBillsMail", "brandBooks"): mp.setitem(BASE["features"], k, k in on)
    if "brandBooks" in on: mp.setitem(BASE["features"], "money", True)      # it stands on the money switch
def row(way="out", amount=10_000, category="Food", day=None, **v): return {"way": way, "amount": amount, "category": category, "day": day or DAY(), **v}
def ok(r, code=200): assert r.status_code == code, r.text; return r.json()
def me_of(client, h): return ok(client.get("/me", headers=h))["id"]
def friends(*ids):
    with SessionLocal() as db:
        for a in ids:
            for b in ids:
                if a != b and not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.commit()

@pytest.fixture
def on(monkeypatch): turn(monkeypatch, "moneyBook", "moneyTogether", "bizBills", "brandBooks"); return monkeypatch

def joined(client, riya, other, kind="family", role="adds", **v):
    a, b = me_of(client, riya), me_of(client, other); friends(a, b); bid = ok(client.post("/me/money", json={"kind": kind, "name": "Ours"}, headers=riya))["id"]
    with SessionLocal() as db: h = db.get(M.User, b).handle.lstrip("@")
    ok(client.put(f"/me/money/{bid}/members/{h}", json={"role": role, **v}, headers=riya)); return bid, a, b, h

# ---- sums, without the app
def test_a_bill_adds_up():
    s = MD.sums([{"what": "a", "code": "", "qty": 1500, "price": 333, "off": 0, "bps": 500}, {"what": "b", "code": "", "qty": 1000, "price": 10, "off": 0, "bps": 500}], "29", "29")
    assert (s["base"], s["tax"], s["total"]) == (510, 26, 536) and s["rates"] == [{"bps": 500, "base": 510, "tax": 26, "cgst": 13, "sgst": 13, "igst": 0}]
    assert MD.sums([{"what": "a", "code": "", "qty": 1000, "price": 100, "off": 0, "bps": 1800}], "29", "07")["rates"][0]["igst"] == 18
    with pytest.raises(Exception): MD.sums([{"what": "a", "code": "", "qty": 1000, "price": 100, "off": 101, "bps": 0}], "29", "")

def test_gst_year_and_months(): assert [MD.gst_year(d) for d in ("2026-03-31", "2026-04-01", "2099-12-31")] == ["2526", "2627", "9900"] and [MB.next_day("2026-01-31", "month", 31), MB.next_day("2026-02-28", "month", 31), MB.next_day("2028-02-29", "year", 29), MB.next_day("2026-12-31", "week")] == ["2026-02-28", "2026-03-31", "2029-02-28", "2027-01-07"]
def test_rupees_in_a_file():
    assert [BB.paise(x) for x in ("1,20,000.50", "₹10", "0.01")] == [12_000_050, 1000, 1]
    for bad in ("", "0", "-5", "1.005", "nan", "inf", "ten"):
        with pytest.raises(ValueError): BB.paise(bad)

# ---- a person's own book
def test_off_is_not_there(client, riya, monkeypatch):
    turn(monkeypatch)
    for p in ("/me/money", "/me/money/me", "/me/money-bills", "/me/money/me/file"): assert client.get(p, headers=riya).status_code == 404, p

def test_own_book(client, riya, arjun, on):
    a = ok(client.post("/me/money/me/rows", json=row(note="Dosa", contact="9876500001"), headers=riya))["row"]; ok(client.post("/me/money/me/rows", json=row("in", 50_000, "Salary"), headers=riya)); assert a["number"] == "M000001"
    d = ok(client.get("/me/money/me", headers=riya)); assert (d["totals"]["in"], d["totals"]["out"], d["totals"]["left"]) == (50_000, 10_000, 40_000)
    for q in ("M000001", "dosa", "98765", "Food"): assert [x["id"] for x in ok(client.get("/me/money/me", params={"q": q}, headers=riya))["rows"]] == [a["id"]], q
    assert ok(client.get("/me/money/me", params={"q": "%"}, headers=riya))["rows"] == []
    bid = d["book"]["id"]; assert client.get(f"/me/money/{bid}", headers=arjun).status_code == 404 and client.post(f"/me/money/{bid}/rows/{a['id']}/void", json={"why": "mine"}, headers=arjun).status_code == 404
    assert client.put(f"/me/money/{bid}/members/arjun", json={"role": "sees"}, headers=riya).status_code == 400      # a private book is never shared
    ok(client.post(f"/me/money/me/rows/{a['id']}/void", json={"why": "typed wrong"}, headers=riya)); assert ok(client.get("/me/money/me", headers=riya))["totals"]["out"] == 0 and ok(client.get("/me/money/me", params={"state": "void"}, headers=riya))["rows"][0]["why"] == "typed wrong"

def test_what_is_refused(client, riya, on):
    for v in (row(amount=0), row(category="Nothing"), row(day=DAY(1)), row(day="2026-02-31"), row(repeat="month"), row(person="usr_x"), row(department="Sales"), {**row(), "state": "ok"}): assert client.post("/me/money/me/rows", json=v, headers=riya).status_code in (400, 422), v

def test_the_same_twice_is_asked(client, riya, on):
    ok(client.post("/me/money/me/rows", json=row(), headers=riya)); assert client.post("/me/money/me/rows", json=row(), headers=riya).status_code == 409; ok(client.post("/me/money/me/rows", json=row(same=True), headers=riya))

def test_limits_warn_once_each(client, riya, on):
    ok(client.put("/me/money/me", json={"limits": [{"span": "month", "by": "category", "of": "Food", "amount": 10_000}]}, headers=riya)); say = lambda n: [w["kind"] for w in ok(client.post("/me/money/me/rows", json=row(amount=n), headers=riya))["warnings"]]  # noqa: E731
    assert [say(7_000), say(1_500), say(500), say(1_000), say(1)] == [[], ["near"], [], ["reached"], ["over"]] and say(2) == []
    assert client.put("/me/money/me", json={"limits": [{"span": "day", "by": "category", "of": "Nope", "amount": 1}]}, headers=riya).status_code == 400

def test_much_more_than_usual(client, riya, on):
    for n in range(5): ok(client.post("/me/money/me/rows", json=row(amount=1_000 + n), headers=riya))
    assert [w["kind"] for w in ok(client.post("/me/money/me/rows", json=row(amount=9_000), headers=riya))["warnings"]] == ["unusual"]

def test_a_bill_that_repeats(client, riya, on):
    x = ok(client.post("/me/money/me/rows", json=row(category="Rent", day=DAY(-1), due=True, repeat="month"), headers=riya))["row"]; assert x["state"] == "due" and x["late"] and ok(client.get("/me/money/me", headers=riya))["totals"]["out"] == 0
    with SessionLocal() as db: assert MB.remind(db) == 1 and MB.remind(db) == 0
    assert ok(client.post(f"/me/money/me/rows/{x['id']}/paid", json={}, headers=riya))["row"]["state"] == "ok"; assert client.post(f"/me/money/me/rows/{x['id']}/paid", json={}, headers=riya).status_code == 409
    o = ok(client.get("/me/money/me", headers=riya))["open"]; assert len(o) == 1 and o[0]["dueDay"] == MB.next_day(DAY(-1), "month") and o[0]["repeat"] == "month"

def test_files(client, riya, on):
    assert client.get("/me/money/me/file", headers=riya).status_code == 404; ok(client.post("/me/money/me/rows", json=row(note="=1+1"), headers=riya))
    for f, m in (("pdf", b"%PDF"), ("xlsx", b"PK"), ("csv", b"\xef\xbb\xbf")): r = client.get("/me/money/me/file", params={"format": f}, headers=riya); assert r.status_code == 200 and r.content.startswith(m)
    assert "'=1+1" in r.text and "100.00" in r.text; assert client.get("/me/money/me/file", params={"by": "category", "format": "csv"}, headers=riya).status_code == 200

# ---- a shared book
def test_nobody_is_in_without_a_yes(client, riya, arjun, on):
    bid, a, b, h = joined(client, riya, arjun); assert client.get(f"/me/money/{bid}", headers=arjun).status_code == 404 and ok(client.get("/me/money", headers=arjun))["asks"][0]["id"] == bid
    ok(client.post(f"/me/money/{bid}/answer", json={"yes": True}, headers=arjun)); assert ok(client.get(f"/me/money/{bid}", headers=arjun))["book"]["role"] == "adds"
    with SessionLocal() as db: db.add(M.User(id="usr_mbx", email="mbx@x.in", handle="@mbx", name="X", password_hash="x", hue=1)); db.commit()
    assert client.put(f"/me/money/{bid}/members/mbx", json={"role": "sees"}, headers=riya).status_code == 404      # not a friend

def test_adds_sees_only_their_own_and_waits(client, riya, arjun, on):
    bid, a, b, h = joined(client, riya, arjun, askOver=5_000); ok(client.post(f"/me/money/{bid}/answer", json={"yes": True}, headers=arjun)); theirs = ok(client.post(f"/me/money/{bid}/rows", json=row(), headers=riya))["row"]
    small, big = (ok(client.post(f"/me/money/{bid}/rows", json=row(amount=n, person=a), headers=arjun))["row"] for n in (5_000, 5_001)); assert (small["state"], big["state"], big["person"]["id"]) == ("ok", "waits", b)
    assert {x["id"] for x in ok(client.get(f"/me/money/{bid}", headers=arjun))["rows"]} == {small["id"], big["id"]} and ok(client.get(f"/me/money/{bid}", headers=arjun))["totals"]["out"] == 5_000
    assert client.post(f"/me/money/{bid}/rows/{theirs['id']}/void", json={"why": "why not"}, headers=arjun).status_code == 404 and client.post(f"/me/money/{bid}/rows/{big['id']}/yes", json={}, headers=arjun).status_code == 403 and client.put(f"/me/money/{bid}", json={"name": "Mine now"}, headers=arjun).status_code == 403
    assert ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["out"] == 15_000; ok(client.post(f"/me/money/{bid}/rows/{big['id']}/yes", json={}, headers=riya)); assert ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["out"] == 20_001
    ok(client.delete(f"/me/money/{bid}/members/me", headers=arjun)); assert client.get(f"/me/money/{bid}", headers=arjun).status_code == 404 and ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["out"] == 20_001

def test_receipts_are_for_those_who_see_the_row(client, riya, arjun, on):
    bid, a, b, h = joined(client, riya, arjun); ok(client.post(f"/me/money/{bid}/answer", json={"yes": True}, headers=arjun)); x = ok(client.post(f"/me/money/{bid}/rows", json=row(), headers=riya))["row"]["id"]
    with SessionLocal() as db:
        assert MB.may_see(db, db.get(M.User, a), x) and not MB.may_see(db, db.get(M.User, b), x); db.get(P, (bid, b)).role = "sees"; db.flush(); assert MB.may_see(db, db.get(M.User, b), x)
        s = db.scalar(select(M.User).where(M.User.role == "admin").limit(1)); assert s is None or not MB.may_see(db, s, x)

def test_leaving_loopvib(client, riya, arjun, on):
    from app.money_book import copy, erase
    bid, a, b, h = joined(client, riya, arjun, role="manager"); ok(client.post(f"/me/money/{bid}/answer", json={"yes": True}, headers=arjun)); ok(client.post(f"/me/money/{bid}/rows", json=row(), headers=riya)); ok(client.post("/me/money/me/rows", json=row(), headers=riya))
    with SessionLocal() as db:
        assert len(copy(db, a)["books"]) == 2; erase(db, a); db.commit(); assert db.get(B, bid).owner_id == b and not db.scalar(select(func.count()).where(B.owner_id == a)); e = db.scalar(select(E).where(E.book_id == bid)); assert (e.by, e.person) == ("", "") and db.get(P, (bid, b)) is None

# ---- bills of a business
GST = "29ABCDE1234F1Z"
def gstin():
    from app.routes_org import gstin_ok
    return next(GST + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if gstin_ok(GST + c))
def biz(client, h, gst=True): bid = ok(client.post("/me/money", json={"kind": "business", "name": "Studio"}, headers=h))["id"]; ok(client.put(f"/me/money/{bid}/bill-look", json={"name": "Riya Studio", "state": "29", "gstin": gstin() if gst else "", "dueDays": 7, "prefix": "RS"}, headers=h)); return bid
def bill(kind="invoice", bps=1800, price=100_000, **v): return {"kind": kind, "to": {"name": "Asha", "state": "29", **v.pop("to", {})}, "lines": [{"what": "Photos", "qty": 1000, "price": price, "bps": bps}], "day": DAY(), **v}

def test_an_invoice_from_draft_to_refund(client, riya, on):
    bid = biz(client, riya); u = f"/me/money/{bid}/bills"; d = ok(client.post(u, json=bill(), headers=riya)); assert d["state"] == "draft" and d["number"] == "" and d["total"] == 118_000
    ok(client.post(u, params={"id": d["id"]}, json=bill(price=200_000), headers=riya)); s = ok(client.post(f"{u}/{d['id']}/send", json={}, headers=riya)); assert s["title"] == "Tax invoice" and s["number"] == f"RSIN/{MD.gst_year(DAY())}/00001" and s["total"] == 236_000 and len(s["number"]) <= 16
    assert client.post(u, params={"id": d["id"]}, json=bill(), headers=riya).status_code == 409 and client.post(f"{u}/{d['id']}/drop", json={}, headers=riya).status_code == 409
    for _ in range(2): p = ok(client.post(f"{u}/{d['id']}/paid", json={"amount": 100_000, "key": "tap1"}, headers=riya))      # the same tap twice counts once
    assert (p["paid"], p["left"]) == (100_000, 136_000) and client.post(f"{u}/{d['id']}/paid", json={"amount": 136_001}, headers=riya).status_code == 400
    f = ok(client.post(f"{u}/{d['id']}/refund", json={"amount": 186_000, "why": "One day less"}, headers=riya)); assert f["title"] == "Credit note" and f["sums"]["base"] + f["sums"]["tax"] == 186_000 and f["paid"] == 50_000
    n = ok(client.get(f"/me/money-bills/{d['id']}", headers=riya)); assert (n["paid"], n["back"], n["left"], n["state"]) == (50_000, 186_000, 0, "paid"); t = ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]; assert (t["in"], t["out"]) == (100_000, 50_000)
    assert client.post(f"{u}/{d['id']}/refund", json={"amount": 50_001, "why": "Too much"}, headers=riya).status_code == 400; r = client.get(f"/me/money-bills/{d['id']}/pdf", headers=riya); assert r.status_code == 200 and r.content.startswith(b"%PDF")
    r = client.get(f"{u}/month", params={"month": DAY()[:7], "format": "csv"}, headers=riya); assert "2000.00" in r.text and "500.00" in r.text      # 2,360 less 1,860 is 500

def test_the_whole_invoice_back_is_exact(client, riya, on):
    bid = biz(client, riya); u = f"/me/money/{bid}/bills"; b = bill(price=3_333); b["lines"].append({"what": "Book", "qty": 3000, "price": 777, "bps": 500}); d = ok(client.post(u, json=b, headers=riya)); d = ok(client.post(f"{u}/{d['id']}/send", json={}, headers=riya))
    f = ok(client.post(f"{u}/{d['id']}/refund", json={"why": "Cancelled"}, headers=riya)); assert f["sums"] == d["sums"] and f["paid"] == 0 and ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["out"] == 0

def test_no_gst_without_a_number(client, riya, on):
    bid = biz(client, riya, gst=False); u = f"/me/money/{bid}/bills"; assert client.post(u, json=bill(), headers=riya).status_code == 400; d = ok(client.post(u, json=bill(bps=0), headers=riya)); assert ok(client.post(f"{u}/{d['id']}/send", json={}, headers=riya))["title"] == "Invoice"
    assert client.put(f"/me/money/{bid}/bill-look", json={"name": "X Y", "gstin": "29ABCDE1234F1Z!"}, headers=riya).status_code == 400

def test_who_sees_a_bill(client, riya, arjun, on):
    bid = biz(client, riya); u = f"/me/money/{bid}/bills"
    with SessionLocal() as db: h = db.get(M.User, me_of(client, arjun)).handle
    d = ok(client.post(u, json=bill(to={"handle": h}), headers=riya)); assert client.get(f"/me/money-bills/{d['id']}", headers=arjun).status_code == 404; ok(client.post(f"{u}/{d['id']}/send", json={}, headers=riya)); v = ok(client.get(f"/me/money-bills/{d['id']}", headers=arjun)); assert v["bookId"] is None and v["log"] == [] and len(ok(client.get("/me/money-bills", headers=arjun))["bills"]) == 1
    assert client.get(u, headers=arjun).status_code == 404 and client.post(f"{u}/{d['id']}/paid", json={}, headers=arjun).status_code == 404; ok(client.post(f"{u}/{d['id']}/remind", json={}, headers=riya)); assert client.post(f"{u}/{d['id']}/remind", json={}, headers=riya).status_code == 429
    assert client.post(f"/me/money-bills/{d['id']}/mail", headers=riya).status_code == 404      # bizBillsMail is off

def test_quote_receipt_and_claim(client, riya, arjun, on):
    bid = biz(client, riya); u = f"/me/money/{bid}/bills"; q = ok(client.post(u, json=bill("quote"), headers=riya)); ok(client.post(f"{u}/{q['id']}/send", json={}, headers=riya)); i = ok(client.post(f"{u}/{q['id']}/invoice", json={}, headers=riya)); assert i["state"] == "draft" and i["dueDay"] == DAY(7) and client.post(f"{u}/{q['id']}/invoice", json={}, headers=riya).status_code == 409
    r = ok(client.post(u, json=bill("receipt", bps=0), headers=riya)); ok(client.post(f"{u}/{r['id']}/send", json={}, headers=riya)); assert ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["in"] == 100_000
    a, b = me_of(client, riya), me_of(client, arjun); friends(a, b)
    with SessionLocal() as db: db.add(P(book_id=bid, user_id=b, role="adds", state="yes")); db.commit()
    assert client.post(u, json=bill(), headers=arjun).status_code == 403; c = ok(client.post(u, json=bill("claim", bps=0, price=700), headers=arjun)); ok(client.post(f"{u}/{c['id']}/send", json={}, headers=arjun)); assert client.post(f"{u}/{c['id']}/yes", json={}, headers=arjun).status_code == 403
    ok(client.post(f"{u}/{c['id']}/yes", json={}, headers=riya)); assert ok(client.get(f"/me/money/{bid}", headers=riya))["totals"]["out"] == 700

# ---- our brands: the second person is the one of makerchecker, as in test_income
def two_brands():
    with SessionLocal() as db:
        out = []
        for n in ("Own One", "Own Two"): x = Brand(name=n, slug=f"mb-{n.lower().replace(' ', '-')}-{M.nid('x')[-6:]}", ownership="own", status="active"); db.add(x); db.flush(); out.append(x.id)
        db.commit(); return out

def test_our_brands_in_one_report(client, admin, on):
    with SessionLocal() as db: u = db.get(M.User, "u4"); old = u.role; u.role = "finance_admin"; db.commit()
    two = login(client, "u4@demo.vibeloop.app")
    d, n = two_brands(); day = DAY(-1); base = ok(client.get("/admin/brand-books", params={"span": "day", "day": day}, headers=admin))["all"]
    def put(b, rows):
        r = client.post(f"/admin/brand-books/{b}/rows", json={"rows": rows, "reason": "Figures of the day"}, headers=admin); assert r.status_code == 202, r.text; rid = r.json()["request"]["id"]
        r = client.post(f"/admin/approvals/requests/{rid}/approve", json={}, headers=two); assert r.status_code == 200 and r.json()["status"] == "executed", r.text
    put(d, [{"day": day, "way": "in", "category": "Sales", "amount": 100_000, "ref": "D1"}, {"day": day, "way": "out", "category": "Payments to brands", "amount": 30_000, "between": n}]); put(n, [{"day": day, "way": "in", "category": "Delivery", "amount": 30_000, "between": d}])
    r = ok(client.get("/admin/brand-books", params={"span": "day", "day": day}, headers=admin)); assert (r["all"]["in"] - base["in"], r["all"]["out"] - base["out"], r["all"]["left"] - base["left"]) == (100_000, 0, 100_000) and [x["same"] for x in r["inside"]] == [True]
    assert client.post(f"/admin/brand-books/{d}/rows", json={"rows": [{"day": day, "way": "in", "category": "Sales", "amount": 5, "ref": "d1 "}], "reason": "Again the same"}, headers=admin).status_code == 400
    c = ok(client.post(f"/admin/brand-books/{d}/check-file", json={"text": f"day,way,category,amount,between\n{day},in,sales,\"1,000.50\",\n{day},in,nothing,5,\n{day},out,Salaries,1.005,\n"}, headers=admin)); assert c["in"] == 100_050 and [w["row"] for w in c["wrong"]] == [2, 3]
    assert client.get("/admin/brand-books/file", params={"span": "day", "day": day}, headers=admin).content.startswith(b"%PDF") and ok(client.get("/admin/brand-books/year", params={"year": int(day[:4])}, headers=admin))["months"]

def test_brand_books_never_write_in_loopvibs(client, admin, on):
    with SessionLocal() as db: x = Brand(name="LoopVib", slug="loopvib", ownership="own", status="active") if not db.scalar(select(Brand).where(Brand.slug == "loopvib")) else db.scalar(select(Brand).where(Brand.slug == "loopvib")); db.add(x); db.commit(); i = x.id
    r = client.post(f"/admin/brand-books/{i}/rows", json={"rows": [{"day": DAY(), "way": "in", "category": "Sales", "amount": 5}], "reason": "Not allowed here"}, headers=admin); assert r.status_code == 409 and "Turn on" not in r.text, r.text

def test_the_desk_has_counts_only(client, admin, riya, on):
    ok(client.post("/me/money/me/rows", json=row(note="very private words"), headers=riya)); r = client.get("/admin/money-books", headers=admin); assert r.status_code == 200 and "private words" not in r.text and r.json()["books"]["person"] >= 1 and client.get("/admin/money-books", headers=riya).status_code == 403
    assert client.put("/admin/money-books", json={"values": {"books": 0}, "reason": "Too small"}, headers=admin).status_code == 400


def test_made_with_footer_only_when_on(monkeypatch):
    """Idea 10: the 'Made with LoopVib' line shows only while madeWithFooter is on for the bill's business owner."""
    from types import SimpleNamespace as NS
    from app import money_bills as B, realtime
    who = NS(id="u1"); db = NS(get=lambda cls, k: NS(owner_id="u1") if k == "b1" else who); d = NS(book_id="b1")
    monkeypatch.setattr(realtime, "feature", lambda db, u, f: False); assert B._made_with(db, d, str) == []
    monkeypatch.setattr(realtime, "feature", lambda db, u, f: f == "madeWithFooter" and u is who)
    out = B._made_with(db, d, str); assert len(out) == 1 and out[0].startswith("Made with LoopVib") and "from=bill" in out[0]
