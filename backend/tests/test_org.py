"""HGV2-04 organisation workspace: legal ids (CIN/Udyam/GSTIN check digit), invitations only, seats, roles, departments,
verification desk, and the seat that unlocks Organisation mode (#152)."""
from app.routes_org import gstin_ok, _GST_CHARS
from tests.conftest import login
from tests.test_v4 import upload
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

def gstin(body14: str) -> str:
    total = 0
    for i, ch in enumerate(body14):
        v = _GST_CHARS.index(ch) * (2 if i % 2 else 1); total += v // 36 + v % 36
    return body14 + _GST_CHARS[(36 - total % 36) % 36]

GST = gstin("33ABCDE1234F1Z")
LEGAL = {"legalName": "Shopkart Private Limited", "address": "12 Main Road, Dharmapuri, Tamil Nadu 636701", "gstin": GST, "cin": "U72900TN2020PTC123456"}

def biz(client, admin, h):
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    assert client.post("/business/account", json={"businessName": "Shopkart", "email": "a@b.co", "category": "tech"}, headers=h).status_code == 200

def me(client, h): return client.get("/me", headers=h).json()


def test_gstin_check_digit():
    assert gstin_ok(GST) and not gstin_ok(GST[:-1] + ("A" if GST[-1] != "A" else "B")) and not gstin_ok("33ABCDE1234F1Z")

def test_workspace_invite_accept_and_org_mode(client, admin, riya):
    assert client.get("/org", headers=riya).status_code == 404
    biz(client, admin, riya)
    assert client.put("/org/legal", headers=riya, json={**LEGAL, "gstin": GST[:-1] + "0" if GST[-1] != "0" else GST[:-1] + "1"}).status_code == 400
    o = client.put("/org/legal", headers=riya, json=LEGAL).json(); assert o["myRole"] == "owner" and o["legal"]["gstin"] == GST
    client.put("/org/departments", headers=riya, json={"departments": ["Engineering", "engineering", "Sales"]})
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post("/org/members", headers=riya, json={"handle": me(client, u1)["handle"], "role": "manager", "department": "Ops"}).status_code == 400
    o = client.post("/org/members", headers=riya, json={"handle": me(client, u1)["handle"], "role": "manager", "department": "Engineering"}).json()
    assert len(o["invites"]) == 1 and len(o["members"]) == 1                      # invited, not added
    assert client.get("/org", headers=u1).status_code == 404
    inv = client.get("/org/invites", headers=u1).json()["items"]; assert inv[0]["role"] == "manager"
    assert client.post(f"/org/invites/{o['orgId']}/accept", headers=u1).json()["status"] == "accepted"
    v = client.get("/org", headers=u1).json(); assert v["myRole"] == "manager" and v["invites"] == []
    assert client.put("/org/legal", headers=u1, json=LEGAL).status_code == 403    # managers can't edit legal
    # organisation mode needs a VERIFIED org
    assert client.put("/me/account-mode", headers=u1, json={"mode": "organisation"}).status_code == 403
    ev = upload(client, riya, "gst.png", PNG)["url"]
    client.post("/org/verify", headers=riya, json={"evidence": [ev]})
    assert client.get("/admin/orgs", headers=admin).json()["items"][0]["orgId"] == o["orgId"]
    assert client.post(f"/admin/orgs/{o['orgId']}/verify", headers=admin, json={"decision": "verified", "note": "GST certificate checked"}).status_code == 200
    assert client.put("/me/account-mode", headers=u1, json={"mode": "organisation"}).json()["mode"] == "organisation"
    # changing legal details drops verification; removal drops the seat and the mode
    assert client.put("/org/legal", headers=riya, json={**LEGAL, "address": "99 New Street, Salem, Tamil Nadu 636001"}).json()["verification"]["status"] == "none"
    client.delete(f"/org/members/{me(client, u1)['id']}", headers=riya)
    assert client.get("/me/account-mode", headers=u1).json()["mode"] == "general" and client.get("/org", headers=u1).status_code == 404

def test_seats_and_roles(client, admin, riya):
    biz(client, admin, riya); oid = client.put("/org/legal", headers=riya, json=LEGAL).json()["orgId"]
    assert client.put(f"/admin/orgs/{oid}/seats", headers=admin, json={"seats": 2, "reason": "trial plan"}).status_code == 200
    h1, h2 = (me(client, login(client, f"u{i}@demo.vibeloop.app"))["handle"] for i in (1, 2))
    assert client.post("/org/members", headers=riya, json={"handle": h1, "role": "admin"}).status_code == 200
    assert client.post("/org/members", headers=riya, json={"handle": h2, "role": "member"}).status_code == 409   # 2 seats: owner + 1 invite
    assert client.post(f"/admin/orgs/{oid}/verify", headers=admin, json={"decision": "verified", "note": "xyz"}).status_code == 404   # nothing pending
    assert client.get("/admin/orgs", headers=riya).status_code == 403


def test_parallel_invites_respect_seat_limit(client, admin, riya):
    import concurrent.futures as cf
    biz(client, admin, riya); oid = client.put("/org/legal", headers=riya, json=LEGAL).json()["orgId"]
    client.put(f"/admin/orgs/{oid}/seats", headers=admin, json={"seats": 3, "reason": "small plan"})
    hs = [me(client, login(client, f"u{i}@demo.vibeloop.app"))["handle"] for i in range(1, 7)]
    with cf.ThreadPoolExecutor(6) as ex:
        codes = list(ex.map(lambda h: client.post("/org/members", headers=riya, json={"handle": h, "role": "member"}).status_code, hs))
    assert codes.count(200) == 2 and set(codes) <= {200, 409}, codes     # owner + 2 invites = 3 seats

def test_no_business_needs_gst_cin_or_udyam(client, admin, riya):
    """Owner's rule: never mandatory. A shop with only an address gets verified, and is found in its state."""
    biz(client, admin, riya); plain = {"legalName": "Riya Tailors", "address": "4 Car Street, Salem, Tamil Nadu 636001"}
    o = client.put("/org/legal", headers=riya, json=plain); assert o.status_code == 200, o.text
    assert client.post("/org/verify", headers=riya, json={"note": "hi"}).status_code == 400
    assert client.post("/org/verify", headers=riya, json={"note": "The shop is next to the bus stand, ring the bell"}).status_code == 200
    assert client.post(f"/admin/orgs/{o.json()['orgId']}/verify", headers=admin, json={"decision": "verified", "note": "Shop seen"}).status_code == 200
    found = lambda st: [(x["name"], x["state"]) for x in client.get(f"/companies?state={st}", headers=riya).json()["items"]]
    assert ("Shopkart", "TN") in found("TN") and not found("KL")
    assert client.put("/org/legal", headers=riya, json=plain).json()["verification"]["status"] == "verified"      # the same details again


def test_default_seats_from_setting(client, admin):
    from app.db import SessionLocal
    from app.routes_org import default_seats
    from tests.test_trust_safety import cfg
    with SessionLocal() as db: assert default_seats(db) == 5
    try:
        cfg(client, admin, {"limits": {"orgDefaultSeats": 12}})
        with SessionLocal() as db: assert default_seats(db) == 12
    finally: cfg(client, admin, {"limits": {"orgDefaultSeats": 5}})
