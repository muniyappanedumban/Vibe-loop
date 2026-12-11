"""EM-11-018: maintenance for one region only, via a zone layer (state-based zones from #349)."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_zone_maintenance(client, admin, riya):
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").state = "DL"; db.get(M.User, "u4").state = "TN"; db.commit()
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.put("/admin/config/zone:IN-NORTH", headers=admin, json={"access": {"maintenance": True, "maintenanceMessage": "North India: back at 6 pm"}}).status_code == 200
    r = client.get("/me", headers=riya)
    assert r.status_code == 503 and "North India" in r.text
    assert client.get("/me", headers=u4).status_code == 200      # other region unaffected
    assert client.get("/me", headers=admin).status_code == 200   # staff pass
    client.delete("/admin/config/zone:IN-NORTH", headers=admin)
    assert client.get("/me", headers=riya).status_code == 200


def test_global_maintenance_blocks_everyone_but_staff(client, admin, riya):
    """R160.1: the base layer's maintenance answers 503 with Retry-After at the server, not only a page in the app."""
    assert client.put("/admin/config/base", headers=admin, json={"access": {"maintenance": True, "maintenanceMessage": "Back soon"}}).status_code == 200
    try:
        r = client.get("/me", headers=riya)
        assert r.status_code == 503 and "Back soon" in r.text and r.headers.get("retry-after")
        assert client.get("/me", headers=admin).status_code == 200      # staff pass
    finally:
        client.put("/admin/config/base", headers=admin, json={"access": {"maintenance": False}})
    assert client.get("/me", headers=riya).status_code == 200


def test_a_persons_off_closes_the_route_for_that_person_only(client, admin, riya):
    """R160.7: a user: layer that turns a feature off refuses its route at the server for that person; others keep it."""
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    assert client.put("/admin/config/user:usr_riya", headers=admin, json={"features": {"wellbeing": False}}).status_code == 200
    try:
        assert client.get("/me/wellbeing", headers=riya).status_code == 403
        assert client.get("/me/wellbeing", headers=other).status_code == 200
    finally:
        client.delete("/admin/config/user:usr_riya", headers=admin)
