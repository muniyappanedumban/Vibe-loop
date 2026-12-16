"""The shop's tables: stock can't go below what is there, and who leaves."""
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from app import models as M, models_shop as S, shop_erase
from app.crypto_store import encrypt
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver, ShopJob

def _people(db, *ids):
    for i in ids: db.add(M.User(id=i, handle=i, name=i, email=f"{i}@example.test", password_hash="x"))
    db.flush()

def _world(db):
    _people(db, "sb_buyer", "sb_seller", "sb_driver")
    db.add(M.Product(id="sb_p", creator_id="sb_seller", title="Rice")); db.add(S.ShopStore(id="sb_s", owner_id="sb_seller", name="Shop", state="open", address="1 Road", lat=12.0, lng=77.0)); db.flush()
    db.add(S.ShopItem(product_id="sb_p", store_id="sb_s", state="live")); db.add(S.ShopStock(id="sb_k", store_id="sb_s", product_id="sb_p", on_hand=3, held=2)); db.flush()
    db.add(S.ShopHold(key="c1", stock_id="sb_k", user_id="sb_buyer", qty=2, until=9)); db.add(S.ShopAddress(user_id="sb_buyer", body=encrypt("12 Lane"), label="Home"))
    db.add(S.ShopOrder(id="sb_o", number="L1", buyer_id="sb_buyer", key="k", total=5000, address=encrypt("12 Lane"), place={"pin": "560001"})); db.flush()
    db.add(S.ShopOrderPart(id="sb_x", order_id="sb_o", store_id="sb_s", seller_id="sb_seller", service="quick", door_code=encrypt("1234"), total=5000)); db.flush()
    db.add(ShopDriver(user_id="sb_driver", state="open")); db.add(ShopJob(id="sb_j", order_ref="sb_x", work="stores", sender_id="sb_seller", from_addr="1 Road", from_lat=12.0, from_lng=77.0, buyer_id="sb_buyer", driver_id="sb_driver", state="taken", to_enc=encrypt("12 Lane"), live={"lat": 1})); db.flush()

@pytest.fixture
def db(client):
    d = SessionLocal()
    try: _world(d); yield d
    finally: d.rollback(); d.close()

def test_the_database_never_sells_what_is_not_there(db):
    for v in ("held = 4", "held = -1", "on_hand = 1"):
        with pytest.raises(IntegrityError), db.begin_nested(): db.execute(text(f"update shop_stock set {v} where id = 'sb_k'"))

def test_a_buyer_leaves(db):
    assert shop_erase.copy(db, "sb_buyer")[0]["address"] == "12 Lane"
    for _ in range(2): shop_erase.erase(db, "sb_buyer"); db.flush(); db.expire_all()      # twice: nothing is given back twice
    o, p, j = db.get(S.ShopOrder, "sb_o"), db.get(S.ShopOrderPart, "sb_x"), db.get(ShopJob, "sb_j")
    assert (o.address, o.place, o.total) == (None, {}, 5000) and p.door_code is None and j.to_enc is None and db.get(S.ShopStock, "sb_k").held == 0

def test_a_driver_leaves_before_the_pick_up(db):
    shop_erase.erase(db, "sb_driver"); db.expire_all(); j = db.get(ShopJob, "sb_j")
    assert (j.state, j.driver_id, j.live) == ("open", None, None) and j.to_enc

def test_a_seller_leaves(db):
    shop_erase.erase(db, "sb_seller"); db.expire_all(); s = db.get(S.ShopStore, "sb_s")
    j = db.get(ShopJob, "sb_j"); assert (j.from_addr, j.from_lat, j.from_lng) == ("", None, None)
    assert (s.state, s.address, s.lat) == ("closed", "", None) and db.get(S.ShopItem, "sb_p").state == "hidden" and db.scalar(select(S.ShopOrder.total).where(S.ShopOrder.id == "sb_o")) == 5000
