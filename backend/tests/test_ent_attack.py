"""Attacks on LoopVib for Enterprise: one account in two companies, an old part coming back, a person with part of a company on every write."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A
from app.brands import Brand
from app.db import SessionLocal
from app.enterprise_models import EntBatch, EntBranch, EntScope
from tests.conftest import login
from tests.test_enterprise import ASK, brand, member, on, open_company, rows      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def together(*fs):
    with ThreadPoolExecutor(len(fs)) as ex: return [f.result() for f in [ex.submit(x) for x in fs]]

def in_orgs(uid):
    with SessionLocal() as db: return [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == "org")) if uid in (r.value.get("members") or {})], bool(db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == uid)))


def test_one_person_never_ends_in_two_companies(client, admin, riya, on):      # noqa: F811
    h2 = login(client, "u5@demo.vibeloop.app"); c1, c2 = open_company(client, admin, riya), open_company(client, admin, h2, "Blue Door Stays")
    t = login(client, "u2@demo.vibeloop.app"); me = client.get("/me", headers=t).json()
    for _ in range(5):
        for h in (riya, h2): assert client.post("/org/members", json={"handle": me["handle"], "role": "analyst"}, headers=h).status_code == 200
        got = together(*[lambda c=c: client.post(f"/org/invites/{c}/accept", headers=t).status_code for c in (c1, c2)])
        assert sorted(got) == [200, 409], got
        orgs, _ = in_orgs(me["id"]); assert len(orgs) == 1
        other = c2 if orgs == [c1] else c1; assert client.post(f"/org/invites/{other}/decline", headers=t).status_code == 200
        did = client.delete(f"/org/members/{me['id']}", headers=t); assert did.status_code == 200 and in_orgs(me["id"])[0] == []


def test_joining_while_staff_open_their_own_company(client, admin, riya, on):      # noqa: F811
    c1 = open_company(client, admin, riya); t = login(client, "u2@demo.vibeloop.app"); me = client.get("/me", headers=t).json()
    rid = client.post("/ent/requests", json={**ASK, "companyName": "My own shop"}, headers=t).json()["id"]
    client.post("/org/members", json={"handle": me["handle"], "role": "analyst"}, headers=riya)
    got = together(lambda: client.post(f"/org/invites/{c1}/accept", headers=t).status_code, lambda: client.post(f"/admin/ent/requests/{rid}", json={"decision": "approve"}, headers=admin).status_code)
    orgs, own = in_orgs(me["id"]); assert sorted(got) == [200, 409] and (len(orgs) == 1) != own, (got, orgs, own)


def test_an_old_part_never_comes_back(client, admin, riya, on):      # noqa: F811
    cid = open_company(client, admin, riya); b = brand(cid, "Nila Kitchen"); client.post("/ent/branches", json={"code": "A", "name": "Shop one", "brandId": b}, headers=riya)
    for leave_as in ("self", "owner"):
        h, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager"); assert client.get("/ent/branches", headers=h).json()["items"] == []
        assert client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya).status_code == 200 and len(client.get("/ent/branches", headers=h).json()["items"]) == 1
        did = client.delete(f"/org/members/{uid}", headers=h if leave_as == "self" else riya); assert did.status_code == 200
        assert client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya).status_code == 404
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager")
    for _ in range(6):      # leaving at the same moment as the owner saves a part
        together(lambda: client.delete(f"/org/members/{uid}", headers=h), lambda: client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya))
        with SessionLocal() as db: assert db.get(EntScope, (cid, uid)) is None
        member(client, riya, "u2@demo.vibeloop.app", "campaign_manager")


def test_a_person_with_some_branches_writes_only_those(client, admin, riya, on):      # noqa: F811
    cid = open_company(client, admin, riya); b1, b2 = brand(cid, "Nila Kitchen"), brand(cid, "Chai Corner")
    client.post("/ent/branches/import", json={"csv": rows(f"A,North A,{b1},North,,", f"B,South A,{b1},South,,", f"C,North C,{b2},North,,"), "idem": "owner-file"}, headers=riya)
    bs = {x["code"]: x for x in client.get("/ent/branches", headers=riya).json()["items"]}; h, uid = member(client, riya, "u2@demo.vibeloop.app", "campaign_manager")
    assert client.put(f"/ent/people/{uid}/scope", json={"branchIds": [bs["A"]["id"]]}, headers=riya).status_code == 200
    put = lambda i, **k: client.put(f"/ent/branches/{bs[i]['id']}", json={"code": i, "name": "Changed", "brandId": bs[i]["brandId"], "zone": bs[i]["zone"], **k}, headers=h).status_code      # noqa: E731
    assert put("A") == 200 and put("A", brandId=b2) == 403 and put("A", zone="South") == 403 and put("B") == 404 and put("C") == 404 and put("A", code="B") == 409
    assert client.post("/ent/branches", json={"code": "N", "name": "New one", "brandId": b1, "zone": "North"}, headers=h).status_code == 400      # a new one would be outside their part
    assert client.post("/ent/branches/import", json={"csv": rows(f"N,New one,{b1},North,,"), "idem": "their-file"}, headers=h).status_code == 400
    with SessionLocal() as db: bt = db.scalar(select(EntBatch.id).where(EntBatch.company_id == cid))
    assert client.post(f"/ent/batches/{bt}/undo", headers=h).status_code == 404
    for q in (f"brand={b2}", "zone=South", "q=North C", f"cursor={bs['C']['id']}"): r = client.get(f"/ent/branches?{q}", headers=h); assert bs["C"]["id"] not in r.text and bs["B"]["id"] not in r.text, q
    r = client.get("/ent/branches", headers=h).json(); assert r["zones"] == ["North"] and len(r["items"]) == 1
    assert b2 not in client.get("/ent/dashboard", headers=h).text and b2 not in client.get("/ent/brands", headers=h).text
    seen = client.get("/ent/batches", headers=h).json()["items"]; again = client.post("/ent/branches/import", json={"csv": "x", "idem": "owner-file"}, headers=h)
    assert seen == [] and again.status_code != 200, ("someone with part of the company sees the files of others", seen, again.json())


def test_same_file_twice_at_once_is_saved_once(client, admin, riya, on):      # noqa: F811
    cid = open_company(client, admin, riya); b = brand(cid, "Nila Kitchen")
    go = lambda: client.post("/ent/branches/import", json={"csv": rows(*[f"K{i},Shop {i},{b},,," for i in range(20)]), "idem": "same-file"}, headers=riya)      # noqa: E731
    got = together(*[go] * 8); assert {r.status_code for r in got} == {200} and len({r.json()["batchId"] for r in got}) == 1
    with SessionLocal() as db: assert len(list(db.scalars(select(EntBranch.id).where(EntBranch.company_id == cid)))) == 20


def test_roles_decide_writes_and_frozen_stops_them(client, admin, riya, on):      # noqa: F811
    cid = open_company(client, admin, riya); b = brand(cid, "Nila Kitchen"); br = client.post("/ent/branches", json={"code": "A", "name": "Shop one", "brandId": b}, headers=riya).json()["id"]
    h, uid = member(client, riya, "u2@demo.vibeloop.app", "analyst"); client.put(f"/ent/people/{uid}/scope", json={"all": True}, headers=riya)
    one = {"code": "Z", "name": "Hm hm", "brandId": b}; csv = {"csv": rows(f"Q,Shop q,{b},,,"), "idem": "role-file"}
    W = [("POST", "/ent/branches", one), ("PUT", f"/ent/branches/{br}", one), ("POST", "/ent/branches/check", csv), ("POST", "/ent/branches/import", csv), ("GET", "/ent/batches", None), ("POST", "/ent/batches/x/undo", None), ("PUT", "/ent/settings", {}), ("PUT", f"/ent/people/{uid}/scope", {"all": True}), ("GET", "/ent/people", None)]
    for m, p, j in W: assert client.request(m, p, json=j, headers=h).status_code == 403, p
    client.post(f"/admin/ent/companies/{cid}/freeze", json={"reason": "unpaid bill"}, headers=admin)
    for m, p, j in W + [("GET", "/ent/branches.csv", None), ("GET", "/ent/activity", None), ("GET", "/ent/dashboard", None)]: assert client.request(m, p, json=j, headers=riya).status_code == 403, p
    for m, p, j in (("POST", "/business/brands", {"name": "After freeze"}), ("PUT", f"/business/brands/{b}", {"name": "After freeze"})): assert client.request(m, p, json=j, headers=riya).status_code == 403, p


def test_every_whole_business_page_is_closed_to_someone_limited(client, admin, riya, on):      # noqa: F811
    """All GETs without an id, for each money and lead role with a part saved: never the company's id or name."""
    from app.main import app
    cid = open_company(client, admin, riya, "Zz Secret Holdings"); b = brand(cid, "Nila Kitchen"); h, uid = member(client, riya, "u2@demo.vibeloop.app", "billing_manager")
    paths = sorted(p for p, v in app.openapi()["paths"].items() if "get" in v and "{" not in p and not p.startswith(("/ent/", "/admin", "/org/invites", "/me", "/notices", "/notifications", "/bootstrap", "/pro/home")))      # the last two: their own invitation and the id of where they work
    assert len(paths) > 200; leaks = []
    for role in ("billing_manager", "lead_operator"):
        assert client.put(f"/org/members/{uid}", json={"role": role}, headers=riya).status_code == 200 and client.put(f"/ent/people/{uid}/scope", json={"brandIds": [b]}, headers=riya).status_code == 200
        for p in paths if role == "billing_manager" else [x for x in paths if x.startswith(("/business", "/org", "/leads", "/lead"))]:
            try: r = client.get(p, headers=h)
            except Exception: continue
            if cid in r.text or "Zz Secret" in r.text: leaks.append((role, p, r.status_code))
    assert leaks == [], leaks
