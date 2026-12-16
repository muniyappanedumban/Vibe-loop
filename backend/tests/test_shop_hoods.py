"""Products and paid posts on a Hood's board: OFF by default, the Hood's admins decide, only the store's own products, and at most one paid post in eight, never in a private Hood."""
import pytest
from app import models as M, models_shop as S, shop_hoods as H
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.town_kit import ADMIN, MEM, MEM2, OUT, OWNER, heads, hood, people
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def kit(client, monkeypatch):
    from app.cache import cache
    ids = people("shd"); h = heads(client, ids); tid = hood(client, ids, h)
    with SessionLocal() as db:
        db.merge(S.ShopStore(id="sst_hood", owner_id=ids[MEM], name="Mala Pickles", state="open", state_code="TN")); db.flush()
        for n in range(5): db.merge(M.Product(id=f"hd{n}", creator_id=ids[MEM], title=f"Pickle {n}", price=9900)); db.flush(); db.merge(S.ShopItem(product_id=f"hd{n}", store_id="sst_hood", state="live", pictures=["/media/a.png"], videos=[], details=[], combo=[], bulk=[]))
        db.commit()
    def on(*keys):
        for k in keys: monkeypatch.setitem(BASE["features"], k, True)
        cache.clear()
    return ids, h, tid, on

put = lambda c, h, tid, p, **k: c.post(f"/towns/{tid}/board/products", headers=h, json={"productId": p, **k})      # noqa: E731


def test_the_hoods_admins_decide(client, kit):
    ids, h, tid, on = kit; on("townBoard", "shop"); url = f"/towns/{tid}/board/shop"
    assert put(client, h[MEM], tid, "hd0").status_code == 404 and "shop" not in client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).json()
    on("shopHoods"); assert put(client, h[MEM], tid, "hd0").status_code == 403 and client.put(url, headers=h[MEM], json={"products": "members"}).status_code == 403
    assert client.get(f"/towns/{tid}/board/posts", headers=h[MEM]).json()["shop"] == {"mayShow": False, "open": True}
    assert client.put(url, headers=h[ADMIN], json={"products": "staff"}).json() == {"products": "staff", "paid": True} and put(client, h[MEM], tid, "hd0").status_code == 403
    client.put(url, headers=h[OWNER], json={"products": "members"})
    a = put(client, h[MEM], tid, "hd0", text="Fresh today"); assert a.status_code == 200, a.text
    assert put(client, h[MEM], tid, "hd0").status_code == 409 and put(client, h[MEM2], tid, "hd1").status_code == 404 and put(client, h[OUT], tid, "hd1").status_code == 403
    got = client.get(f"/towns/{tid}/board/posts", headers=h[MEM2]).json()["items"][0]; assert got["text"] == "Fresh today" and got["product"]["id"] == "hd0" and got["product"]["mine"] is False and "phone" not in str(got)
    for n in (1, 2): assert put(client, h[MEM], tid, f"hd{n}").status_code == 200
    assert put(client, h[MEM], tid, "hd3").status_code == 409      # three for each store
    with SessionLocal() as db: db.get(S.ShopItem, "hd0").state = "hidden"; db.commit()
    assert a.json()["id"] not in [x["id"] for x in client.get(f"/towns/{tid}/board/posts", headers=h[MEM2]).json()["items"]]      # gone from the shop, gone from the board
    assert client.delete(f"/towns/{tid}/board/products/{a.json()['id']}", headers=h[MEM2]).status_code == 404 and client.delete(f"/towns/{tid}/board/products/{a.json()['id']}", headers=h[MEM]).status_code == 200
    with SessionLocal() as db: assert not db.get(M.KV, ("townboard", a.json()["id"]))


def test_paid_posts_one_in_eight_and_only_in_open_hoods(client, kit):
    from app import shop_banners as SB
    ids, h, tid, on = kit; on("townBoard", "shop", "shopHoods")
    def may(who=MEM2):
        with SessionLocal() as db: return H.paid_here(db, db.get(M.User, ids[who]), tid, 8)
    for n in range(7): client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": f"note {n}"})
    assert may() is False; client.post(f"/towns/{tid}/board/posts", headers=h[OWNER], json={"text": "note 8"}); assert may() is True and may(OUT) is False
    client.put(f"/towns/{tid}/board/shop", headers=h[OWNER], json={"paid": False}); assert may() is False      # refused by the Hood
    client.put(f"/towns/{tid}/board/shop", headers=h[OWNER], json={"paid": True})
    with SessionLocal() as db: db.get(M.Town, tid).open = False; db.commit()
    assert may() is False      # a private Hood never has one
    assert client.get(f"/shop/banners?page=hood&hood={tid}", headers=h[MEM2]).json() == {"places": []}
    s = SB.START["hood_board"]; assert s["on"] is False and SB.clean_slot(dict(s))["every"] == 8
    for bad in ({"every": 7}, {"most": 2}):
        with pytest.raises(Exception): SB.clean_slot({**s, **bad})
