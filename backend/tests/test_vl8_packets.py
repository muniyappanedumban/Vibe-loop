"""An order in two packets to its end, and the store's own yes to points (27 Dec): what had only a server and no way on for the people."""
import pytest
from sqlalchemy import select
from app import models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, do  # noqa: F401
from tests.test_vl8_doors import _fresh  # noqa: F401
from tests.test_v6 import upload_png as photo
pytestmark = pytest.mark.usefixtures("dated")

def test_the_second_packet_goes_on_after_the_switch_was_turned_off(shop, monkeypatch):  # noqa: F811
    x = shop; ok(put(x, x.rice, 2)); ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]; assert "packets" not in o["parts"][0]
    with SessionLocal() as db: dal = db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p, S.ShopOrderLine.name == "Dal"))
    u = f"/shop/stores/{x.sid}/parts/{p}"; step = lambda s, h=None: x.c.post(f"{u}/later", headers=h or x.seller, json={"state": s})      # noqa: E731
    assert step("sent").status_code == 404      # there is no second packet
    with monkeypatch.context() as on: on.setitem(BASE["features"], "orderSplit", True); ok(x.c.post(f"{u}/split", headers=x.seller, json={"lineIds": [dal], "why": "Dal comes tomorrow"}))
    see = lambda: ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["packets"]["ships"][1]      # noqa: E731
    assert see()["state"] == "waiting" and ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}", headers=x.seller))["packets"]["ships"][1]["why"] == "Dal comes tomorrow"
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)])
    assert step("brought").status_code == 409 and step("sent", x.buyer).status_code in (403, 404)
    ok(step("sent")); assert see()["state"] == "sent" and step("sent").status_code == 409
    with SessionLocal() as db: r = db.get(S.ShopOrderPart, p); r.state = "delivered"; r.state_at -= 3 * 86_400_000; r.report_days = 2; db.commit()
    assert not ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["canReport"]
    ok(step("brought")); d = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert d["packets"]["ships"][1]["state"] == "brought" and d["canReport"]      # the days to report count from the second packet

def test_a_store_sees_and_changes_its_yes_to_points(shop, monkeypatch):  # noqa: F811
    from app import shop_loyalty as SL
    x = shop; u = f"/shop/stores/{x.sid}/loyalty"; assert x.c.get(u, headers=x.seller).status_code == 404
    for k in ("shopRewards", "shopLoyalty"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(SL, "rules", lambda db: {**SL.RULES, "on": True})
    assert ok(x.c.get(u, headers=x.seller)) == {"loyalty": False, "per100": 1, "days": 180} and x.c.get(u, headers=x.buyer).status_code in (403, 404)
    ok(x.c.put(u, headers=x.seller, json={"on": True})); assert ok(x.c.get(u, headers=x.seller))["loyalty"] is True
