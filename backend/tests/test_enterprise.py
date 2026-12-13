"""LoopVib for Enterprise part 1: off means 404 everywhere; a company never sees another's; a scoped person sees only their part; a file is saved whole or not at all."""
import csv, io
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A
from app.brands import Brand
from app.db import SessionLocal
from app.enterprise_models import EntActivity, EntBranch, EntCompany
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("enterprise", "entBulkSetup", "entRequestForm", "adsManager", "ads")


@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)

ASK = {"companyName": "Nila Foods Group", "type": "food", "brands": 3, "branches": 84, "email": "boss@nila.example"}

def open_company(c, admin, h, name="Nila Foods Group"):
    r = c.post("/ent/requests", json={**ASK, "companyName": name}, headers=h); assert r.status_code == 200, r.text
    d = c.post(f"/admin/ent/requests/{r.json()['id']}", json={"decision": "approve"}, headers=admin); assert d.status_code == 200, d.text
    return d.json()["companyId"]

def brand(cid, name):
    with SessionLocal() as db: b = Brand(name=name, slug=name.lower().replace(" ", "-") + cid[-4:], ownership="external", advertiser_id=cid); db.add(b); db.commit(); return b.id

def member(c, owner, email, role):
    h = login(c, email); me = c.get("/me", headers=h).json()
    r = c.post("/org/members", json={"handle": me["handle"], "role": role}, headers=owner); assert r.status_code == 200, r.text
    org = c.get("/org/invites", headers=h).json()["items"][0]["orgId"]; assert c.post(f"/org/invites/{org}/accept", headers=h).status_code == 200
    return h, me["id"]

def rows(*r): return "code,name,brand,zone,lat,lng\n" + "\n".join(r)
ROUTES = [("GET", p) for p in ("me", "dashboard", "brands", "branches", "branches.csv", "batches", "people", "activity", "requests/mine")] + [("POST", "requests"), ("POST", "branches"), ("POST", "branches/check"), ("POST", "branches/import"), ("POST", "batches/x/undo"), ("PUT", "branches/x"), ("PUT", "settings"), ("PUT", "people/x/scope")]
BODY = {"requests": ASK, "branches": {"code": "A", "name": "Aa", "brandId": "x"}, "branches/x": {"code": "A", "name": "Aa", "brandId": "x"}, "branches/check": {"csv": "x"}, "branches/import": {"csv": "x", "idem": "aaaaaaaa"}, "settings": {}, "people/x/scope": {}}


def test_off_means_404_everywhere(client, admin, riya, on, monkeypatch):
    from app.config_resolver import BASE
    cid = open_company(client, admin, riya); monkeypatch.setitem(BASE["features"], "enterprise", False)
    for m, p in ROUTES: assert client.request(m, f"/ent/{p}", json=BODY.get(p), headers=riya).status_code == 404, p
    for m, p, b in (("GET", "requests", None), ("GET", "companies", None), ("GET", f"companies/{cid}", None), ("PUT", f"companies/{cid}", {"reason": "abc"}), ("POST", f"companies/{cid}/freeze", {"reason": "abc"}), ("GET", "templates", None), ("POST", "requests/x", {"decision": "approve"})):
        assert client.request(m, f"/admin/ent/{p}", json=b, headers=admin).status_code == 404, p
    monkeypatch.setitem(BASE["features"], "enterprise", True); assert client.get("/ent/me", headers=riya).status_code == 200
    client.put(f"/admin/ent/companies/{cid}", json={"features": {"panel": False}, "reason": "not yet"}, headers=admin)
    for m, p in ROUTES:
        if not p.startswith("requests"): assert client.request(m, f"/ent/{p}", json=BODY.get(p), headers=riya).status_code == 404, p


def test_request_needs_staff_and_opens_one_panel(client, admin, riya, on):
    assert client.get("/ent/me", headers=riya).status_code == 404
    r = client.post("/ent/requests", json=ASK, headers=riya).json(); assert r["status"] == "new"
    assert client.post("/ent/requests", json=ASK, headers=riya).status_code == 409 and client.get("/admin/ent/requests", headers=riya).status_code == 403
    u = f"/admin/ent/requests/{r['id']}"
    assert client.post(u, json={"decision": "reject"}, headers=admin).status_code == 400                       # a refusal says why
    assert client.post(u, json={"decision": "more", "note": "Send the GSTIN"}, headers=admin).json()["status"] == "more"
    assert client.post("/ent/requests", json=ASK, headers=riya).json()["id"] == r["id"]                          # the same request, answered
    cid = client.post(u, json={"decision": "approve"}, headers=admin).json()["companyId"]
    assert client.post(u, json={"decision": "approve"}, headers=admin).status_code == 409 and client.post("/ent/requests", json=ASK, headers=riya).status_code in (409, 429)
    me = client.get("/ent/me", headers=riya).json(); assert me["company"]["id"] == cid and me["role"] == "owner" and "branches" in me["sections"] and "payments" not in me["sections"]
    with SessionLocal() as db: assert db.get(A.Advertiser, cid).status == "pending" and db.get(EntCompany, cid).limits["monthlySpend"] == 0      # no ads and no spending by themselves


def test_file_is_checked_then_saved_whole_once_and_undone(client, admin, riya, on):
    cid = open_company(client, admin, riya); b = brand(cid, "Nila Kitchen"); p = "/ent/branches"
    bad = rows("N1,North 01,nila kitchen,North,13.1,80.2", "N1,Again,Nila Kitchen,North,,", "S7,South,Dosa Dey,South,,", "X,Far,Nila Kitchen,,99,10", "Y,Half,Nila Kitchen,,13.1,")
    r = client.post(f"{p}/check", json={"csv": bad}, headers=riya).json(); assert r["ready"] == 1 and [x["error"] for x in r["rows"]][1:3] == ["Same code as row 1", "Brand not found"]
    assert client.post(f"{p}/import", json={"csv": bad, "idem": "first-file"}, headers=riya).status_code == 400 and client.get(p, headers=riya).json()["items"] == []
    good = rows("N1,North 01,Nila Kitchen,North,13.1,80.2", f"N2,=1+1,{b},South,,"); a = client.post(f"{p}/import", json={"csv": good, "idem": "second-file"}, headers=riya).json()
    assert a["saved"] == 2 and client.post(f"{p}/import", json={"csv": good, "idem": "second-file"}, headers=riya).json() == a and len(client.get(p, headers=riya).json()["items"]) == 2
    out = list(csv.DictReader(io.StringIO(client.get(f"{p}.csv", headers=riya).text))); assert {x["name"] for x in out} == {"North 01", "'=1+1"}
    assert client.post(f"{p}/check", json={"csv": client.get(f"{p}.csv", headers=riya).text}, headers=riya).json()["rows"][0]["error"] == "You already have a branch with this code"
    assert client.post(f"/ent/batches/{a['batchId']}/undo", headers=riya).json() == {"undone": True} and client.get(p, headers=riya).json()["items"] == []
    client.put(f"/admin/ent/companies/{cid}", json={"limits": {"branches": 1}, "reason": "small plan"}, headers=admin)
    assert client.post(f"{p}/import", json={"csv": good, "idem": "third-file"}, headers=riya).status_code == 409
    assert client.post(f"{p}/check", json={"csv": "code,name,brand\n" + "\n".join(f"{i},Shop {i},x" for i in range(2001))}, headers=riya).status_code == 413
    for x in ("", "name,brand\na,b", "code,name,brand,code\n1,a,b,2", 'code,name,brand\n"1,a,b'): assert client.post(f"{p}/check", json={"csv": x}, headers=riya).status_code in (400, 422), x


def test_one_company_never_reaches_another(client, admin, riya, on):
    cid = open_company(client, admin, riya); b1 = brand(cid, "Nila Kitchen"); h2 = login(client, "u5@demo.vibeloop.app"); c2 = open_company(client, admin, h2, "Blue Door Stays"); b2 = brand(c2, "Blue Door")
    assert client.get("/business/account", headers=riya).json()["needsBrand"] is True      # the campaign form asks for the brand first
    mk = lambda h, b, code="A": client.post("/ent/branches", json={"code": code, "name": "Shop one", "brandId": b}, headers=h)      # noqa: E731
    one = mk(riya, b1).json(); two = mk(h2, b2).json()
    assert mk(riya, b2, "B").status_code == 400                                                                    # somebody else's brand doesn't exist here
    assert client.put(f"/ent/branches/{two['id']}", json={"code": "Z", "name": "Taken", "brandId": b1}, headers=riya).status_code == 404
    assert client.post("/ent/branches/import", json={"csv": rows(f"C,Mine,{b1},,,", f"D,Theirs,{b2},,,"), "idem": "mixed-file"}, headers=riya).status_code == 400
    bt = client.post("/ent/branches/import", json={"csv": rows(f"C,Mine,{b1},,,"), "idem": "mine-file"}, headers=riya).json()["batchId"]
    assert client.post(f"/ent/batches/{bt}/undo", headers=h2).status_code == 404
    assert [x["id"] for x in client.get("/ent/branches", headers=h2).json()["items"]] == [two["id"]] and client.get(f"/ent/branches?cursor={one['id']}", headers=h2).status_code == 400
    assert one["id"] not in client.get("/ent/branches.csv", headers=h2).text and client.get(f"/ent/branches?brand={b1}", headers=h2).json()["items"] == []
    _, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager")
    assert client.put(f"/ent/people/{uid}/scope", json={}, headers=h2).status_code == 404
    for s in ({"brandIds": [b2]}, {"branchIds": [two["id"]]}): assert client.put(f"/ent/people/{uid}/scope", json=s, headers=riya).status_code == 404
    with SessionLocal() as db: assert {a.company_id for a in db.scalars(select(EntActivity).where(EntActivity.target == two["id"]))} == {c2}


def test_a_scoped_person_sees_their_part_only(client, admin, riya, on):
    cid = open_company(client, admin, riya); b1, b2 = brand(cid, "Nila Kitchen"), brand(cid, "Chai Corner")
    client.post("/ent/branches/import", json={"csv": rows(f"A,North A,{b1},North,,", f"B,South A,{b1},South,,", f"C,North C,{b2},North,,"), "idem": "three-rows"}, headers=riya)
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager"); see = lambda: {x["code"] for x in client.get("/ent/branches", headers=h).json()["items"]}      # noqa: E731
    sc = f"/ent/people/{uid}/scope"; whole = {"all": True}
    assert see() == set() and client.get("/ent/brands", headers=h).json()["items"] == [] and client.get("/business/account", headers=h).status_code == 403      # nothing saved yet: nothing
    assert client.post("/ent/branches", json={"code": "Q", "name": "Too early", "brandId": b1}, headers=h).status_code == 400
    assert client.put(sc, json={**whole, "zones": ["North"]}, headers=riya).status_code == 400 and client.put(sc, json=whole, headers=riya).status_code == 200
    assert see() == {"A", "B", "C"} and client.get("/business/account", headers=h).status_code == 200
    assert client.put(sc, json={}, headers=riya).status_code == 200 and see() == set()      # empty lists never mean everything
    assert client.put(f"/ent/people/{uid}/scope", json={"brandIds": [b1], "zones": ["North"]}, headers=riya).status_code == 200
    assert see() == {"A"} and client.get("/ent/dashboard", headers=h).json()["branches"] == 1 and [x["id"] for x in client.get("/ent/brands", headers=h).json()["items"]] == [b1]
    for p in ("/business/account", "/business/campaigns", "/business/brands"): assert client.get(p, headers=h).status_code == 403, p      # the whole business is closed to them
    assert client.put(f"/ent/people/{uid}/scope", json={}, headers=h).status_code == 403 and client.get("/ent/people", headers=h).status_code == 403 and client.get("/ent/activity", headers=h).status_code == 403
    for b, z, code in ((b2, "North", 400), (b1, "South", 400), (b1, "North", 200)): assert client.post("/ent/branches", json={"code": f"N{b}{z}"[:40], "name": "New one", "brandId": b, "zone": z}, headers=h).status_code == code, (b, z)
    for m, p in (("GET", "/org"), ("PUT", "/org/departments"), ("GET", "/business/wallet/auto-topup"), ("GET", "/business/glow-settings")): assert client.request(m, p, json={"departments": []}, headers=h).status_code in (403, 404), p
    client.put(f"/org/members/{uid}", json={"role": "admin"}, headers=riya); assert see() >= {"A", "B", "C"}
    client.put(f"/org/members/{uid}", json={"role": "analyst"}, headers=riya); assert see() == set()      # an admin made something else starts with nothing
    client.put(f"/org/members/{uid}", json={"role": "campaign_manager"}, headers=riya); client.put(sc, json={"brandIds": [b1], "zones": ["North"]}, headers=riya)
    other = next(x for x in client.get("/ent/branches", headers=riya).json()["items"] if x["code"] == "C")
    assert client.put(f"/ent/branches/{other['id']}", json={"code": "C", "name": "Hm hm", "brandId": b1}, headers=h).status_code == 404
    did = client.delete(f"/org/members/{uid}", headers=riya); assert did.status_code == 200 and client.get("/ent/me", headers=h).status_code == 404      # removed: the next request already fails


def test_freeze_stops_spending_and_closing_takes_two_steps(client, admin, riya, on):
    from app import routes_ad_billing as BILL
    from app.routes_advertisers import wallet_add
    cid = open_company(client, admin, riya); u = f"/admin/ent/companies/{cid}"; now = M.now_ms()
    with SessionLocal() as db: c = db.get(EntCompany, cid); c.limits = {**c.limits, "monthlySpend": 1000}; wallet_add(db, cid, "topup", 50000, "t:1"); db.commit(); assert BILL.can_spend(db, cid, 100, now) == 100
    assert client.post(f"{u}/close", json={"reason": "leaving"}, headers=admin).status_code == 409
    assert client.post(f"{u}/freeze", json={"reason": "unpaid bill"}, headers=admin).json()["status"] == "frozen"
    with SessionLocal() as db: assert BILL.can_spend(db, cid, 100, now) == 0
    assert client.get("/ent/me", headers=riya).json()["sections"] == [] and client.get("/ent/branches", headers=riya).status_code == 403
    assert client.post("/business/campaigns", json={}, headers=riya).status_code in (403, 422) and client.get("/business/account", headers=riya).status_code == 200
    assert client.post(f"{u}/close", json={"reason": "leaving"}, headers=admin).status_code == 200 and client.get("/ent/me", headers=riya).status_code == 404
    assert client.post(f"{u}/resume", json={"reason": "back again"}, headers=admin).status_code == 409


def test_only_staff_change_a_company(client, admin, riya, on):
    cid = open_company(client, admin, riya); u = f"/admin/ent/companies/{cid}"
    assert client.put(u, json={"features": {"hush": True}, "reason": "me"}, headers=riya).status_code in (403, 422) and client.put(u, json={"features": {"hush": True}, "reason": "myself"}, headers=riya).status_code == 403
    assert client.put(u, json={"features": {"nope": True}, "reason": "typo"}, headers=admin).status_code == 400
    for l in ({"branches": 0}, {"monthlySpend": -1}, {"x": 1}): assert client.put(u, json={"limits": l, "reason": "bad number"}, headers=admin).status_code == 422, l
    r = client.put(u, json={"features": {"rji": True}, "limits": {"monthlySpend": 500000, "people": 7}, "contract": {"endAt": 1830000000000, "po": "PO-1"}, "reason": "signed"}, headers=admin).json()
    assert r["features"]["rji"] and r["limits"]["monthlySpend"] == 500000 and client.get("/ent/people", headers=riya).json()["seats"] == 7
    t = client.put("/admin/ent/templates/travel", json={"features": ["panel"], "radiusM": 900, "limits": {"brands": 2}, "reason": "simple"}, headers=admin).json(); assert t["features"] == ["panel"] and t["limits"]["brands"] == 2
    for l in ({"monthlySpend": 100}, {"approvalAbove": 100}): assert client.put("/admin/ent/templates/travel", json={"features": ["panel"], "radiusM": 900, "limits": l, "reason": "simple"}, headers=admin).status_code == 400      # money never comes in through a template


def test_two_files_at_once_never_pass_the_limit(client, admin, riya, on):
    from concurrent.futures import ThreadPoolExecutor
    cid = open_company(client, admin, riya); b = brand(cid, "Nila Kitchen"); client.put(f"/admin/ent/companies/{cid}", json={"limits": {"branches": 5}, "reason": "small plan"}, headers=admin)
    go = lambda i: client.post("/ent/branches", json={"code": f"P{i}", "name": "Parallel", "brandId": b}, headers=riya).status_code      # noqa: E731
    with ThreadPoolExecutor(10) as ex: got = list(ex.map(go, range(20)))
    assert sorted(set(got)) == [200, 409] and got.count(200) == 5
    with SessionLocal() as db: assert len(list(db.scalars(select(EntBranch.id).where(EntBranch.company_id == cid)))) == 5


def test_someone_limited_gets_no_answer_about_the_whole_business(client, admin, riya, on):
    """Every GET of the app that needs no id, as a person with part of a company: none answers with the company's id or name outside /ent and what is theirs."""
    from app.main import app
    cid = open_company(client, admin, riya, "Zz Secret Holdings"); h, uid = member(client, riya, "u2@demo.vibeloop.app", "billing_manager")
    mine = ("/ent/", "/org/invites", "/me", "/notices", "/notifications", "/account")      # the panel itself, and the person's own invitation and messages
    paths = sorted({p for p, ops in app.openapi()["paths"].items() if "get" in ops and "{" not in p and p.startswith(("/business", "/org", "/boosts", "/bridge", "/rji/ads", "/hiring", "/jobs", "/media", "/company"))})
    assert len(paths) > 20
    for p in paths:
        if p.startswith(mine): continue
        r = client.get(p, headers=h); assert cid not in r.text and "Zz Secret" not in r.text, (p, r.status_code)


def test_a_frozen_company_is_not_topped_up_by_the_job(client, admin, riya, on, monkeypatch):
    from app import auto_topup as AT, sandbox
    from app.routes_advertisers import wallet
    from tests.test_auto_topup import money
    monkeypatch.setattr(sandbox, "enabled", lambda: True); money(client, admin, adAutoTopup=True); cid = open_company(client, admin, riya)
    with SessionLocal() as db: db.get(A.Advertiser, cid).status = "verified"; db.merge(M.KV(ns="autotopup", key=cid, value={"enabled": True, "thresholdPaise": 50000, "amountPaise": 200000, "monthlyCapPaise": 300000, "mandate": AT.new_mandate()})); db.commit()
    client.post(f"/admin/ent/companies/{cid}/freeze", json={"reason": "unpaid bill"}, headers=admin)
    with SessionLocal() as db: r = AT.run(db); assert r["topups"] == 0 and {"advertiser": cid, "reason": "company frozen"} in r["skipped"] and wallet(db, cid) == 0
    client.post(f"/admin/ent/companies/{cid}/resume", json={"reason": "paid now"}, headers=admin)
    with SessionLocal() as db: assert AT.run(db)["topups"] == 1 and wallet(db, cid) == 200000
