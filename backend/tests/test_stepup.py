"""HGV2-05: step-up before export / staff changes (switchable), and scoped single-use 6-digit codes."""
import time, jwt
from app import seed, stepup
from app.config import JWT_SECRET
from tests.conftest import login
from tests.test_trust_safety import cfg


def stale(h):
    c = jwt.decode(h["Authorization"][7:], JWT_SECRET, ["HS256"]); c["iat"] = int(time.time()) - 3600
    return {"Authorization": "Bearer " + jwt.encode(c, JWT_SECRET, "HS256")}


def test_off_by_default_then_enforced(client, riya, admin):
    old = stale(riya)
    assert client.get("/me/export", headers=old).status_code == 200            # switch off: unchanged behaviour
    cfg(client, admin, {"security": {"stepUp": True}})
    assert client.get("/me/export", headers=riya).status_code == 200          # signed in < 5 min ago
    r = client.get("/me/export", headers=old)
    assert r.status_code == 401 and r.json()["detail"]["code"] == "step_up_required" and "password" in r.json()["detail"]["methods"]
    assert client.post("/me/step-up", headers=old, json={"scope": "export", "password": "wrong"}).status_code == 401
    tok = client.post("/me/step-up", headers=old, json={"scope": "export", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.get("/me/export", headers={**old, "X-Step-Up": tok}).status_code == 200
    assert client.patch("/admin/users/x", headers={**stale(admin), "X-Step-Up": tok}, json={"suspended": False}).status_code == 401   # wrong scope + wrong user

def test_email_code_step_up(client, riya, admin):
    cfg(client, admin, {"security": {"stepUp": True}})
    old = stale(riya)
    code = client.post("/me/step-up/code", headers=old, json={"scope": "payment"}).json()["demoCode"]
    assert client.post("/me/step-up", headers=old, json={"scope": "payment", "code": code}).status_code == 200


def test_scoped_codes(client, riya):
    owned = {"grp1"}
    stepup.register_scope("group_admission", lambda db, u, t: t in owned and u.handle == "@riya.makes", lambda db, u, t: {"joined": t})
    try:
        other = login(client, "u1@demo.vibeloop.app"); third = login(client, "u2@demo.vibeloop.app")
        assert client.post("/codes", headers=other, json={"scope": "group_admission", "targetId": "grp1"}).status_code == 403
        c = client.post("/codes", headers=riya, json={"scope": "group_admission", "targetId": "grp1", "uses": 1}).json()
        assert len(c["code"]) == 6
        wrong = "000000" if c["code"] != "000000" else "111111"
        assert client.post("/codes/redeem", headers=other, json={"scope": "group_admission", "targetId": "grp1", "code": wrong}).status_code == 400
        r = client.post("/codes/redeem", headers=other, json={"scope": "group_admission", "targetId": "grp1", "code": c["code"]})
        assert r.status_code == 200 and r.json()["grant"] == {"joined": "grp1"}
        assert client.post("/codes/redeem", headers=third, json={"scope": "group_admission", "targetId": "grp1", "code": c["code"]}).status_code == 400   # single use
        c2 = client.post("/codes", headers=riya, json={"scope": "group_admission", "targetId": "grp1", "uses": 5}).json()
        assert client.delete(f"/codes/{c2['id']}", headers=riya).json()["revoked"]
        assert client.post("/codes/redeem", headers=third, json={"scope": "group_admission", "targetId": "grp1", "code": c2["code"]}).status_code == 400   # revoked
        for _ in range(5): client.post("/codes/redeem", headers=third, json={"scope": "group_admission", "targetId": "grp1", "code": wrong})
        assert client.post("/codes/redeem", headers=third, json={"scope": "group_admission", "targetId": "grp1", "code": wrong}).status_code == 429
        assert client.post("/codes", headers=riya, json={"scope": "sensitive_content", "targetId": "x"}).status_code == 409   # not registered yet
    finally:
        stepup._SCOPES.pop("group_admission", None)


def test_single_use_code_race(client, riya):
    """V2 release test 'QR/code replay': 6 people redeem one single-use code at the same moment → exactly one gets in."""
    import concurrent.futures as cf
    stepup.register_scope("group_admission", lambda db, u, t: u.handle == "@riya.makes", lambda db, u, t: {"joined": t})
    try:
        c = client.post("/codes", headers=riya, json={"scope": "group_admission", "targetId": "grpR", "uses": 1}).json()
        hs = [login(client, f"u{i}@demo.vibeloop.app") for i in range(1, 7)]
        with cf.ThreadPoolExecutor(6) as ex:
            codes = list(ex.map(lambda h: client.post("/codes/redeem", headers=h, json={"scope": "group_admission", "targetId": "grpR", "code": c["code"]}).status_code, hs))
        assert codes.count(200) == 1 and codes.count(400) == 5, codes
    finally:
        stepup._SCOPES.pop("group_admission", None)
