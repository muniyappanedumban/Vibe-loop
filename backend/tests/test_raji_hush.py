"""Owner 19 Dec: RAJI inside Hush. OFF -> 404; on: unknown kind asks one question; nothing found says so; own orders only as cards."""
from app import models as M
from app.db import SessionLocal
from app.models_shop import ShopOrder
from tests.test_v5 import set_features


def find(c, h, q, kind=""): return c.post("/rji/hush/find", headers=h, json={"q": q, "kind": kind})


def test_off_then_ask_not_found_and_own_orders(client, riya, admin):
    assert find(client, riya, "rice").status_code == 404
    with SessionLocal() as db:
        if not db.get(M.User, "rh_other"): db.add(M.User(id="rh_other", email="rh_other@t.example", handle="@rhother", name="Other", role="user", password_hash="!x"))
        db.flush(); db.add_all([ShopOrder(number="RHQ5501", buyer_id="usr_riya", key="rhq-own-1"), ShopOrder(number="RHQ5502", buyer_id="rh_other", key="rhq-other-1")]); db.commit()
    set_features(client, admin, rji=True, rajiHush=True, searchMore=True, unifiedSearch=True)
    try:
        r = find(client, riya, "zzqq"); assert r.status_code == 200, r.text; assert r.json()["cards"] == [] and "?" in r.json()["say"]
        assert find(client, riya, "zzqqxx", "product").status_code == 404      # its own switch (rajiShopping) still OFF
        set_features(client, admin, rajiShopping=True, rajiOrders=True)
        r = find(client, riya, "zzqqxx", "product").json(); assert r["found"] is False and "nothing" in r["say"]
        r = find(client, riya, "rhq55", "order").json(); assert [c["number"] for c in r["cards"]] == ["RHQ5501"] and r["cards"][0]["type"] == "order"
    finally:
        set_features(client, admin, rji=False, rajiHush=False, searchMore=False, unifiedSearch=False, rajiShopping=False, rajiOrders=False)
        with SessionLocal() as db: db.query(ShopOrder).filter(ShopOrder.number.in_(["RHQ5501", "RHQ5502"])).delete(); db.commit()
