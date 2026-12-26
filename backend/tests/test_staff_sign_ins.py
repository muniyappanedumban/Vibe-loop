"""S9.54, S9.55: who of the staff is signed in and where; one device is signed out, the others stay."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_staff_security import staff

def test_the_list_and_one_device(client, admin, riya):
    h, uid = staff(client, "u1@demo.vibeloop.app", "support_manager"); h2 = login(client, "u1@demo.vibeloop.app"); url = "/admin/staff/sign-ins"
    try:
        assert client.get(url, headers=h).status_code == 403 and client.get(url, headers=riya).status_code == 403
        d = client.get(url, headers=admin).json(); me = next(x for x in d["items"] if x["id"] == uid)
        assert me["twoFactor"] is False and me["last"] and len(me["devices"]) >= 2 and me["canEnd"] and client.get("/me", headers=riya).json()["id"] not in [x["id"] for x in d["items"]]
        newest = max(client.get("/me/sessions", headers=h2).json()["items"] if isinstance(client.get("/me/sessions", headers=h2).json(), dict) else client.get("/me/sessions", headers=h2).json(), key=lambda s: s["current"])["id"]
        end = f"/admin/users/{uid}/sessions/{newest}/end"; why = {"reason": "a lost laptop"}
        assert client.post(end, headers=admin, json={"reason": "no"}).status_code == 422 and client.post(end, headers=riya, json=why).status_code == 403
        assert client.post(end, headers=admin, json=why).status_code == 200 and client.post(end, headers=admin, json=why).status_code == 404
        assert client.get("/me", headers=h2).status_code == 401 and client.get("/me", headers=h).status_code == 200
        with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "security.session_end", M.Audit.detail.contains("a lost laptop")).count() == 1
        owner = client.get("/me", headers=admin).json()["id"]; s, sid = staff(client, "u2@demo.vibeloop.app", "security_admin", totp=True)
        o = next(x for x in client.get(url, headers=s).json()["items"] if x["id"] == owner); assert o["hidden"] and o["devices"] == []
        assert client.post(f"/admin/users/{uid}/sessions/x/end", headers=s, json=why).status_code == 403      # other staff: only the owner
    finally:
        with SessionLocal() as db:
            for x in (uid, "u2"):
                if p := db.get(M.User, x): p.role, p.totp_secret = "user", None
            db.commit()
