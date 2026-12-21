"""Lead price rules (leadPriceRules OFF): most specific rule wins, discount, dates, charged price stays fixed; revenue by source + exports."""
from app.config_resolver import BASE
from tests.test_lead_billing import WHY, advertiser, answer, billing, wallet
from tests.test_lead_forms import setup
import pytest
pytestmark = pytest.mark.usefixtures("dated")


def put(client, admin, rules, code=200):
    r = client.put("/admin/leads/price-rules", headers=admin, json={"rules": rules, **WHY}); assert r.status_code == code, r.text; return r.json()


def test_rules_off_by_default_and_checked(client, admin):
    assert client.get("/admin/leads/price-rules", headers=admin).json()["on"] is False
    put(client, admin, [{"pricePaise": 50}], 422)
    put(client, admin, [{"pricePaise": 500, "discountBps": 9500}], 422)
    put(client, admin, [{"pricePaise": 500, "match": {"colour": "red"}}], 422)
    put(client, admin, [{"pricePaise": 500, "validFrom": 10, "validTo": 5}], 422)
    assert client.put("/admin/leads/price-rules", headers=admin, json={"rules": []}).status_code == 422     # reason needed


def test_specific_rule_discount_and_locked_price(client, admin, riya, monkeypatch):
    aid = advertiser(5000); f, code = setup(client, admin, riya); billing(client, admin, price=500)
    monkeypatch.setitem(BASE["features"], "leadPriceRules", True)
    put(client, admin, [{"pricePaise": 900, "match": {"template": "local_service"}},
                        {"pricePaise": 2000, "discountBps": 2500, "match": {"ownerId": "usr_riya"}},
                        {"pricePaise": 100, "match": {"ownerId": "usr_riya"}, "validFrom": 4_000_000_000_000}])   # not yet valid
    assert client.get(f"/admin/leads/price-quote/{f['id']}", headers=admin).json()["pricePaise"] == 1500
    assert answer(client, code["web"], 1).json()["submitted"] and wallet(aid) == 3500
    put(client, admin, [{"pricePaise": 300}])                                                             # new price later
    assert answer(client, code["qr"], 2).json()["submitted"] and wallet(aid) == 3200
    r = client.get("/admin/leads/revenue", headers=admin).json()
    assert r["bySource"]["web"]["paise"] == 1500 and r["bySource"]["qr"]["paise"] == 300 and r["total"]["leads"] == 2   # old lead kept 1500
    for fmt in ("csv", "xlsx", "pdf"):
        x = client.get(f"/admin/leads/revenue?fmt={fmt}", headers=admin); assert x.status_code == 200 and x.content
    assert b"usr_riya" not in client.get("/admin/leads/revenue?fmt=csv", headers=admin).content
    monkeypatch.setitem(BASE["features"], "leadPriceRules", False)
    assert client.get(f"/admin/leads/price-quote/{f['id']}", headers=admin).json()["pricePaise"] == 500   # switch off: one price


def test_my_purchases_and_raji_summary(client, admin, riya):
    assert client.get("/me/leads/purchases", headers=riya).status_code == 404           # billing off: hidden
    aid = advertiser(5000); f, code = setup(client, admin, riya); billing(client, admin, price=500)
    assert answer(client, code["web"], 1).json()["submitted"]
    r = client.get("/me/leads/purchases", headers=riya).json()
    assert r["items"][0]["kind"] == "lead" and r["items"][0]["amount"] == -500 and r["items"][0]["formId"] == f["id"]
    assert r["summary"]["leads"] == 1 and r["summary"]["spentPaise"] == 500
