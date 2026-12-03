"""A Hood's owner could never leave: they were told to transfer or delete the Hood, and neither existed."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M


def test_the_owner_hands_the_hood_over_and_can_leave(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"hoodWatch": True}}).status_code == 200
    own, two, three = (login(client, f"{i}@demo.vibeloop.app") for i in ("u1", "u2", "u3")); ids = [client.get("/me", headers=h).json()["id"] for h in (own, two, three)]
    t = client.post("/towns", headers=own, json={"name": "Lake walkers", "open": True}).json()["id"]
    for h in (two, three): assert client.post(f"/towns/{t}/join", headers=h, json={"acceptRules": True}).status_code == 200
    give = lambda h, uid: client.post(f"/towns/{t}/owner", headers=h, json={"uid": uid}).status_code   # noqa: E731
    r = client.post(f"/towns/{t}/leave", headers=own); assert r.status_code == 409 and "admins" in r.json()["detail"]
    assert give(own, ids[1]) == 409 and give(own, ids[0]) == 409                                        # only to an admin, not to oneself
    assert client.patch(f"/towns/{t}/members/{ids[1]}", headers=own, json={"role": "admin"}).status_code == 200
    assert give(two, ids[1]) == 403 and give(three, ids[1]) == 403                                      # nobody takes it
    assert give(own, ids[1]) == 200 and give(own, ids[1]) == 403
    with SessionLocal() as db: assert db.get(M.Town, t).owner_id == ids[1] and sorted(m.role for m in db.query(M.TownMember).filter_by(town_id=t)) == ["admin", "member", "owner"]
    assert client.post(f"/towns/{t}/leave", headers=own).status_code == 200


def test_admins_rename_a_hood(client, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"hoodWatch": True}}); own, two = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    t = client.post("/towns", headers=own, json={"name": "Lake walkers", "open": True}).json()["id"]; client.post(f"/towns/{t}/join", headers=two, json={"acceptRules": True})
    put = lambda h, b: client.patch(f"/towns/{t}/settings", headers=h, json=b)   # noqa: E731
    assert put(own, {"name": " Hill   walkers ", "about": "Every Sunday"}).json()["name"] == "Hill walkers" and put(two, {"name": "Mine now"}).status_code == 403
    assert put(own, {"name": "    "}).status_code == 400 and put(own, {"about": "Call 9876543210"}).status_code == 422
    assert client.get(f"/towns/{t}", headers=two).json()["about"] == "Every Sunday"
