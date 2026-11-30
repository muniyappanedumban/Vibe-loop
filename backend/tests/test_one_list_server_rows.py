"""ONE LIST rows 361–720 whose server behaviour had no named test (vibeloop2's triage, 1 Dec). Each case names its row."""
from tests.test_v5 import set_features


def test_row557_only_inr_is_the_base_currency(client, admin):
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "USD"}).status_code == 400
    assert "Only INR" in client.put("/admin/money/settings", headers=admin, json={"currency": "EUR"}).json()["detail"]
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "INR"}).status_code == 200


def test_row557_country_pricing_keeps_india(client, admin):
    assert client.put("/admin/money/country-pricing", headers=admin, json={"US": {"currency": "USD", "symbol": "$"}}).status_code == 400


def test_row591_share_counts_and_only_known_targets(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "share me"}).json()["id"]
    a = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "external"}).json()["shares"]
    b = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "chat"}).json()["shares"]
    assert b == a + 1 and client.post(f"/posts/{pid}/share", headers=riya, json={"to": "fax"}).status_code == 400


def test_row618_subscriptions_switch_closes_plans_and_subscribe(client, riya, admin):
    set_features(client, admin, subscriptions=False)
    assert client.get("/money/plans", headers=riya).status_code == 403
    assert client.post("/money/subscribe", headers=riya, json={"planId": "pl_x"}).status_code == 403
