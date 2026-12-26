"""Payment parts of the server that got their page on 26 Dec: the credit line in the list of businesses, a payment nobody made that staff cancel, a person's own steps and service credits."""
import pytest
from tests.conftest import login
from tests.test_ad_billing import advertiser, fake_provider, setup  # noqa: F401  (fake_provider: autouse there, asked for here)
pytestmark = [pytest.mark.usefixtures("dated"), pytest.mark.usefixtures("fake_provider")]


def test_the_list_of_businesses_shows_the_credit_line_and_keeps_its_limits(client, admin, riya):
    setup(client, admin); client.put("/admin/approvals/settings", headers=admin, json={"enabled": False}); a = advertiser(client, admin, riya, topup=0)
    row = lambda: next(x for x in client.get("/admin/advertisers", headers=admin).json() if x["id"] == a["id"])
    put = lambda **b: client.put(f"/admin/advertisers/{a['id']}/credit", headers=admin, json={"reason": "agency terms", **b})
    assert (row()["creditLimit"], row()["creditTermsDays"]) == (0, 0)
    assert put(creditLimit=2_000_000_001).status_code == 422 and put(creditLimit=-1).status_code == 422 and put(creditLimit=5, termsDays=91).status_code == 422      # the column holds no more; it ended in a server error before
    assert put(creditLimit=2_000_000_000, termsDays=45).status_code == 200 and (row()["creditLimit"], row()["creditTermsDays"]) == (2_000_000_000, 45)
    assert put(creditLimit=0, termsDays=0).status_code == 200 and row()["creditLimit"] == 0


def test_staff_cancel_a_payment_nobody_made_and_the_person_reads_the_steps(client, admin, riya, monkeypatch):
    from app import pay_orders as PO
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "payHelpDesk", True); cache.clear(); monkeypatch.setattr(PO, "may_ask", lambda db, o: False)      # the fake gateway has no answer to give
    setup(client, admin); advertiser(client, admin, riya, topup=0); oid = client.post("/business/wallet/topup", json={"amount": 500000}, headers=riya).json()["orderId"]
    void = lambda h, why="asked twice by mistake": client.post(f"/admin/money/orders/{oid}/void", headers=h, json={"why": why})
    assert void(riya).status_code in (401, 403); r = void(admin); assert r.status_code == 200, r.text
    assert void(admin).status_code == 409      # there is nothing left to cancel
    d = client.get(f"/me/orders/{oid}/history", headers=riya).json(); assert d["steps"][-1]["to"] == d["status"] and d["status"] in ("voided", "cancelled")
    assert client.get(f"/me/orders/{oid}/history", headers=login(client, "u4@demo.vibeloop.app")).status_code == 404


def test_service_credits_are_the_persons_own_and_their_part_is_off(client, riya):
    from app.config_resolver import BASE
    assert BASE["features"]["myServiceCredits"] is False; d = client.get("/me/service-credits", headers=riya).json(); assert (d["available"], d["reserved"], d["frozen"], d["entries"]) == (0, 0, False, []) and "freezeReason" not in d
    assert client.get("/me/service-credits").status_code == 401
