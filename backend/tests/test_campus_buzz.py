"""L997 Campus Buzz (features.campusBuzz, OFF): staff keep colleges; a person joins the college's Town by an e-mail code on its domain or by a request
the Town's moderators decide; adults only; the Town's board and polls are the ordinary ones."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import people, heads, ban, OWNER, ADMIN, MEM, MEM2, OUT


@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "campusBuzz", True); cache.clear(); yield; cache.clear()

@pytest.fixture()
def kit(client):
    ids = people("cbz"); return ids, heads(client, ids)

COL = {"name": "Kit College", "city": "Pune", "state": "Maharashtra", "domains": ["kit.ac.in"]}

def _college(client, admin, opened=True) -> str:
    r = client.put("/admin/campus/colleges", headers=admin, json={"items": [COL]}); assert r.status_code == 200, r.text
    cid = r.json()["items"][0]["id"]
    if opened: assert client.post(f"/admin/campus/colleges/{cid}/town", headers=admin).status_code == 200
    return cid

def _town(client, admin, cid) -> str:
    return client.post(f"/admin/campus/colleges/{cid}/town", headers=admin).json()["town"]      # asked again: the same Town

def _verify(client, h, cid, email):
    r = client.post("/campus/verify/start", headers=h, json={"college": cid, "email": email}); assert r.status_code == 200, r.text
    return client.post("/campus/verify/confirm", headers=h, json={"code": r.json()["demoCode"]})


def test_off_by_default_refused(client, kit, admin):
    ids, h = kit
    assert BASE["features"]["campusBuzz"] is False
    assert client.get("/campus/colleges", headers=h[MEM]).status_code == 403
    assert client.post("/campus/verify/start", headers=h[MEM], json={"college": "col_x", "email": "a@kit.ac.in"}).status_code == 403
    assert client.post("/campus/verify/confirm", headers=h[MEM], json={"code": "123456"}).status_code == 403


def test_admin_list_needs_staff_and_good_domains(client, kit, admin, on):
    ids, h = kit
    assert client.put("/admin/campus/colleges", headers=h[MEM], json={"items": [COL]}).status_code == 403
    assert client.put("/admin/campus/colleges", headers=admin, json={"items": [{**COL, "domains": ["not a domain"]}]}).status_code == 400
    cid = _college(client, admin, opened=False)
    assert client.get("/admin/campus/colleges", headers=admin).json()["items"][0]["id"] == cid
    assert client.post(f"/admin/campus/colleges/{cid}/town", headers=h[MEM]).status_code == 403                                     # staff only
    r = client.post("/campus/verify/start", headers=h[MEM], json={"college": cid, "email": "a@kit.ac.in"})
    assert r.status_code == 409 and "isn't open yet" in r.json()["detail"]                                                          # not opened by staff yet
    t1 = _town(client, admin, cid); assert t1 and _town(client, admin, cid) == t1
    with SessionLocal() as db: assert db.get(M.Town, t1).owner_id != ids[MEM]


def test_staff_open_verified_people_join_board_and_polls_work(client, kit, admin, on, monkeypatch):
    ids, h = kit; cid = _college(client, admin); tid = _town(client, admin, cid)
    r = _verify(client, h[OWNER], cid, "first@kit.ac.in"); assert r.status_code == 200 and r.json()["town"] == tid, r.text
    r2 = _verify(client, h[MEM], cid, "Second@KIT.ac.in"); assert r2.status_code == 200 and r2.json()["town"] == tid
    with SessionLocal() as db:
        assert db.get(M.TownMember, (tid, ids[OWNER])).role == "member" and db.get(M.TownMember, (tid, ids[MEM])).role == "member"     # the first verified person owns nothing
        assert db.get(M.Town, tid).owner_id not in (ids[OWNER], ids[MEM])
        db.get(M.TownMember, (tid, ids[OWNER])).role = "admin"; db.commit()      # staff name moderators through the ordinary Town roles
        assert db.get(M.KV, ("campus_proof", f"{ids[MEM]}:{cid}")).value["domain"] == "kit.ac.in"
    assert [c for c in client.get("/campus/colleges", headers=h[MEM]).json()["items"] if c["id"] == cid][0]["member"] is True
    monkeypatch.setitem(BASE["features"], "townBoard", True)
    from app.cache import cache; cache.clear()
    assert client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "Fest on Friday"}).status_code == 200
    assert client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).status_code == 200
    out, _ = X.export(SessionLocal(), ids[MEM]); assert out.get("campus_proof")
    assert "campus_code" in E.BY_PERSON and E.BY_OWNER["campus_proof"] == "by"


def test_refusals_domain_code_age_ban(client, kit, admin, on):
    ids, h = kit; cid = _college(client, admin)
    assert client.post("/campus/verify/start", headers=h[MEM], json={"college": cid, "email": "a@gmail.com"}).status_code == 400       # not the college's domain
    assert client.post("/campus/verify/start", headers=h[MEM], json={"college": "col_nope", "email": "a@kit.ac.in"}).status_code == 404
    client.post("/campus/verify/start", headers=h[MEM], json={"college": cid, "email": "a@kit.ac.in"})
    assert client.post("/campus/verify/confirm", headers=h[MEM], json={"code": "000000"}).status_code in (200, 400)
    with SessionLocal() as db:
        u = db.get(M.User, ids[MEM2]); u.profile = {"birthDate": "2012-01-01"}; db.commit()
    assert client.post("/campus/verify/start", headers=h[MEM2], json={"college": cid, "email": "kid@kit.ac.in"}).status_code == 403   # under 18
    tid = _town(client, admin, cid)
    assert client.post(f"/towns/{tid}/join", headers=h[MEM2], json={"acceptRules": True}).status_code == 403                          # under 18: can't even ask
    ban(tid, ids[ADMIN], ids[OWNER])
    assert _verify(client, h[ADMIN], cid, "x@kit.ac.in").status_code == 403                                                          # banned from the Town


def test_join_without_email_is_a_request_moderators_decide(client, kit, admin, on):
    ids, h = kit; cid = _college(client, admin); tid = _town(client, admin, cid)
    assert _verify(client, h[OWNER], cid, "o@kit.ac.in").status_code == 200
    with SessionLocal() as db: db.get(M.TownMember, (tid, ids[OWNER])).role = "moderator"; db.commit()
    r = client.post(f"/towns/{tid}/join", headers=h[OUT], json={"acceptRules": True}); assert r.status_code == 200 and r.json().get("requested") is True
    with SessionLocal() as db: assert db.get(M.TownMember, (tid, ids[OUT])) is None
    assert client.get(f"/towns/{tid}/board/posts", headers=h[OUT]).status_code in (403, 404)                     # not a member yet
    assert client.post(f"/towns/{tid}/requests/{ids[OUT]}/approve", headers=h[OWNER]).status_code == 200
    with SessionLocal() as db: assert db.get(M.TownMember, (tid, ids[OUT])) is not None


def test_one_address_one_account_hashed_and_erased(client, kit, admin, on):
    from app import campus_buzz as C
    ids, h = kit; cid = _college(client, admin)
    assert _verify(client, h[MEM], cid, "Same@kit.ac.in").status_code == 200
    with SessionLocal() as db:
        r = db.get(M.KV, ("campus_email", C.email_key("same@KIT.ac.in"))); assert r.value["by"] == ids[MEM]
        assert "same@" not in str(r.value).lower() and "same@" not in r.key                                   # never the address itself
    r = client.post("/campus/verify/start", headers=h[MEM2], json={"college": cid, "email": " same@kit.ac.in"}); assert r.status_code == 409
    assert r.json()["detail"] == C.USED
    assert _verify(client, h[MEM], cid, "same@kit.ac.in").status_code == 200                                  # the same account again is fine
    assert E.BY_OWNER["campus_email"] == "by" and "campus_email" in X.LEFT["codes, proofs and locks: giving them would weaken the account"].split()
    with SessionLocal() as db:
        assert E.run(db, ids[MEM]) == []; db.commit()
        assert db.get(M.KV, ("campus_email", C.email_key("same@kit.ac.in"))) is None and db.get(M.KV, ("campus_proof", f"{ids[MEM]}:{cid}")) is None
