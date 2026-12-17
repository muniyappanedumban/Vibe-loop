"""The people who work for our brands (features.employees, OFF): nothing is kept before a written yes, and the yes can be taken back."""
import os
import pytest
from sqlalchemy import delete, select, text
from app import employees as X, models as M, trust as T
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_brand_campaigns import at_once, ok
YES = {"agree": True, "version": X.VERSION}

@pytest.fixture()
def t(client, admin, riya, monkeypatch, tmp_path):
    monkeypatch.setitem(BASE["features"], "employees", True); monkeypatch.setattr(T, "BLOB_DIR", str(tmp_path))
    with SessionLocal() as db:
        db.execute(delete(X.Employee))
        for e in ("u4@demo.vibeloop.app", "u5@demo.vibeloop.app"):
            u = db.scalar(select(M.User).where(M.User.email == e)); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01", "teen": False}
        db.commit()
    class D: c, a, u, u2 = client, admin, login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    return D
def me(x, h): return ok(x.c.get("/me", headers=h))
def asked(x, h=None, brand=X.OURS, code=200): return ok(x.c.post("/admin/team/invite", headers=x.a, json={"handle": me(x, h or x.u)["handle"], "brand": brand, "job": "Cook"}), code)
def works(x, h=None, **k): e = asked(x, h, **k); ok(x.c.post(f"/me/work/{e['id']}/yes", headers=h or x.u, json=YES)); return e["id"]
def mine(x, h=None): return ok(x.c.get("/me/work", headers=h or x.u))["items"][0]
def edit(x, eid, code=200, **k): return ok(x.c.put(f"/admin/team/{eid}", headers=x.a, json={**k, "reason": "for the test"}), code)
def ask(x, eid, code=200, **k): return ok(x.c.post(f"/me/work/{eid}/ask", headers=x.u, json={"kind": "leave", "day": "2027-01-04", "what": "A wedding at home", **k}), code)
def decide(x, rid, yes=True, code=200, h=None): return ok(x.c.post(f"/admin/team/records/{rid}/decide", headers=h or x.a, json={"yes": yes, "reason": "fine with me"}), code)

def test_off(client, admin, riya):
    assert BASE["features"]["employees"] is False; ok(client.get("/me/work", headers=riya), 404); ok(client.post("/admin/team/invite", headers=admin, json={"handle": "riya", "brand": "loopvib", "job": "Cook"}), 404)

def test_nothing_is_kept_before_the_yes(t):
    x = t; e = asked(x); assert set(e) == {"id", "userId", "name", "handle", "brand", "brandName", "job", "state", "at"}; eid = e["id"]; asked(x, code=409)
    edit(x, eid, 409, place="Goa"); ok(x.c.post(f"/admin/team/{eid}/records", headers=x.a, json={"kind": "note", "day": "2026-12-17", "what": "late"}), 409); ok(x.c.post(f"/admin/team/{eid}/pay", headers=x.a, json={"month": "2026-12", "basic": 1, "reason": "test"}), 409)
    ok(x.c.post(f"/me/work/{eid}/tap", headers=x.u), 409); ok(x.c.post(f"/me/work/{eid}/yes", headers=x.u2, json=YES), 404); ok(x.c.post(f"/me/work/{eid}/yes", headers=x.u, json={**YES, "agree": False}), 422); ok(x.c.post(f"/me/work/{eid}/yes", headers=x.u, json={**YES, "version": "old"}), 409)
    ok(x.c.post(f"/me/work/{eid}/no", headers=x.u))
    with SessionLocal() as db: assert db.get(X.Employee, eid) is None

def test_a_working_day(t):
    x = t; eid = works(x); assert edit(x, eid, number="E-1", place="Panaji", joined="2026-12-01")["place"] == "Panaji"; edit(x, eid, 400, joined="soon")
    a = ok(x.c.post(f"/me/work/{eid}/tap", headers=x.u)); b = ok(x.c.post(f"/me/work/{eid}/tap", headers=x.u)); assert a["id"] == b["id"] and a["state"] == "open" and b["state"] == "done" and b["out"] >= b["in"]
    for k in ({"kind": "shift", "what": "Morning", "start": "09:00", "end": "17:00"}, {"kind": "task", "what": "Count the plates"}, {"kind": "note", "what": "Good work"}): ok(x.c.post(f"/admin/team/{eid}/records", headers=x.a, json={"day": "2026-12-18", **k}))
    r = next(i for i in mine(x)["records"] if i["kind"] == "task"); assert ok(x.c.post(f"/me/work/records/{r['id']}/done", headers=x.u, json={"report": "48 plates"}))["report"] == "48 plates"; ok(x.c.post(f"/me/work/records/{r['id']}/done", headers=x.u, json={}), 409)
    assert "Good work" in str(mine(x)["records"])      # the person reads the notes too

def test_leave_and_expenses(t):
    x = t; eid = works(x); r = ask(x, eid, until="2027-01-06"); ask(x, eid, 409, day="2027-01-06"); ask(x, eid, 400, until="2026-01-01"); assert decide(x, r["id"])["state"] == "yes"; decide(x, r["id"], False, 409)
    f = ok(x.c.post("/me/trust/files", headers=x.u, files={"file": ("b.png", bytes.fromhex("89504e470d0a1a0a") + b"0" * 40, "image/png")})) if BASE["features"].get("trustVault") else None
    ask(x, eid, 400, kind="expense", day="2026-12-01"); ask(x, eid, 404, kind="expense", day="2026-12-01", amount=5000, bill="a" * 32)
    e = ask(x, eid, kind="expense", day="2026-12-01", amount=5000, **({"bill": f["fileId"]} if f else {})); assert len(ok(x.c.get("/admin/team-asks", headers=x.a))["items"]) == 1; decide(x, e["id"])
    s = ok(x.c.get("/admin/team-pay?month=2026-12", headers=x.a)); assert s["sums"][X.OURS] == {"pay": 0, "expense": 5000, "people": 1}

def bill_of(x, eid):
    """A bill as the sealed store of Trust keeps it."""
    name = os.urandom(16).hex(); uid = me(x, x.u)["id"]
    with open(os.path.join(T.BLOB_DIR, name), "wb") as f: f.write(T.C.fernet().encrypt(b"the bill"))
    with SessionLocal() as db: db.add(M.KV(ns="trust_blob", key=name, value={"uid": uid, "mime": "image/png", "at": M.now_ms()})); db.commit()
    return name, ask(x, eid, kind="expense", day="2026-12-01", amount=5000, bill=name)

def test_a_bill_is_sealed_and_goes_with_the_claim(t):
    x = t; eid = works(x); name, r = bill_of(x, eid); p = os.path.join(T.BLOB_DIR, name); assert r["bill"] is True and name not in str(mine(x))
    g = x.c.get(f"/admin/team/records/{r['id']}/bill", headers=x.a); assert g.content == b"the bill" and g.headers["cache-control"] == "no-store"; ok(x.c.get(f"/admin/team/records/{r['id']}/bill", headers=x.u), 403)
    ok(x.c.post(f"/me/work/records/{r['id']}/cancel", headers=x.u)); assert not os.path.exists(p)

def test_pay_is_sealed_and_only_finance_types_it(t):
    x = t; eid = works(x); pay = {"month": "2026-12", "basic": 2000000, "extra": 50000, "less": 10000, "reason": "December"}
    assert ok(x.c.post(f"/admin/team/{eid}/pay", headers=x.a, json=pay))["total"] == 2040000; ok(x.c.post(f"/admin/team/{eid}/pay", headers=x.a, json={**pay, "extra": 0})); ok(x.c.post(f"/admin/team/{eid}/pay", headers=x.a, json={**pay, "less": 99999999}), 400)
    assert [r["total"] for r in mine(x)["records"]] == [1990000]
    with SessionLocal() as db:
        raw = db.execute(text("select data, data_enc from employee_records where kind='pay'")).one(); assert "1990000" not in str(raw) and "2000000" not in str(raw); assert "2000000" not in str(db.execute(text("select * from audit_log where action like 'team.%'")).all())
    assert "pay" not in {r["kind"] for r in ok(x.c.get(f"/admin/team/{eid}", headers=x.a))["records"]}      # not on the page of the team
    from app.perms import DEFAULT_MATRIX as D; assert not any(g.startswith("staff_people") for g in D["auditor"]) and "finance.write" not in D["analyst"] + D["auditor"]

def test_the_emergency_contact(t):
    x = t; eid = works(x); ok(x.c.put(f"/me/work/{eid}/contact", headers=x.u, json={"name": "Asha", "phone": "+91 9800000000"})); assert "9800000000" not in str(ok(x.c.get(f"/admin/team/{eid}", headers=x.a)))
    assert ok(x.c.post(f"/admin/team/{eid}/contact", headers=x.a, json={"reason": "fell ill at work"}))["name"] == "Asha"
    with SessionLocal() as db: assert db.scalar(select(M.Notice.id).where(M.Notice.user_id == me(x, x.u)["id"], M.Notice.title == "Your emergency contact was opened").limit(1))

def test_take_back_deletes_all_but_the_books(t, monkeypatch):
    x = t; eid = works(x); edit(x, eid, place="Panaji", number="E-7"); ok(x.c.post(f"/me/work/{eid}/tap", headers=x.u)); ok(x.c.put(f"/me/work/{eid}/contact", headers=x.u, json={"name": "Asha", "phone": "9800000000"})); ask(x, eid)
    ok(x.c.post(f"/admin/team/{eid}/pay", headers=x.a, json={"month": "2026-12", "basic": 100, "reason": "December"})); _, no = bill_of(x, eid); decide(x, no["id"], False); yes = ask(x, eid, kind="expense", day="2026-12-02", amount=700); decide(x, yes["id"])
    monkeypatch.setitem(BASE["features"], "employees", False); assert mine(x)["place"] == "Panaji"      # looking and taking back work with the switch off
    r = ok(x.c.post(f"/me/work/{eid}/take-back", headers=x.u)); assert sorted(i["kind"] for i in r["kept"]) == ["expense", "pay"] and os.listdir(T.BLOB_DIR) == []
    e = mine(x); assert e["state"] == "taken_back" and "place" not in e and e["contact"] is None
    monkeypatch.setitem(BASE["features"], "employees", True); edit(x, eid, 409, place="Goa"); assert asked(x)["state"] == "invited"; edit(x, eid, 409, place="Goa")      # asked again: a new yes first

def test_leaving_managers_and_oneself(t):
    x = t; a, b = works(x), works(x, x.u2); edit(x, b, managerId=a); edit(x, a, 400, managerId=b); edit(x, a, 400, managerId=a); edit(x, a, number="E-9"); edit(x, b, 409, number="E-9")
    from app import people_groups as PG; uid = me(x, x.u)["id"]
    with SessionLocal() as db: assert PG.in_group(db, uid, f"employee:{X.OURS}") and PG.in_group(db, uid, "employee:*") and not PG.in_group(db, uid, "employee:other")
    ok(x.c.post(f"/admin/team/{a}/left", headers=x.a, json={"reason": "new job"})); assert mine(x)["state"] == "left" and mine(x, x.u2)["managerId"] is None; edit(x, a, 409, place="Goa")
    with SessionLocal() as db: assert not PG.in_group(db, uid, "employee:*"); e = db.get(X.Employee, b); e.user_id = me(x, x.a)["id"]; db.commit()
    edit(x, b, 403, place="Goa"); ok(x.c.post(f"/admin/team/{b}/pay", headers=x.a, json={"month": "2026-12", "basic": 9, "reason": "for me"}), 403)      # nobody for themselves

def test_at_once_and_for_members_closed(t):
    x = t; h = me(x, x.u)["handle"]; r = at_once(*[lambda: x.c.post("/admin/team/invite", headers=x.a, json={"handle": h, "brand": X.OURS, "job": "Cook"})] * 4); assert sorted(i.status_code for i in r) == [200, 409, 409, 409]
    for m, p in (("get", "/admin/team"), ("get", "/admin/team-asks"), ("get", "/admin/team-pay?month=2026-12"), ("post", "/admin/team/invite")): ok(x.c.request(m, p, headers=x.u, json={"handle": h, "brand": X.OURS, "job": "Cook"}), 403)

def test_a_whole_number_opens_the_person_for_who_may_see_the_team(t, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adminFindById", True); from app.cache import cache; cache.clear()
    from tests.test_brand_desk import staff
    e = works(t); edit(t, e, number="LV-0042"); find = lambda h, q: ok(t.c.get("/admin/exact", params={"q": q}, headers=h))["items"]      # noqa: E731
    assert [(x["id"], x["desk"]) for x in find(t.a, "LV-0042")] == [(e, "team")] and find(t.a, "LV-004") == []
    assert [x["id"] for x in ok(t.c.get("/admin/team", params={"q": e}, headers=t.a))["items"]] == [e]
    h, _ = staff(t.c, "u5@demo.vibeloop.app", "support"); assert find(h, "LV-0042") == []      # no right for the team page
