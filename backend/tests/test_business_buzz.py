"""SOC-125 Local Business Buzz: verified orgs post updates; people in the same state see them; limits and switch."""
import time
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_hiring import verified_employer
from tests.test_v5 import set_features
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth

def test_buzz(client, admin, riya):
    oid = verified_employer(client, admin, riya)                                    # GSTIN 33… → TN
    assert client.post("/org/updates", headers=riya, json={"text": "Grand opening this Sunday"}).status_code == 403   # switch off
    set_features(client, admin, businessBuzz=True)
    n = client.post("/org/updates", headers=riya, json={"text": "Grand opening this Sunday"}).json()
    assert client.post("/org/updates", headers=riya, json={"kind": "offer", "text": "20% off all week"}).status_code == 400   # offer needs end date
    end = int(time.time() * 1000) + 3 * 86_400_000
    client.post("/org/updates", headers=riya, json={"kind": "offer", "text": "20% off all week", "validUntil": end, "link": "https://dendo.example.test/offer"})
    assert client.post("/org/updates", headers=riya, json={"text": "bad link here", "link": "http://x.test"}).status_code == 400
    u1 = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=u1).json()["id"]).state = "TN"; db.commit()
    r = client.get("/local/business-updates", headers=u1).json()
    assert r["state"] == "TN" and {x["kind"] for x in r["items"]} == {"news", "offer"} and r["items"][0]["company"]["id"] == oid
    assert client.get("/local/business-updates?state=KA", headers=u1).json()["items"] == []
    assert len(client.get(f"/companies/{oid}/updates", headers=u1).json()["items"]) == 2
    assert client.post("/org/updates", headers=u1, json={"text": "not my org at all"}).status_code == 404
    client.delete(f"/org/updates/{n['id']}", headers=riya)
    assert len(client.get(f"/companies/{oid}/updates", headers=u1).json()["items"]) == 1
    for i in range(4): client.post("/org/updates", headers=riya, json={"text": f"update number {i}"})
    assert client.post("/org/updates", headers=riya, json={"text": "one too many"}).status_code == 429
