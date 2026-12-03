"""EM-21-013 service offerings: verified providers only, free bookings become meeting requests the provider accepts,
paid bookings wait for checkout."""
import time
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

def me(c, h): return c.get("/me", headers=h).json()

def test_services_and_booking(client, riya):
    svc = [{"title": "Resume review", "description": "30 min call", "durationMin": 30, "pricePaise": 0}, {"title": "Mock interview", "durationMin": 60, "pricePaise": 49900}]
    assert client.put("/me/services", headers=riya, json=svc).status_code == 403          # not verified yet
    with SessionLocal() as db: db.add(M.KV(ns="pro_verify", key=me(client, riya)["id"], value={"status": "verified"})); db.commit()
    items = client.put("/me/services", headers=riya, json=svc).json()["items"]; free, paid = items
    u1 = login(client, "u1@demo.vibeloop.app"); h = me(client, riya)["handle"]
    assert len(client.get(f"/users/{h}/services", headers=u1).json()["items"]) == 2
    when = int(time.time() * 1000) + 86_400_000
    assert client.post(f"/users/{h}/services/{paid['id']}/book", headers=u1, json={"startsAt": when}).status_code == 409   # paid → checkout first
    b = client.post(f"/users/{h}/services/{free['id']}/book", headers=u1, json={"startsAt": when, "note": "Android roles"}).json()
    assert b["status"] == "scheduled"
    m = client.post(f"/meetings/{b['meetingId']}/respond", headers=riya, json={"response": "accept"}).json()
    assert m["status"] == "confirmed" and m["durationMin"] == 30
    assert client.post(f"/users/{h}/services/{free['id']}/book", headers=riya, json={"startsAt": when}).status_code == 404   # can't book yourself
