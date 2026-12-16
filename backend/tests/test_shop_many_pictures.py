"""Ad pictures of many products: OFF by default, only the store's own live products, counted once, inside the free ones and the admin's number."""
import pytest
from app import maker, models as M, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
STORE = "sst_many"; AT = f"/shop/stores/{STORE}/many-pictures"


@pytest.fixture
def world(client, riya, monkeypatch):
    from app.cache import cache
    with SessionLocal() as db:
        db.merge(S.ShopStore(id=STORE, owner_id="usr_riya", name="Selvi Foods", state="open", state_code="TN")); db.flush()
        for n, (state, pics) in enumerate([("live", ["/media/a.png"]), ("live", ["/media/b.png"]), ("live", ["/media/c.png"]), ("draft", ["/media/d.png"]), ("live", [])]):
            db.merge(M.Product(id=f"many{n}", creator_id="usr_riya", title=f"Batter {n}", price=4500 + n)); db.flush(); db.merge(S.ShopItem(product_id=f"many{n}", store_id=STORE, state=state, pictures=pics, videos=[], details=[], combo=[], bulk=[], unit="1 kg"))
        db.commit()
    monkeypatch.setattr(maker, "unlimited", lambda *a, **k: False)
    def on(*keys):
        for k in keys: monkeypatch.setitem(BASE["features"], k, True)
        cache.clear()
    return on

def ask(client, h, ids, idem="many-key-0001"): return client.post(AT, headers=h, json={"products": ids, "idem": idem})


def test_off_then_only_the_stores_own(client, riya, world):
    assert client.get(AT, headers=riya).status_code == 404
    world("shop", "shopManyPictures"); assert client.get(AT, headers=riya).status_code == 404 and ask(client, riya, ["many0"]).status_code == 404      # the picture maker itself is OFF
    world("adPictures"); assert client.get(AT, headers=riya).json()["most"] == 12
    assert client.get(AT, headers=login(client, "u1@demo.vibeloop.app")).status_code == 404
    assert ask(client, riya, ["many0", "many3"]).status_code == 409 and ask(client, riya, ["many0", "many4"]).status_code == 400 and ask(client, riya, ["nothere"]).status_code == 409


def test_counted_once_and_inside_the_free_ones(client, riya, world, monkeypatch):
    world("shop", "shopManyPictures", "adPictures"); real = maker.rules; monkeypatch.setattr(maker, "rules", lambda db: {**real(db), "adpic": {**real(db)["adpic"], "freePerDay": 4, "perMonth": 0}})
    with SessionLocal() as db: was = maker.used(db, "usr_riya", "adpic", M.now_ms())
    assert was == 0
    r = ask(client, riya, ["many1", "many0"], "many-key-0002").json(); assert r["left"] == 2 and [(x["id"], x["price"], x["photo"], x["unit"]) for x in r["items"]] == [("many1", 4501, "/media/b.png", "1 kg"), ("many0", 4500, "/media/a.png", "1 kg")] and r["shop"] == "Selvi Foods"
    assert ask(client, riya, ["many1", "many0"], "many-key-0002").json()["left"] == 2 and ask(client, riya, ["many2"], "many-key-0002").status_code == 409
    assert client.post("/maker/use", headers=riya, json={"tool": "adpic", "idem": "single-0001"}).json()["freeLeft"] == 1
    assert ask(client, riya, ["many1", "many0"], "many-key-0002").json()["left"] == 1      # a single picture in between does not make it count again
    no = ask(client, riya, ["many0", "many1"], "many-key-0003"); assert no.status_code == 429 and "1 left" in no.text
    with SessionLocal() as db: assert maker.used(db, "usr_riya", "adpic", M.now_ms()) == 3


def test_the_admins_number(client, riya, world):
    world("shop", "shopManyPictures", "adPictures")
    with SessionLocal() as db: db.merge(M.KV(ns="shop", key="settings", value={"picturesMost": 2})); db.commit()
    assert ask(client, riya, ["many0", "many1", "many2"], "many-key-0004").status_code == 400
    with SessionLocal() as db: db.delete(db.get(M.KV, ("shop", "settings"))); db.commit()
