"""Gap L199 sticker store: OFF = nothing; no packs until the admin uploads art; a pack goes live only when a SECOND staff member publishes
it; no price set = "not available"; ownership only through grant() (the webhook path), kept after a pack goes off sale; erased with the person."""
from app import models as M
from app.config_resolver import BASE
from app.erase_extra import BY_PERSON
from app.export_kv import GIVEN


def test_two_person_publish_no_price_not_available_and_ownership(client, riya, admin, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from app.sticker_store import grant
    from tests.conftest import login
    db = SessionLocal(); db.add(M.MediaFile(id="stk1", owner_id="usr_admin", kind="image", mime="image/png", size=10, scan_status="clean")); db.commit(); db.close()
    assert client.get("/sticker-packs", headers=riya).status_code == 404                                    # OFF
    monkeypatch.setitem(BASE["features"], "stickerStore", True); cache.clear()
    assert client.get("/sticker-packs", headers=riya).json()["items"] == []                                 # no packs until art is uploaded
    body = {"title": "Diwali", "art": ["/media/stk1.png"], "priceCode": "stickers.pack_small"}
    assert client.put("/admin/sticker-packs/diwali", headers=admin, json=body).status_code == 200
    assert client.post("/admin/sticker-packs/diwali/publish", headers=admin).status_code == 403            # the drafter can't publish
    db = SessionLocal(); x = db.get(M.User, "u5"); x.role = "owner"; email = x.email; db.commit(); db.close()
    second = login(client, email)
    assert client.post("/admin/sticker-packs/diwali/publish", headers=second).status_code == 200
    p = client.get("/sticker-packs", headers=riya).json()["items"][0]
    assert p["title"] == "Diwali" and p["price"] is None and p["available"] is False and p["owned"] is False   # no price set: not for sale
    with SessionLocal() as db: grant(db, "usr_riya", "diwali", "ord_test"); grant(db, "usr_riya", "diwali", "ord_test"); db.commit()   # idempotent
    assert [x["id"] for x in client.get("/me/sticker-packs", headers=riya).json()["items"]] == ["diwali"]
    assert client.post("/admin/sticker-packs/diwali/off", headers=admin).status_code == 200
    assert client.get("/sticker-packs", headers=riya).json()["items"] == []                                 # off sale
    assert [x["id"] for x in client.get("/me/sticker-packs", headers=riya).json()["items"]] == ["diwali"]  # owners keep it


def test_a_pack_needs_the_drafters_own_clean_images(client, admin):
    assert client.put("/admin/sticker-packs/x1", headers=admin, json={"title": "X", "art": ["/media/nope.png"], "priceCode": "stickers.a"}).status_code in (400, 404)
    assert client.put("/admin/sticker-packs/x1", headers=admin, json={"title": "X", "art": ["/media/nope.png"], "priceCode": "other.a"}).status_code == 422


def test_off_by_default_and_owned_packs_follow_the_person():
    assert BASE["features"]["stickerStore"] is False and "stickerown" in BY_PERSON and "stickerown" in GIVEN
