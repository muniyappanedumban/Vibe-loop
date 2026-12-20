"""19 Dec: thank-you to the delivery person (shopDriverTips, OFF): off refuses, only the buyer, only after delivery, once."""
from app import main  # noqa: F401
from app import erase_extra
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopJob
from tests.conftest import login


def _job(buyer: str, driver: str, state: str) -> str:
    with SessionLocal() as db:
        j = ShopJob(order_ref=f"t-{state}-{buyer}", work="food", buyer_id=buyer, driver_id=driver, state=state); db.add(j); db.commit(); return j.id


def test_registered_off():
    assert BASE["features"]["shopDriverTips"] is False and "drivertip" in erase_extra.BY_PERSON


def test_tip_once_after_delivery(client, riya, admin, monkeypatch):
    for k in ("shop", "shopDriverTips"): monkeypatch.setitem(BASE["features"], k, True)
    other = login(client, "u4@demo.vibeloop.app"); me = client.get("/me", headers=riya).json()["id"]; drv = client.get("/me", headers=other).json()["id"]
    done, going = _job(me, drv, "delivered"), _job(me, drv, "picked")
    assert client.post(f"/shop/jobs/{going}/tip", headers=riya, json={"amount": 2000}).status_code == 409
    assert client.post(f"/shop/jobs/{done}/tip", headers=other, json={"amount": 2000}).status_code == 404
    assert client.post(f"/shop/jobs/{done}/tip", headers=riya, json={"amount": 50}).status_code == 422
    assert client.get(f"/shop/jobs/{done}/tip", headers=riya).json() == {"choices": [20, 30, 50, 100], "done": False}
    assert client.post(f"/shop/jobs/{done}/tip", headers=riya, json={"amount": 2500}).status_code == 422
    r = client.post(f"/shop/jobs/{done}/tip", headers=riya, json={"amount": 2000}); assert r.status_code == 200, r.text
    assert client.post(f"/shop/jobs/{done}/tip", headers=riya, json={"amount": 2000}).status_code == 409
    assert client.get("/shop/drivers/me/tips", headers=other).json() == {"week_paise": 2000, "count": 1}


def test_off_refuses(client, riya):
    assert client.get("/shop/drivers/me/tips", headers=riya).status_code in (403, 404)
