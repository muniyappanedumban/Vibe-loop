"""L1498: cost and contribution margin per income stream. OFF by default; income from the journal (test entries left out), costs from the
bills staff typed; a service belongs to one stream or stays shared; shared bills and gateway fees are never split by a guess."""
import datetime as dt
import pytest
from app import journal as J
from app.config_resolver import BASE
from app.db import SessionLocal

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MONTH = dt.datetime.now(IST).strftime("%Y-%m")


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "streamMargin", True)


def test_off_by_default_and_staff_only(client, riya, admin):
    assert client.get("/admin/finance/margin", headers=admin).status_code == 404
    assert client.put("/admin/finance/margin/allocation", headers=admin, json={"allocation": {"aws": "revenue_ads"}}).status_code == 404
    assert client.get("/admin/finance/margin", headers=riya).status_code in (401, 403)


def test_margin_is_income_minus_the_bills_given_to_the_stream(client, admin, on):
    with SessionLocal() as db:
        J.post(db, "ad_spend", [("advertiser_wallet", "adv_m1", 100_000), ("revenue_ads", None, -100_000)], idem="sm:ads")
        J.post(db, "subscription", [("gateway_clearing", None, 40_000), ("revenue_subscription", None, -40_000)], idem="sm:sub")
        J.post(db, "subscription", [("gateway_clearing", None, 999_999), ("revenue_subscription", None, -999_999)], idem="sm:test", test_mode=True)
        J.post(db, "settlement", [("gateway_fees", None, 1_500), ("gateway_clearing", None, -1_500)], idem="sm:fee")
        db.commit()
    base = client.get(f"/admin/finance/margin?month={MONTH}", headers=admin); assert base.status_code == 200, base.text; base = base.json()
    ads0 = next(x for x in base["streams"] if x["key"] == "revenue_ads")["income"]; sub0 = next(x for x in base["streams"] if x["key"] == "revenue_subscription")["income"]
    assert ads0 >= 100_000 and sub0 >= 40_000 and sub0 < 999_999 and base["shared"]["gatewayFees"] >= 1_500              # the test-mode entry is not income
    v = next((m["v"] for m in client.get("/admin/costs", headers=admin).json()["months"] if m["month"] == MONTH), 0)
    r = client.put(f"/admin/costs/{MONTH}", headers=admin, json={"v": v, "bills": [{"service": "Ad Server", "amount": 25_000}, {"service": "Office rent", "amount": 10_000}]}); assert r.status_code == 200, r.text
    assert client.put("/admin/finance/margin/allocation", headers=admin, json={"allocation": {"Ad Server": "nonsense"}}).status_code == 422
    assert client.put("/admin/finance/margin/allocation", headers=admin, json={"allocation": {"Ad Server": "revenue_ads"}}).json()["allocation"] == {"ad server": "revenue_ads"}
    j = client.get(f"/admin/finance/margin?month={MONTH}", headers=admin).json()
    ads = next(x for x in j["streams"] if x["key"] == "revenue_ads"); sub = next(x for x in j["streams"] if x["key"] == "revenue_subscription")
    assert ads["directCost"] == 25_000 and ads["margin"] == ads0 - 25_000 and ads["marginPct"] == round((ads0 - 25_000) / ads0 * 100, 1)
    assert sub["directCost"] == 0 and sub["margin"] == sub0 and j["shared"]["bills"] == 10_000 and j["billsEntered"] is True
    assert j["totals"]["contribution"] == j["totals"]["income"] - 25_000 and j["totals"]["afterShared"] == j["totals"]["contribution"] - 10_000 - j["shared"]["gatewayFees"]
    client.put("/admin/finance/margin/allocation", headers=admin, json={"allocation": {"Ad Server": "shared"}})
    j = client.get(f"/admin/finance/margin?month={MONTH}", headers=admin).json(); assert j["shared"]["bills"] == 35_000 and next(x for x in j["streams"] if x["key"] == "revenue_ads")["directCost"] == 0


def test_a_stream_with_no_income_has_no_percentage(client, admin, on):
    j = client.get("/admin/finance/margin?month=2020-01", headers=admin).json()
    assert all(x["income"] == 0 and x["marginPct"] is None for x in j["streams"]) and j["billsEntered"] is False
    assert client.get("/admin/finance/margin?month=2020-13", headers=admin).status_code == 422
