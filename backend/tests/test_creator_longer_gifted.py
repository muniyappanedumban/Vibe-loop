"""Memberships for 3 months and a year (memberTerms) and as a present (memberGifts), creator_income.py. Both OFF until switched on. Test orders only: no payment company is called."""
import pytest
from app import models as M, models_earn as E
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_earn import adult, approve, fake_provider, on, pay      # noqa: F401  the stand-in for the payment company
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000

@pytest.fixture()
def tier(client, admin, riya, monkeypatch):
    on(client, admin); adult("usr_riya"); adult("u4"); adult("u2"); approve(client, admin, riya, "usr_riya", "memberships")
    for k in ("memberTerms", "memberGifts"): monkeypatch.setitem(BASE["features"], k, True)
    return client.post("/me/earn/tiers", json={"name": "Inner Circle", "price": 9900, "perks": ["Early Loops"]}, headers=riya).json()["id"]

def test_both_are_off(client, riya):
    assert BASE["features"]["memberTerms"] is False and BASE["features"]["memberGifts"] is False
    assert client.put("/me/earn/tiers/x/terms", json={"m3": 5000}, headers=riya).status_code == 404 and client.get("/me/memberships/gifts", headers=riya).status_code == 404

def test_a_longer_time_costs_at_most_the_months_and_gives_its_days(client, riya, tier):
    fan = login(client, "u4@demo.vibeloop.app"); put = lambda h=riya, **b: client.put(f"/me/earn/tiers/{tier}/terms", json=b, headers=h)  # noqa: E731
    assert put(m3=9900 * 3 + 1).status_code == 400 and put(h=fan, m3=20000).status_code == 404
    assert put(m3=25000).json()["terms"] == [{"days": 90, "price": 25000}]
    join = lambda **b: client.post("/earn/memberships/join", json={"tierId": tier, **b}, headers=fan)  # noqa: E731
    assert join(days=365).status_code == 409 and join(days=90, amount=24000).status_code == 409      # not offered; not the price that was shown
    o = join(days=90, amount=25000); assert o.status_code == 200, o.text
    with SessionLocal() as db: assert db.get(M.Order, o.json()["orderId"]).amount == 25000
    assert client.get("/me/memberships", headers=fan).json() == []      # nothing before the payment is confirmed
    pay(o.json()["orderId"]); pay(o.json()["orderId"]); m, = client.get("/me/memberships", headers=fan).json(); left = m["renewsAt"] - M.now_ms(); assert 89 * DAY < left <= 90 * DAY      # said twice, given once

def test_a_present_goes_to_a_follower_who_takes_it_and_only_after_the_payment(client, riya, tier):
    giver, friend = login(client, "u4@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db:
        name = db.get(M.User, "u2").handle; own = db.get(M.User, "u4").handle
        for x in db.query(M.Edge).filter_by(kind="follow", user_id="u2", target="u4"): db.delete(x)
        db.commit()
    give = lambda to=name: client.post("/earn/memberships/gift", json={"tierId": tier, "to": to, "message": "for you"}, headers=giver)  # noqa: E731
    assert give().status_code == 404 and give(own).status_code == 400      # somebody who doesn't follow the giver; oneself
    with SessionLocal() as db: db.add(M.Edge(kind="follow", user_id="u2", target="u4")); db.commit()
    assert client.put("/me/memberships/gifts", json={"take": False}, headers=friend).json() == {"take": False} and give().status_code == 409
    client.put("/me/memberships/gifts", json={"take": True}, headers=friend); o = give(); assert o.status_code == 200, o.text
    assert client.get("/me/memberships", headers=friend).json() == []
    pay(o.json()["orderId"]); pay(o.json()["orderId"])
    assert len(client.get("/me/memberships", headers=friend).json()) == 1 and client.get("/me/memberships", headers=giver).json() == []
    with SessionLocal() as db: assert db.query(E.Membership).filter_by(member_id="u2").count() == 1
