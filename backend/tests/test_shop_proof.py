"""Packing photos of a chat order: OFF by default, only the two of them, new photos only, one message to the buyer, the buyer's answer."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.erase_extra import _biz_orders
from app.media_publish import may_publish
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
from tests.test_biz_tools import parts
from tests.test_shop_orders import shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
RIYA = "/businesses/usr_riya"; FIRST = ["product", "number", "undamaged"]; SHUT = ["inside", "sealed", "label"]
N = iter(range(1000))


def photo(uid, **kw):
    mid = f"proof{next(N):06d}"
    with SessionLocal() as db: db.add(M.MediaFile(**{"id": mid, "owner_id": uid, "mime": "image/jpeg", "size": 10, "kind": "image", "at": M.now_ms() + 1000, **kw})); db.commit()
    return f"/media/{mid}.jpg"

def order(client, admin, riya, monkeypatch, *keys):
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch, "bizCatalog", *keys); u1 = login(client, "u1@demo.vibeloop.app")
    pid = client.post("/store/products", headers=riya, json={"title": "Millet cookies", "price": 12000, "kind": "physical"}).json()["id"]
    client.put(f"{RIYA}/cart", headers=u1, json={"items": [{"productId": pid, "qty": 2}]}); r = client.post(f"{RIYA}/cart/order", headers=u1).json()
    return u1, r["orderId"], r["convId"]

def texts(client, h, cid):
    m = client.get(f"/conv/{cid}/messages", headers=h).json(); return [x.get("text") for x in (m if isinstance(m, list) else m["items"])]


def test_off_and_only_the_two(client, admin, riya, monkeypatch):
    u1, oid, _ = order(client, admin, riya, monkeypatch); assert client.get(f"/biz-orders/{oid}/proof", headers=u1).status_code == 404
    parts(monkeypatch, "orderProof"); assert client.get(f"/biz-orders/{oid}/proof", headers=u1).json()["steps"] == []
    assert client.get(f"/biz-orders/{oid}/proof", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404


def test_pack_tell_and_answer(client, admin, riya, monkeypatch):
    u1, oid, cid = order(client, admin, riya, monkeypatch, "orderProof", "orderProofMust"); url = f"/biz-orders/{oid}/proof"
    add = lambda stage, photos, checks=(), h=riya: client.post(url, headers=h, json={"stage": stage, "photos": photos, "checks": list(checks)})      # noqa: E731
    st = lambda s: client.post(f"/biz-orders/{oid}/status", headers=riya, json={"status": s}).status_code      # noqa: E731
    say = lambda right, text="", h=u1: client.post(f"{url}/answer", headers=h, json={"right": right, "text": text}).status_code      # noqa: E731
    assert add("before", [photo("usr_riya")], FIRST).status_code == 409 and st("accepted") == 200                     # accepted first
    assert add("before", [photo("u1")], FIRST, u1).status_code == 403 and add("packed", [photo("usr_riya")], SHUT).status_code == 409
    assert add("before", [photo("usr_riya")], FIRST[:2]).status_code == 400 and add("before", [], FIRST).status_code == 422
    assert add("before", [photo("u1")], FIRST).status_code == 400                                                    # somebody else's photo
    assert add("before", [photo("usr_riya", public=True)], FIRST).status_code == 409 and add("before", [photo("usr_riya", at=1)], FIRST).status_code == 409
    a = photo("usr_riya"); assert add("before", [a], FIRST).status_code == 200 and say(True) == 409 and st("ready") == 409
    assert add("packed", [a], SHUT).status_code == 409                                                                # the same photo twice
    b = photo("usr_riya"); r = add("packed", [b], SHUT); assert r.status_code == 200, r.text
    assert sum("is this right?" in (t or "") for t in texts(client, u1, cid)) == 1
    seen = client.get(url, headers=u1).json(); assert seen["canAnswer"] and seen["canAdd"] == [] and [s["stage"] for s in seen["steps"]] == ["before", "packed"] and "sig=" in seen["steps"][1]["photos"][0]
    assert say(False) == 400 and say(True, h=riya) == 403 and say(False, "One packet is open") == 200 and say(False, "One packet is open") == 200
    assert texts(client, riya, cid).count("This is not right: One packet is open") == 1
    assert add("packed", [photo("usr_riya")], SHUT).json()["answer"] is None and say(True) == 200 and st("ready") == 200 and st("done") == 200
    assert say(False, "Late") == 409 and add("before", [photo("usr_riya")], FIRST).status_code == 409
    with SessionLocal() as db:
        assert may_publish(db, db.get(M.MediaFile, b[7:].split(".")[0]), "usr_riya")                                 # an order's photo never goes public
        _biz_orders(db, "u1"); db.commit(); v = db.get(M.KV, ("bizorder", oid)).value; assert v["buyer"] is None and "proofAnswer" not in v
    assert client.get(url, headers=riya).status_code == 200


def test_held_photo_is_not_shown_to_the_buyer(client, admin, riya, monkeypatch):
    u1, oid, _ = order(client, admin, riya, monkeypatch, "orderProof"); client.post(f"/biz-orders/{oid}/status", headers=riya, json={"status": "accepted"})
    assert client.post(f"/biz-orders/{oid}/proof", headers=riya, json={"stage": "before", "photos": [photo("usr_riya", scan_status="pending")], "checks": FIRST}).json()["steps"][0]["photos"][0]
    assert client.get(f"/biz-orders/{oid}/proof", headers=u1).json()["steps"][0]["photos"] == [None]


def test_the_delivery_persons_photos(shop, client, monkeypatch):      # noqa: F811
    from sqlalchemy import delete, select
    from app.models_shop_drivers import ShopJob
    from tests.test_shop_orders import buy, ok, put
    x = shop; ok(put(x, x.rice, 1)); o = buy(x); part = o["parts"][0]["id"]; h = login(client, "fan1@demo.vibeloop.app"); me = client.get("/me", headers=h).json()["id"]; other = login(client, "fan2@demo.vibeloop.app")
    with SessionLocal() as db: db.execute(delete(ShopJob).where(ShopJob.order_ref == part)); j = ShopJob(order_ref=part, work="stores", driver_id=me, state="taken", from_name="S", to_area="A"); db.add(j); db.commit(); jid = j.id
    send = lambda who, pic: client.post(f"/shop-jobs/{jid}/photo", headers=who, json={"photo": pic})      # noqa: E731
    a = photo(me); assert send(h, a).status_code == 404      # the part is off
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "orderProof", True); cache.clear(); assert send(other, photo(me)).status_code == 404 and send(h, photo(me, at=1)).status_code == 409
    assert send(h, a).json()["step"] == "picked_up" and send(h, a).status_code == 200
    with SessionLocal() as db: db.scalar(select(ShopJob).where(ShopJob.id == jid)).state = "at_door"; db.commit()
    assert send(h, photo(me)).json()["step"] == "delivered"
    assert [p["step"] for p in ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["photos"]] == ["picked_up", "delivered"]
    with SessionLocal() as db: db.scalar(select(ShopJob).where(ShopJob.id == jid)).state = "delivered"; db.commit()
    assert send(h, photo(me)).status_code == 409


def test_door_photo_needed_before_the_code(shop, client, monkeypatch):      # noqa: F811
    """shopDoorPhoto + rule doorPhoto: the code is refused until the driver sent the door photo. Off: the code alone, as before."""
    from sqlalchemy import delete, select
    from app import crypto_store as CS
    from app.cache import cache
    from app.config_resolver import BASE
    from app.kvutil import kv_put
    from app.models_shop_drivers import ShopJob
    from tests.test_shop_drivers import KEYS
    from tests.test_shop_orders import buy, ok, put
    for k in (*KEYS, "orderProof"): monkeypatch.setitem(BASE["features"], k, True)
    x = shop; h = login(client, "fan1@demo.vibeloop.app"); me = client.get("/me", headers=h).json()["id"]
    def job_for():
        ok(put(x, x.rice, 1)); part = buy(x)["parts"][0]["id"]
        with SessionLocal() as db:
            db.execute(delete(ShopJob).where(ShopJob.order_ref == part)); j = ShopJob(order_ref=part, work="stores", driver_id=me, state="at_door", from_name="S", to_area="A", code_enc=CS.encrypt("1234")); db.add(j); db.commit(); return j.id
    step = lambda jid: client.post(f"/shop-jobs/{jid}/step", headers=h, json={"to": "delivered", "code": "1234"})      # noqa: E731
    cache.clear(); assert step(job_for()).status_code == 200      # switch OFF: the code alone
    monkeypatch.setitem(BASE["features"], "shopDoorPhoto", True)
    with SessionLocal() as db: kv_put(db, "shop", "times", {"IN": {"doorPhoto": 1}}); db.commit()
    cache.clear(); jid = job_for(); r = step(jid); assert r.status_code == 422 and "photo" in r.text
    assert client.post(f"/shop-jobs/{jid}/photo", headers=h, json={"photo": photo(me)}).json()["step"] == "delivered"
    assert step(jid).status_code == 200
    with SessionLocal() as db: assert db.scalar(select(ShopJob.state).where(ShopJob.id == jid)) == "delivered"


def test_open_box_needs_a_photo(shop, client, monkeypatch):      # noqa: F811
    """shopOpenBox (OFF): the buyer's openBox wish makes the code wait for the door photo; off, the wish is refused."""
    import json
    from sqlalchemy import delete
    from app import crypto_store as CS
    from app.cache import cache
    from app.config_resolver import BASE
    from app.models_shop_drivers import ShopJob
    from tests.test_shop_drivers import KEYS
    from tests.test_shop_orders import buy, ok, put
    for k in (*KEYS, "orderProof"): monkeypatch.setitem(BASE["features"], k, True)
    x = shop; h = login(client, "fan1@demo.vibeloop.app"); me = client.get("/me", headers=h).json()["id"]; bid = client.get("/me", headers=x.buyer).json()["id"]
    ok(put(x, x.rice, 1)); part = buy(x)["parts"][0]["id"]
    with SessionLocal() as db:
        db.execute(delete(ShopJob).where(ShopJob.order_ref == part)); j = ShopJob(order_ref=part, work="stores", driver_id=me, buyer_id=bid, state="picked", from_name="S", to_area="A", code_enc=CS.encrypt("1234"), to_enc=CS.encrypt(json.dumps({"name": "B", "wishes": {}}))); db.add(j); db.commit(); jid = j.id
    w = f"/shop-jobs/of/{part}/wishes"; cache.clear(); assert client.put(w, headers=x.buyer, json={"openBox": True}).status_code == 404
    monkeypatch.setitem(BASE["features"], "shopOpenBox", True); cache.clear(); assert client.put(w, headers=x.buyer, json={"openBox": True}).json()["openBox"] is True
    with SessionLocal() as db: db.get(ShopJob, jid).state = "at_door"; db.commit()
    r = client.post(f"/shop-jobs/{jid}/step", headers=h, json={"to": "delivered", "code": "1234"}); assert r.status_code == 422 and "Open the box" in r.text
    assert client.post(f"/shop-jobs/{jid}/photo", headers=h, json={"photo": photo(me)}).json()["step"] == "delivered"
    assert client.post(f"/shop-jobs/{jid}/step", headers=h, json={"to": "delivered", "code": "1234"}).status_code == 200
