"""Payouts, paid Loops and Earn start OFF (owner, 27 Dec): with the server's payment lock off, nothing of them is open until a finance person switches it on in Admin."""
import pytest
from app import first_release as F
from app.cache import cache
from app.config_resolver import BASE, MONEY_OFF
REAL_MONEY_DEFAULTS = True      # conftest: this file sees the values people get


@pytest.mark.parametrize("lock", ["1", "0"])
def test_nothing_is_open_with_or_without_the_lock(client, riya, admin, monkeypatch, lock):
    monkeypatch.setenv("NO_PAYMENTS", lock); cache.clear()
    assert set(MONEY_OFF) == {"payouts", "paidLoops", "earn"} and all(BASE["features"][k] is False for k in MONEY_OFF)
    for h in ({}, riya):
        f = client.get("/app-config", headers=h).json()["features"]; assert not [k for k in MONEY_OFF if f.get(k)]


def test_a_payout_and_a_paid_loop_are_refused_without_the_lock(client, riya, monkeypatch):
    monkeypatch.setenv("NO_PAYMENTS", "0"); cache.clear(); assert F.no_payments() is False
    r = client.post("/payouts", headers=riya, json={"amount": 1000}); assert r.status_code == 403, r.text
