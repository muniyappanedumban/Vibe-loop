"""The way from a payment to the same order (order_open.py)."""
import re
from pathlib import Path

from app import models as M
from app.db import SessionLocal
from app import order_open as OO
from app.money_pauses import KINDS

APP = Path(__file__).parents[2] / "mobile"


def _order(uid, kind, ref, status="paid"):
    o = M.Order(id=f"ord_oo_{kind}", user_id=uid, kind=kind, ref_id=ref, creator_id=None, amount=5000, currency="INR", status=status, provider="razorpay", provider_ref="sbx_1", pay_url="https://x", test_mode=True, at=M.now_ms(), note="")
    with SessionLocal() as db: db.merge(o); db.commit()
    return f"ord_oo_{kind}"


def test_every_page_is_one_the_app_has():
    src = (APP / "App.tsx").read_text() + (APP / "src/screens/extras/index.ts").read_text()
    o = M.Order(id="ord_x", kind="x", ref_id="r1", creator_id="u2", status="paid")
    from app import lift_money, shop_pay      # noqa: F401  these two add their kinds when they load; the result must not depend on which test ran first
    late = {"shop_fee": ["ShopPlans"], "shop_banner": ["ShopMyBanners"], lift_money.KIND: ["LiftOrder", "LiftVehicles", "LiftWork"]}      # these look their row up first: no row, no link
    with SessionLocal() as db:
        for kind, f in OO.SEE.items():
            got = f(db, o)
            assert got or kind in late, kind
            route, params, waits = got or ("", {}, None)
            for r in [route] if got else late[kind]: assert re.search(rf"\b{r}\b", src), (kind, r)
            assert waits in (None, "store", "driver", "helper", "creator") and all(params.values())
    assert set(KINDS) - set(OO.SEE) <= {"shop", "service", "apply_fee"}      # a request in a chat, a price-book item and a form: the receipt says it


def test_the_payment_leads_to_the_same_order(client, riya):
    h = riya
    me = client.get("/me", headers=h).json()["id"]
    r = client.get("/me/orders/" + _order(me, "product", "p1"), headers=h).json()
    assert r["open"] == {"route": "ProductView", "params": {"id": "p1"}, "waits": None}
    OO.SEE["shop_order"], was = (lambda d, o: ("ShopOrder", {"id": o.ref_id}, "store")), OO.SEE["shop_order"]
    try:
        assert client.get("/me/orders/" + _order(me, "shop_order", "so1"), headers=h).json()["open"]["waits"] == "store"
        assert client.get("/me/orders/" + _order(me, "shop_order", "so1", "created"), headers=h).json()["open"]["waits"] is None      # nobody is waited for before it is paid
    finally: OO.SEE["shop_order"] = was
    assert client.get("/me/orders/" + _order(me, "service", "q1"), headers=h).json()["open"] is None


def test_a_paid_shop_order_waits_for_the_store_until_it_says_yes(client, riya):
    """A real shop order: paid, then accepted, are two states."""
    from app import models_shop as S, shop_pay      # noqa: F401  it adds its reader when it loads
    me = client.get("/me", headers=riya).json()["id"]; n = M.nid("w")[-8:]
    with SessionLocal() as db:
        s = S.ShopStore(owner_id="u2", name="Waits", kind="grocery", state="open"); o = S.ShopOrder(number=f"LV-{n}", buyer_id=me, key=M.nid("k"), way="loopvib", total=5000, pay_state="paid"); db.add_all([s, o]); db.flush()
        p = S.ShopOrderPart(order_id=o.id, store_id=s.id, seller_id="u2", state="placed", service="quick", total=5000, state_at=1); db.add(p); db.commit(); pid, oid = p.id, o.id
    see = lambda: client.get("/me/orders/" + _order(me, "shop_order", oid), headers=riya).json()      # noqa: E731
    r = see(); assert r["status"] == "paid" and r["open"] == {"route": "ShopOrder", "params": {"id": oid}, "waits": "store"}
    with SessionLocal() as db: db.get(S.ShopOrderPart, pid).state = "accepted"; db.commit()
    assert see()["open"]["waits"] is None
