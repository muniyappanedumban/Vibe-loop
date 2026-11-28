"""Owner spec 28 Nov §02: India is the only active market; write schemas refuse foreign countries/currencies,
historical non-INR amounts still display in their own currency (never relabelled as INR)."""
from app import routes_money as RM


def test_country_pricing_is_india_only(client, admin):
    assert client.put("/admin/money/country-pricing", json={"IN": {"currency": "INR", "symbol": "₹"}, "US": {"currency": "USD", "symbol": "$"}}, headers=admin).status_code == 400
    assert client.put("/admin/money/country-pricing", json={"IN": {"currency": "USD", "symbol": "$"}}, headers=admin).status_code == 400
    assert client.put("/admin/money/country-pricing", json={"IN": {"currency": "INR", "symbol": "₹"}}, headers=admin).status_code == 200
    assert set(client.get("/admin/money/country-pricing", headers=admin).json()) == {"IN"}


def test_foreign_plan_prices_refused(client, admin):
    assert client.put("/admin/money/plans", json=[{"id": "plan_backstage", "name": "Backstage Pass", "prices": {"IN": 4900, "GB": 99}}], headers=admin).status_code == 400


def test_historical_currency_not_relabelled():
    assert RM.inr(500, "USD")["display"].startswith("$") and RM.inr(500)["display"] == "₹5"


def test_promo_and_announcement_targets_india_only(client, admin):
    from app import promotions as P, announce_rules as A, campaigns as C
    import pydantic, pytest
    for mod, field in ((P, "Country"), (A, "Country")):
        ta = pydantic.TypeAdapter(getattr(mod, field))
        assert ta.validate_python("IN") == "IN"
        with pytest.raises(pydantic.ValidationError): ta.validate_python("US")
