"""Paying for a booked service (servicePay, OFF): after the professional's yes, the kept price, once, and the refund asked for when it won't happen. And the phones we tried."""
from app import models as M, models_hiring as H
from app.db import SessionLocal
from app.service_pay import KIND, NS
from tests.conftest import login
from tests.test_earn import fake_provider, on as money, pay  # noqa: F401  (fake_provider: autouse)
import pytest
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000

@pytest.fixture
def svc(client, riya):
    with SessionLocal() as db: db.add(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); db.commit()
    def put(price): return client.put("/me/services", headers=riya, json=[{"title": "Mock interview", "durationMin": 60, "pricePaise": price}]).json()["items"][0]["id"]
    return client.get("/me", headers=riya).json()["handle"], put(49900), put

def opened(client, admin, yes=True):
    money(client, admin); base = client.get("/admin/config/layers", headers=admin).json(); base = (base.get("layers") or base)["base"]
    r = client.put("/admin/config/base", headers=admin, json={**base, "features": {**base.get("features", {}), "servicePay": yes}}); assert r.status_code == 200, r.text

def book(c, who, h, sid, days=1): return c.post(f"/users/{h}/services/{sid}/book", headers=who, json={"startsAt": M.now_ms() + days * DAY})
def yes(c, who, mid, a="accept"): return c.post(f"/meetings/{mid}/respond", headers=who, json={"response": a})
def one(c, who, mid): return c.get("/me/booking-pay", headers=who).json()["items"][mid]
def asked(oid):
    with SessionLocal() as db: return db.query(M.Ticket).filter_by(category="refund", target_id=oid).count()


def test_off_nothing_can_be_booked_for_a_price(client, admin, riya, svc):
    h, sid, _ = svc; a = login(client, "u1@demo.vibeloop.app")
    assert client.get(f"/users/{h}/services", headers=a).json()["items"][0]["canBook"] is False
    assert book(client, a, h, sid).status_code == 409 and client.get("/me/booking-pay", headers=a).json() == {"open": False, "items": {}}
    opened(client, admin); assert client.get(f"/users/{h}/services", headers=a).json()["items"][0]["canBook"] is True
    r = client.put("/admin/money/pauses", headers=admin, json={"what": f"buy.{KIND}", "paused": True, "reason": "A check of the stop"}); assert r.status_code == 200, r.text
    assert book(client, a, h, sid).status_code == 409      # this kind is paused


def test_the_person_pays_after_the_yes_and_only_once(client, admin, riya, svc):
    h, sid, put = svc; a, b = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app"); opened(client, admin)
    mid = book(client, a, h, sid).json()["meetingId"]; url = f"/meetings/{mid}/pay"
    assert one(client, a, mid) == {"amount": 49900, "state": "wait", "mine": True, "canPay": False} and client.post(url, headers=a).status_code == 409      # nobody pays for a request
    put(99900)      # a new price is for new bookings
    assert yes(client, riya, mid).json()["status"] == "confirmed" and one(client, a, mid)["canPay"] is True and one(client, riya, mid)["canPay"] is False
    assert client.post(url, headers=b).status_code == 404 and client.post(url, headers=riya).status_code == 404
    o = client.post(url, headers=a).json(); again = client.post(url, headers=a).json()
    assert o["orderId"] == again["orderId"] and one(client, a, mid)["state"] == "begun"
    with SessionLocal() as db: x = db.get(M.Order, o["orderId"]); assert (x.kind, x.amount, x.creator_id) == (KIND, 49900, "usr_riya")
    pay(o["orderId"]); assert one(client, a, mid)["state"] == one(client, riya, mid)["state"] == "paid" and client.post(url, headers=a).status_code == 409
    with SessionLocal() as db: assert {"You can pay now: Mock interview", "Payment received: Mock interview"} <= {n.title for n in db.query(M.Notice).filter_by(user_id="u1")}
    assert client.get("/me/orders", headers=a).status_code == 200 and asked(o["orderId"]) == 0


@pytest.mark.parametrize("who", ["professional", "person"])
def test_cancelled_after_paying_asks_the_money_back_once(client, admin, riya, svc, who):
    h, sid, _ = svc; a = login(client, "u1@demo.vibeloop.app"); opened(client, admin)
    mid = book(client, a, h, sid).json()["meetingId"]; yes(client, riya, mid); oid = client.post(f"/meetings/{mid}/pay", headers=a).json()["orderId"]; pay(oid)
    r = client.post(f"/meetings/{mid}/cancel", headers=riya) if who == "professional" else yes(client, a, mid, "decline")
    assert r.json()["status"] == "cancelled" and asked(oid) == 1 and one(client, a, mid)["state"] == "back"
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"      # finance decides; nothing went back by itself


def test_paid_too_late_asks_the_money_back(client, admin, riya, svc):
    h, sid, _ = svc; a = login(client, "u1@demo.vibeloop.app"); opened(client, admin)
    mid = book(client, a, h, sid).json()["meetingId"]; yes(client, riya, mid); oid = client.post(f"/meetings/{mid}/pay", headers=a).json()["orderId"]
    client.post(f"/meetings/{mid}/cancel", headers=riya); assert asked(oid) == 0; pay(oid); assert asked(oid) == 1
    assert client.post(f"/meetings/{mid}/pay", headers=a).status_code == 409
    from app.erase_extra import BY_PERSON; assert NS in BY_PERSON
    with SessionLocal() as db: assert db.get(H.Meeting, mid).status == "cancelled"


def test_phones_are_only_what_somebody_typed(client, admin, riya):
    url = "/admin/phones-tried"; assert client.get(url, headers=riya).status_code in (401, 403) and client.get(url, headers=admin).json() == {"items": [], "newest": None}
    row = {"phone": "A test phone", "system": "Android 15", "version": "23.0", "tried": "Sign in and a call", "result": "works", "day": "2026-12-01"}
    assert client.post(url, headers=admin, json={**row, "day": "2099-01-01"}).status_code == 400 and client.post(url, headers=admin, json={**row, "result": "fails"}).status_code == 400
    assert client.post(url, headers=riya, json=row).status_code in (401, 403)
    rid = client.post(url, headers=admin, json=row).json()["id"]; d = client.get(url, headers=admin).json()
    assert d["newest"] == {"version": "23.0", "phones": 1, "works": 1, "partly": 0, "fails": 0} and d["items"][0]["phone"] == "A test phone"
    r = client.request("DELETE", f"{url}/{rid}", headers=admin, json={"reason": "Typed for a test"}); assert r.status_code == 200, r.text
    assert client.get(url, headers=admin).json()["items"] == []


def test_the_certificate_page_says_what_it_waits_for(client, admin, monkeypatch):
    import base64
    d = client.get("/admin/pinning", headers=admin).json(); assert len(d["waitsFor"]) == 2 and d["publicKey"] is None and d["on"] is False
    monkeypatch.setenv("VL_PIN_SIGNING_KEY", base64.b64encode(b"k" * 32).decode())
    d = client.get("/admin/pinning", headers=admin).json(); assert len(d["waitsFor"]) == 1 and len(base64.b64decode(d["publicKey"])) == 32 and base64.b64encode(b"k" * 32).decode() not in str(d)
