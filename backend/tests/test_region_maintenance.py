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
