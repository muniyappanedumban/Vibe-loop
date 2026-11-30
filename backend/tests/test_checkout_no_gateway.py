"""ONE LIST 684 (vibeloop5): one checkout. What a paying person sees never names the payment gateway; finance staff still see it."""
import json
from tests.test_sandbox import sandbox, money  # noqa: F401  (fixture + helper)

GATEWAYS = ("razorpay", "cashfree", "payu", "provider")


def _clean(obj) -> bool:
    s = json.dumps(obj).lower()
    return not any(f'"{g}"' in s for g in GATEWAYS) and '"provider":' not in s


def test_the_person_never_sees_the_gateway(client, admin, riya, sandbox):
    money(client, admin)
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)
    assert r.status_code == 200 and "provider" not in r.json(), r.text
    oid = r.json()["orderId"]
    assert _clean(client.get("/me/orders", headers=riya).json())
    one = client.get(f"/me/orders/{oid}", headers=riya).json()
    assert "provider" not in one and "providerRef" in one          # the payment reference stays: support needs it
    assert all("provider" not in o for o in client.get("/money/me", headers=riya).json()["orders"])


def test_finance_staff_still_see_it(client, admin, riya, sandbox):
    money(client, admin)
    oid = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).json()["orderId"]
    rows = client.get(f"/admin/money/orders?q={oid}", headers=admin).json()["orders"]
    assert rows and rows[0]["provider"]
