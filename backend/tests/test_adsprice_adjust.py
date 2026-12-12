"""Owner 12 Dec (vl4-adsprice): ad price per Hush only / Glow only / both, per spot, per targeting and per account type.
Admin sets bps (10000 = no change) and ON/OFF; the quote and the approval charge use the same price()."""
import pytest
from fastapi import HTTPException
from app import ad_pricing as P
from app import models as M
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000; T = DAY - 19_800_000


def test_surface_is_read_from_the_placements():
    assert P.surface_of(["feed"]) == "glow" and P.surface_of(["hush_inbox"]) == "hush" and P.surface_of(["feed", "hush_moods"]) == "both" and P.surface_of([]) is None


def test_adjustments_multiply_the_rate_before_fees_and_closed_choices_are_named():
    pol = {"cpmRate": 10_000, "fees": [{"id": "plat", "name": "Platform", "bps": 1000}],
           "adjust": {"surface": {"hush": {"on": True, "bps": 15000}, "glow": {"on": True, "bps": 10000}, "both": {"on": False}},
                      "spots": {"explore": {"bps": 8000}}, "targeting": {"langs": {"bps": 11000}}, "accountType": {"professional": {"bps": 9000}, "verified": {"on": False}}}}
    assert P.price({"cpmRate": 10_000}, {}, None, ["feed"], ["general"])["cpm"] == 10_000          # no adjust: today's price
    h = P.price(pol, {}, None, ["hush_inbox"], ["general"]); assert h["base"] == 15_000 and h["cpm"] == 16_500 and not h["closed"]
    g = P.price(pol, {"langs": ["ta"]}, None, ["explore"], ["professional"])
    assert g["base"] == 10_000 * 8000 // 10000 * 11000 // 10000 * 9000 // 10000 and g["surface"] == "glow"
    assert P.price(pol, {}, None, ["feed", "hush_inbox"], ["general"])["closed"] == ["Ads in both is switched off right now"]
    assert P.price(pol, {}, None, ["feed"], ["general", "verified"])["closed"] == ["Ads from a verified account is switched off right now"]


def test_admin_values_are_checked():
    assert P.check_adjust({"surface": {"hush": {"on": True, "bps": 12000}}})
    for bad in ({"nope": {}}, {"surface": {"hush": {"bps": -1}}}, {"surface": {"hush": {"on": "yes"}}}, {"spots": {"feed": {"rate": 1}}}):
        with pytest.raises(HTTPException): P.check_adjust(bad)


def _adjust(adj):
    from app.db import SessionLocal
    with SessionLocal() as db: _put(db, adj)


def _put(db, adj):
    r = db.get(M.KV, ("ads", "policy")); v = dict((r.value if r else None) or {}); v["adjust"] = adj
    if r: r.value = v
    else: db.add(M.KV(ns="ads", key="policy", value=v))
    db.commit()


def test_quote_shows_the_adjusted_rate_and_refuses_a_closed_choice(client, admin, riya):
    setup(client, admin, riya)
    base = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": T, "endAt": T + 5 * DAY}, headers=riya).json()
    _adjust({"surface": {"glow": {"on": True, "bps": 12000}}, "spots": {"explore": {"on": False}}})
    q = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": T, "endAt": T + 5 * DAY}, headers=riya).json()
    assert q["ok"] and q["surface"] == "glow" and q["rate"]["base"] == base["rate"]["base"] * 12000 // 10000
    shut = client.post("/business/campaigns/quote", json={"pricing": "cpm", "budget": 100_000, "startAt": T, "endAt": T + 5 * DAY, "placements": ["feed", "explore"]}, headers=riya).json()
    assert not shut["ok"] and "The ad spot explore is switched off right now" in shut["problems"]


def test_admin_cannot_save_a_bad_adjust(client, admin):
    r = client.put("/admin/ads/policy", json={"adjust": {"surface": {"hush": {"bps": -5}}}, "reason": "test run"}, headers=admin)
    assert r.status_code in (400, 403)


# ---- per-person ads ON/OFF and the monthly KYC limit (vibeloop1's defaults: India ₹10,000 a month without KYC)
from app import ad_limits as L


def test_kyc_limit_defaults_and_checks():
    assert L.monthly_free({}) == 1_000_000 and L.monthly_free({"kycFreeMonthly": {"IN": 50_000}}) == 50_000
    for bad in ({"india": 1}, {"IN": -1}, {"IN": True}, []):
        with pytest.raises(HTTPException): L.check_kyc_limits(bad)


def test_submit_within_the_limit_goes_and_above_it_needs_pan(client, admin, riya):
    a, cp = setup(client, admin, riya)
    assert client.put("/admin/ads/policy", json={"kycFreeMonthly": {"IN": 100_000}}, headers=admin).status_code == 200      # ₹1,000 a month
    r = client.post(f"/business/campaigns/{cp['id']}/submit", headers=riya)
    assert r.status_code == 403 and "PAN" in r.json()["detail"]
    client.put("/admin/ads/policy", json={"kycFreeMonthly": {"IN": 1_000_000}}, headers=admin)
    assert client.post(f"/business/campaigns/{cp['id']}/submit", headers=riya).status_code == 200


def test_person_switched_off_cannot_submit(client, admin, riya, monkeypatch):
    a, cp = setup(client, admin, riya)
    import app.realtime as RT
    real = RT.feature
    monkeypatch.setattr(RT, "feature", lambda db, u, flag, side=None: False if flag == "adsPerson" else real(db, u, flag, side))
    r = client.post(f"/business/campaigns/{cp['id']}/submit", headers=riya)
    assert r.status_code == 403 and "switched off for your account" in r.json()["detail"]
