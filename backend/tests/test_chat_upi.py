"""Owner decision 4: UPI in chat (features.chatUpi OFF). No money is held; nothing says paid."""
from urllib.parse import urlparse, parse_qs
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import open_dm
pytestmark = pytest.mark.usefixtures("dated")

def on(monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "chatUpi", True); cache.clear()

def chat():
    with SessionLocal() as db: c = open_dm(db, db.get(M.User, "usr_riya"), db.get(M.User, "usr_admin")); db.commit(); return c.id

def test_off_by_default(client, riya):
    assert client.get("/me/upi-id", headers=riya).status_code == 404
    assert client.post(f"/conv/{chat()}/upi-request", json={"amount": 5000}, headers=riya).status_code == 404

def test_ask_open_close(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat()
    assert client.post(f"/conv/{cid}/upi-request", json={"amount": 5000}, headers=riya).status_code == 409      # no UPI ID yet
    assert client.put("/me/upi-id", json={"upiId": "not a vpa"}, headers=riya).status_code == 400
    r = client.put("/me/upi-id", json={"upiId": "riya.k@okaxis"}, headers=riya); assert r.status_code == 200 and "riya.k@okaxis" not in r.text
    with SessionLocal() as db: assert "okaxis" not in str(db.get(M.User, "usr_riya").settings)      # kept encrypted
    assert client.post(f"/conv/{cid}/upi-request", json={"amount": 300000}, headers=riya).status_code == 400      # over the ₹2,000 cap
    m = client.post(f"/conv/{cid}/upi-request", json={"amount": 5000, "note": "chai"}, headers=riya).json(); rid = m["ref"]["upiRequest"]["id"]
    assert client.get(f"/upi-requests/{rid}/link", headers=riya).status_code == 403      # the asker can't open the payer's link
    url = client.get(f"/upi-requests/{rid}/link", headers=admin).json()["url"]; q = parse_qs(urlparse(url).query)
    assert url.startswith("upi://pay?") and q["pa"] == ["riya.k@okaxis"] and q["am"] == ["50.00"] and q["cu"] == ["INR"]
    assert client.post(f"/upi-requests/{rid}/status", json={"status": "settled"}, headers=admin).status_code == 403      # only the asker says it's settled
    assert client.get(f"/upi-requests/{rid}", headers=admin).json()["mine"] is False and client.get(f"/upi-requests/{rid}", headers=riya).json()["status"] == "open"
    assert client.post(f"/upi-requests/{rid}/status", json={"status": "settled"}, headers=riya).json()["status"] == "settled"
    assert client.get(f"/upi-requests/{rid}", headers=admin).json()["status"] == "settled"
    assert client.get(f"/upi-requests/{rid}/link", headers=admin).status_code == 409


def test_split_bill_in_a_group(client, riya, admin, monkeypatch):
    """next phase 28: one request per member, the payer marks paid, only the asker settles; OFF with splitBill off."""
    on(monkeypatch)
    with SessionLocal() as db: db.merge(M.Conv(id="cv_split", title="Trip", group=True, members=["usr_riya", "usr_admin", "u1"], created_by="usr_riya", state={})); db.commit()
    assert client.put("/me/upi-id", json={"upiId": "riya.k@okaxis"}, headers=riya).status_code == 200
    assert client.post("/conv/cv_split/upi-split", json={"total": 30000}, headers=riya).status_code == 404      # splitBill OFF
    monkeypatch.setitem(BASE["features"], "splitBill", True); from app.cache import cache; cache.clear()
    assert client.post(f"/conv/{chat()}/upi-split", json={"total": 30000}, headers=riya).status_code == 400   # not a group
    assert client.post("/conv/cv_split/upi-split", json={"total": 30000, "shares": {"usr_admin": 40000}}, headers=riya).status_code == 400
    m = client.post("/conv/cv_split/upi-split", json={"total": 30000, "note": "dinner"}, headers=riya).json(); sid = m["ref"]["upiSplit"]["id"]
    card = client.get(f"/upi-splits/{sid}", headers=admin).json()
    assert sorted(x["amount"] for x in card["items"]) == [10000, 10000] and card["settled"] == 0
    mine = next(x for x in card["items"] if x["mine"])
    assert "okaxis" in client.get(f"/upi-requests/{mine['id']}/link", headers=admin).json()["url"]
    assert client.post(f"/upi-requests/{mine['id']}/marked-paid", headers=riya).status_code == 403            # only the payer says it
    assert client.post(f"/upi-requests/{mine['id']}/marked-paid", headers=admin).json()["markedPaid"] is True
    assert client.post(f"/upi-requests/{mine['id']}/status", json={"status": "settled"}, headers=riya).status_code == 200
    assert client.get(f"/upi-splits/{sid}", headers=riya).json()["settled"] == 1
