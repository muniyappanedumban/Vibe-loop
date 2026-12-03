from conftest import login
from app.config_resolver import BASE
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def body(**kw): return {"brand": "Chai Co", "email": "deals@chai.example.com", "budget": "10k_50k", "message": "We'd love a reel for our launch.", **kw}


def test_switch_off_by_default(client, riya):
    assert client.get("/me/enquiries", headers=riya).status_code == 403


def test_enquiry_flow(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "brandEnquiries", True)
    brand = login(client, "u4@demo.vibeloop.app")
    me = client.get("/me", headers=riya).json(); rid = me["id"]
    assert client.post(f"/users/{rid}/enquiries", headers=brand, json=body()).status_code == 404       # off by default
    assert client.put("/me/enquiry-form", headers=riya, json={"on": True, "note": "Food + travel only"}).status_code == 200
    f = client.get(f"/users/{rid}/enquiry-form", headers=brand).json(); assert f["open"] and f["note"] == "Food + travel only"
    assert client.post(f"/users/{rid}/enquiries", headers=brand, json=body(email="nope")).status_code == 400
    assert client.post(f"/users/{rid}/enquiries", headers=brand, json=body(budget="lots")).status_code == 400
    assert client.post(f"/users/{rid}/enquiries", headers=riya, json=body()).status_code == 404        # not to yourself
    e = client.post(f"/users/{rid}/enquiries", headers=brand, json=body()).json()
    assert client.post(f"/users/{rid}/enquiries", headers=brand, json=body()).status_code == 409       # one open at a time
    inbox = client.get("/me/enquiries", headers=riya).json()
    assert inbox[0]["id"] == e["id"] and inbox[0]["email"] == "deals@chai.example.com" and inbox[0]["from"]["handle"]
    assert client.post(f"/me/enquiries/{e['id']}", headers=brand, json={"status": "replied"}).status_code == 404  # only the creator
    assert client.post(f"/me/enquiries/{e['id']}", headers=riya, json={"status": "spam"}).json()["status"] == "spam"
    assert client.get("/me/enquiries", headers=riya).json() == []
    s = client.get("/me/enquiries/sent", headers=brand).json()
    assert s[0]["status"] == "declined" and "email" not in s[0]                                         # spam shows as declined
    assert client.post(f"/users/{rid}/enquiries", headers=brand, json=body()).status_code == 404       # spam stops that sender
    # leave the shared demo data as we found it (other suites count riya's unread notices)
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.query(M.Notice).filter(M.Notice.user_id == rid, M.Notice.kind == "enquiry").delete(); db.commit()
