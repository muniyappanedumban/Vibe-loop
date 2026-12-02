from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_brand_directory(client, admin, riya):
    assert client.post("/admin/brands", json={"name": "Partner X", "ownership": "external"}, headers=admin).status_code == 400  # needs an advertiser
    b = client.post("/admin/brands", json={"name": "Shopkart Store", "ownership": "own", "website": "https://shopkart.store", "links": {"instagram": "https://instagram.com/x"}, "verified": True}, headers=admin).json()
    b2 = client.post("/admin/brands", json={"name": "Shopkart Store", "ownership": "partner"}, headers=admin).json()
    assert b["slug"] == "shopkart-store" and b2["slug"] == "shopkart-store-2"
    assert client.put(f"/admin/brands/{b['id']}/admins", json={"userIds": ["usr_riya"]}, headers=admin).status_code == 400  # not staff
    assert client.get(f"/brands/{b['id']}", headers=riya).json()["verified"] is True
    client.post(f"/admin/brands/{b2['id']}/archive", headers=admin)
    assert [x["id"] for x in client.get("/admin/brands", headers=admin).json()] == [b["id"]]
    assert client.get(f"/brands/{b2['id']}").status_code == 404
    db = SessionLocal(); acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("brand.%"))}; db.close()
    assert {"brand.create", "brand.archive"} <= acts

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "support"; db.commit(); email = u.email; db.close()
    for h in (login(client, email), riya):
        assert client.get("/admin/brands", headers=h).status_code == 403
        assert client.post("/admin/brands", json={"name": "X Y", "ownership": "own"}, headers=h).status_code == 403
