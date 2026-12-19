"""Colleges and training places (features.institutions, OFF), and a parent's yes for students under 18 (extends /me/guardian-consent)."""
import pytest
from sqlalchemy import delete, select
from app import campus_buzz as C, institutions as X, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_brand_campaigns import ok
NEW = {"name": "Goa College of Arts", "kind": "college", "city": "Panaji", "state": "Goa", "domain": "gca-test.ac.in", "proof": "Website gca-test.ac.in, office 0832 000000"}

def age(uid, birth, teen):
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": birth, "teen": teen}; db.commit()
@pytest.fixture()
def t(client, admin, monkeypatch):
    for k in ("campusBuzz", "institutions"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns.in_((X.NS, X.MEMBER, C.LIST, C.PROOF, "guardian")))); db.commit()
    class D: c, a, u, u2, u3 = client, admin, *[login(client, f"u{n}@demo.vibeloop.app") for n in (4, 5, 6)]
    D.ids = [ok(client.get("/me", headers=h))["id"] for h in (D.u, D.u2, D.u3)]
    for i in D.ids: age(i, "1990-01-01", False)
    yield D
    for i in D.ids: age(i, "1990-01-01", False)
def post(x, p, h, want=200, **j): return ok(x.c.post(p, headers=h, json=j), want)
def opened(x):
    i = post(x, "/institutions", x.u, **NEW)["id"]; post(x, f"/admin/institutions/{i}/decide", x.a, yes=True, reason="called the office"); ok(x.c.put(f"/institutions/{i}", headers=x.u, json={"departments": ["Music", "Music", "Dance"]})); return i

def test_off(client, admin, riya):
    assert BASE["features"]["institutions"] is False and BASE["features"]["institutionMinors"] is False; ok(client.get("/me/institutions", headers=riya), 404); ok(client.post("/institutions", headers=riya, json=NEW), 404)

def test_asking_and_the_first_administrator(t):
    x = t; i = post(x, "/institutions", x.u, **NEW)["id"]; post(x, "/institutions", x.u2, 409, **NEW); ok(x.c.get(f"/institutions/{i}/members", headers=x.u), 404); post(x, f"/admin/institutions/{i}/decide", x.u, 403, yes=True, reason="mine")
    assert ok(x.c.get("/institutions", headers=x.u2))["items"] == []; post(x, f"/admin/institutions/{i}/decide", x.a, yes=True, reason="called the office"); post(x, f"/admin/institutions/{i}/decide", x.a, 409, yes=True, reason="again")
    assert ok(x.c.get("/institutions", headers=x.u2))["items"][0]["name"] == NEW["name"] and len(ok(x.c.get("/admin/campus/colleges", headers=x.a))["items"]) == 1      # the one list
    ok(x.c.get(f"/institutions/{i}/members", headers=x.u)); ok(x.c.get(f"/institutions/{i}/members", headers=x.u2), 404)
    h = ok(x.c.get("/me", headers=x.u2))["handle"]; post(x, f"/institutions/{i}/admins", x.u, handle=h); ok(x.c.get(f"/institutions/{i}/members", headers=x.u2), 404); post(x, f"/institutions/{i}/answer", x.u2, yes=True); ok(x.c.get(f"/institutions/{i}/members", headers=x.u2))
    post(x, f"/admin/institutions/{i}/decide", x.a, yes=False, reason="closed down"); ok(x.c.get(f"/institutions/{i}/members", headers=x.u), 404)

def test_members(t):
    x = t; i = opened(x); p = f"/institutions/{i}"; post(x, f"{p}/join", x.u2, 400, role="teacher", department="Chess"); assert post(x, f"{p}/join", x.u2, role="teacher", department="Music")["state"] == "asked"
    with SessionLocal() as db: assert X.belongs(db, x.ids[1]) == []
    post(x, f"{p}/members/{x.ids[1]}", x.u2, 404, state="in"); post(x, f"{p}/members/{x.ids[1]}", x.u, state="in")
    with SessionLocal() as db: assert X.belongs(db, x.ids[1]) == [{"id": i, "kind": "college", "role": "teacher", "department": "Music"}]; from app import people_groups as PG; assert PG.any_of(db, x.ids[1], [f"teacher:{i}", f"student:{i}", f"college:{i}"]) == {f"teacher:{i}", f"college:{i}"}; cid = db.get(M.KV, (X.NS, i)).value["college"]; db.add(M.KV(ns=C.PROOF, key=f"{x.ids[2]}:{cid}", value={"by": x.ids[2], "college": cid})); db.commit()
    assert post(x, f"{p}/join", x.u3, role="student")["state"] == "in"; post(x, f"{p}/members/{x.ids[2]}", x.u, state="out"); post(x, f"{p}/leave", x.u3); post(x, f"{p}/join", x.u3, 403, role="student")      # put out stays out
    post(x, f"{p}/leave", x.u2); assert ok(x.c.get(f"{p}/members?state=in", headers=x.u))["items"] == []

def test_the_report_hides_small_groups(t):
    x = t; i = opened(x)
    with SessionLocal() as db: db.add_all([M.KV(ns=X.MEMBER, key=f"{i}:t{n}", value={"by": f"t{n}", "role": "student" if n < 37 else "teacher", "department": "", "state": "in", "at": M.now_ms()}) for n in range(45)]); db.commit()
    r = ok(x.c.get(f"/institutions/{i}/report", headers=x.u)); assert r["people"] == 40 and r["roles"] == {"student": 30, "teacher": None}; ok(x.c.get(f"/institutions/{i}/report", headers=x.u2), 404)

def test_under_18_needs_the_switch_and_a_parent(t, monkeypatch):
    x = t; i = opened(x); p, me = f"/institutions/{i}", x.ids[1]; age(me, f"{__import__('datetime').date.today().year - 15}-01-01", True); g = "/me/guardian-consent"; who = {"name": "Asha Rao", "email": "parent@example.com"}
    post(x, f"{p}/join", x.u2, 403, role="student"); monkeypatch.setitem(BASE["features"], "institutionMinors", True); assert post(x, f"{p}/join", x.u2, 403, role="student")["detail"]["code"] == "parent"; post(x, f"{p}/join", x.u2, 403, role="teacher")
    code = post(x, g, x.u2, **who)["demoCode"]; post(x, f"{g}/verify", x.u2, code=code); post(x, f"{p}/join", x.u2, 403, role="student")      # a yes for the account is none for studies
    code = post(x, g, x.u2, **who, purpose="studies")["demoCode"]; post(x, f"{g}/verify", x.u2, 400, code=f"{(int(code) + 1) % 10**6:06d}", purpose="studies"); assert post(x, f"{g}/verify", x.u2, code=code, purpose="studies")["studies"]["status"] == "granted"
    post(x, f"{p}/join", x.u2, role="student"); post(x, f"{p}/members/{me}", x.u, state="in"); assert "under" not in str(ok(x.c.get(f"{p}/members?state=in", headers=x.u))).lower()      # the administrators aren't told an age
    r = post(x, f"{g}/take-back", x.u2); assert r["status"] == "granted" and r["studies"]["status"] == "revoked" and ok(x.c.get(f"{p}/members?state=in", headers=x.u))["items"] == []; post(x, f"{p}/join", x.u2, 403, role="student")

def test_a_parents_no_for_the_account_ends_studies_too(t, monkeypatch):
    x = t; monkeypatch.setitem(BASE["features"], "institutionMinors", True); age(x.ids[1], f"{__import__('datetime').date.today().year - 15}-01-01", True)
    with SessionLocal() as db: db.add(M.KV(ns="guardian", key=x.ids[1], value={"status": "granted", "studies": {"status": "granted"}})); db.commit(); assert X.minor_ok(db, db.get(M.User, x.ids[1]))
    r = post(x, "/me/guardian-consent/take-back", x.u2, purpose="account"); assert r["status"] == r["studies"]["status"] == "revoked"; post(x, "/me/guardian-consent/take-back", x.u, 400)

def test_erasing_the_one_who_asked_keeps_the_place(t):
    x = t; i = opened(x)
    with SessionLocal() as db: X.erase(db, x.ids[0]); db.commit(); v = db.get(M.KV, (X.NS, i)).value; assert v["state"] == "yes" and v["asker"] is None and v["admins"] == []

def test_the_search_bar_opens_a_college_by_its_number(t, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adminFindById", True); from app.cache import cache; cache.clear()
    i = post(t, "/institutions", t.u, **NEW)["id"]; r = ok(t.c.get("/admin/exact", params={"q": i}, headers=t.a))["items"]
    assert [(x["id"], x["desk"], x["title"]) for x in r] == [(i, "campus", "Goa College of Arts, Panaji")]
