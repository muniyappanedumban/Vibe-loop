"""Gap L199 sticker store: OFF = nothing; no packs until the admin uploads art; a pack goes live only when a SECOND staff member publishes
it; no price set = "not available"; ownership only through grant() (the webhook path), kept after a pack goes off sale; erased with the person."""
from app import models as M
from app.config_resolver import BASE
from app.erase_extra import BY_PERSON
from app.export_kv import GIVEN


def rights(pid, status="APPROVED"):
    """The pack's record in the rights register (filing and approving it is covered in test_rights.py)."""
    from app.db import SessionLocal
    from app.rights import MediaAsset
    with SessionLocal() as db:
        db.merge(MediaAsset(id="ra_" + pid, type="sticker", ref_id=pid, title=pid, rights_holder="LoopVib", source="own", license_name="Own work", perm_in_app=True, perm_edit=True, status=status, created_by="usr_admin", created_handle="@admin")); db.commit()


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
    r = client.post("/admin/sticker-packs/diwali/publish", headers=second)
    assert r.status_code == 409 and "rights" in r.json()["detail"]                                         # RIGHTS-3: no approved rights, no publish
    rights("diwali")
    assert client.post("/admin/sticker-packs/diwali/publish", headers=second).status_code == 200
    rights("diwali", "SUSPENDED"); assert client.get("/sticker-packs", headers=riya).json()["items"] == []         # rights withdrawn: off the shelf at once
    rights("diwali")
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


def test_quote_needs_a_pack_and_only_the_webhook_path_grants_it(client, riya, dated, monkeypatch):   # dated: buying is for adults (price_book.adults_only)
    """Part 2: the "stickers" item is OFF at ₹0 (no price invented); a quote line needs a pack id and the pack's own price code; a paid
    order grants the pack only through price_book.on_paid, once."""
    from sqlalchemy import select
    from app import price_book as PB
    from app.cache import cache
    from app.db import SessionLocal
    from app.sticker_store import owns
    assert ("stickers", PB._A, "Sticker pack", 0, False) in PB.SEED and "stickers" in PB.PROPOSED
    client.get("/pricing", headers=riya)                                                                   # the book is loaded
    with SessionLocal() as db:
        assert db.get(PB.PriceItem, "stickers.sticker_pack").active is False                              # OFF until the admin publishes a price
        db.merge(M.KV(ns="stickerpack", key="holi", value={"draft": None, "live": {"title": "Holi", "art": [], "priceCode": "stickers.sticker_pack"}, "history": []}))
        it = db.get(PB.PriceItem, "stickers.sticker_pack"); it.active, it.price = True, 2900; db.commit()  # as if published (test only)
    monkeypatch.setattr(PB, "_bad_lines", lambda db: [])     # a PROPOSED line is forced OFF by the book; for this test only, as if the owner approved it
    monkeypatch.setitem(BASE["features"], "stickerStore", True); cache.clear()
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "stickers.sticker_pack"}]}).status_code == 400        # no pack
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "stickers.sticker_pack", "pack": "nope"}]}).status_code == 400
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "stickers.sticker_pack", "pack": "holi"}]}).status_code == 400   # no approved rights
    rights("holi")
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "stickers.sticker_pack", "pack": "holi"}]})
    assert q.status_code == 200, q.text
    assert q.json()["lines"][0]["pack"] == "holi"
    with SessionLocal() as db:
        assert not owns(db, "usr_riya", "holi")                                                            # a quote gives nothing
        o = M.Order(user_id="usr_riya", kind="service", ref_id="q", creator_id=None, amount=2900, currency="INR", provider="razorpay", status="paid", test_mode=True)
        db.add(o); db.flush()
        qq = db.get(PB.ServiceQuote, q.json()["id"]); qq.order_id = o.id; db.flush()
        PB.on_paid(db, o); PB.on_paid(db, o); db.commit()
        assert owns(db, "usr_riya", "holi")
        assert len(db.scalars(select(M.KV).where(M.KV.ns == "stickerown", M.KV.key == "usr_riya:holi")).all()) == 1
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": "stickers.sticker_pack", "pack": "holi"}]}).status_code == 400   # owned


def test_erasing_the_drafter_keeps_published_art_and_drops_drafts(client, admin, monkeypatch):
    """vibeloop8's LOW (vibeloop1: the narrow exemption): art of a LIVE pack stays when the staff member who drafted it is erased;
    art only in a draft goes with them. The same rule covers live VibeMarks art."""
    from app.db import SessionLocal
    from app.routes_trust import purge_user
    with SessionLocal() as db:
        x = db.get(M.User, "u5"); x.role = "owner"
        for i in ("stkpub", "stkdraft", "vmpub"): db.add(M.MediaFile(id=i, owner_id="u5", kind="image", mime="image/png", size=10, scan_status="clean"))
        db.merge(M.KV(ns="stickerpack", key="pubpack", value={"draft": {"title": "D", "art": ["/media/stkdraft.png"], "priceCode": "stickers.a", "by": "u5"},
                                                             "live": {"title": "P", "art": ["/media/stkpub.png"], "priceCode": "stickers.a"}, "history": []}))
        db.merge(M.KV(ns="vibemark", key="VL_NAV_HOME", value={"draft": None, "live": {"light": "/media/vmpub.png", "alt": "Home"}, "history": []}))
        db.commit()
        purge_user(db, db.get(M.User, "u5"), "test"); db.commit()
        assert db.get(M.MediaFile, "stkpub").scan_status == "clean" and db.get(M.MediaFile, "vmpub").scan_status == "clean"   # live: kept
        assert db.get(M.MediaFile, "stkdraft").scan_status == "blocked"                                                          # draft: gone
