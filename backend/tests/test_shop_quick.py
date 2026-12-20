"""Gap part 9 quickStore: a missing line, a swap at the price paid, the buyer's yes or no, money back through the staff's problems; OFF is gone."""
from sqlalchemy import select
from app import models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, do, photo, x_add  # noqa: F401  (the fixture)

def _order(x, miss):
    ok(put(x, x.rice, 1)); ok(put(x, x.dal, 1)); o = buy(x, ifMissing=miss); p = o["parts"][0]["id"]; do(x, p, "accept")
    lines = {ln["name"]: ln["id"] for ln in ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}", headers=x.seller))["lines"]}; return o, p, lines

def test_off_is_gone(shop):  # noqa: F811
    x = shop; o, p, ln = _order(x, None)
    assert x.c.post(f"/shop/stores/{x.sid}/orders/{p}/lines/{ln['Rice']}/missing", headers=x.seller, json={}).status_code == 404

def test_swap_yes_and_no(shop, monkeypatch):  # noqa: F811
    x = shop
    for k in ("shopIfMissing", "quickStore"): monkeypatch.setitem(BASE["features"], k, True)
    basmati, cheap, toor = x_add(x, "Basmati rice", 6000), x_add(x, "Broken rice", 3000), x_add(x, "Toor dal", 9000)
    o, p, ln = _order(x, "similar"); u = f"/shop/stores/{x.sid}/orders/{p}/lines"
    assert x.c.post(f"{u}/{ln['Rice']}/missing", headers=x.buyer, json={}).status_code == 404      # not the buyer's store
    assert x.c.post(f"{u}/{ln['Rice']}/missing", headers=x.seller, json={"swapId": cheap}).status_code == 422      # cheaper: no
    r = ok(x.c.post(f"{u}/{ln['Rice']}/missing", headers=x.seller, json={"swapId": basmati})); assert r["missing"][ln["Rice"]]["swap"]["state"] == "asked"
    do(x, p, "packed", 409, media=[photo(x.c, x.seller)])      # waits for the buyer
    assert x.c.post(f"/shop/parts/{p}/lines/{ln['Rice']}/swap/yes", headers=x.other).status_code == 404
    assert ok(x.c.post(f"/shop/parts/{p}/lines/{ln['Rice']}/swap/yes", headers=x.buyer))["missing"][ln["Rice"]]["swap"]["state"] == "yes"
    assert x.c.post(f"/shop/parts/{p}/lines/{ln['Rice']}/swap/no", headers=x.buyer).status_code == 409
    ok(x.c.post(f"{u}/{ln['Dal']}/missing", headers=x.seller, json={"swapId": toor})); ok(x.c.post(f"/shop/parts/{p}/lines/{ln['Dal']}/swap/no", headers=x.buyer))
    with SessionLocal() as db: pr = list(db.scalars(select(S.ShopProblem).where(S.ShopProblem.part_id == p)))
    assert [(q.line_id, q.want, q.state) for q in pr] == [(ln["Dal"], "money", "staff")]      # only the no goes to money back, by staff
    o2 = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer)); assert o2["total"] == o["total"]      # no price changed here
    do(x, p, "packed", media=[photo(x.c, x.seller)])

def test_remove(shop, monkeypatch):  # noqa: F811
    x = shop
    for k in ("shopIfMissing", "quickStore"): monkeypatch.setitem(BASE["features"], k, True)
    o, p, ln = _order(x, "remove"); u = f"/shop/stores/{x.sid}/orders/{p}/lines/{ln['Rice']}/missing"
    assert x.c.post(u, headers=x.seller, json={"swapId": x.dal}).status_code == 409      # the buyer didn't ask for something similar
    assert ok(x.c.post(u, headers=x.seller, json={}))["missing"][ln["Rice"]]["gone"] is True and x.c.post(u, headers=x.seller, json={}).status_code == 409
