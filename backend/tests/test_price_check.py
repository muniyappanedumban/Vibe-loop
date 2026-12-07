"""R71 priceCheck: a price far from similar items is mentioned to the seller; nothing is refused or changed. OFF."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.price_check import LEAST, odd


def test_odd():
    usual = [10000 + 500 * i for i in range(LEAST)]
    assert odd(14900, usual) is None and odd(1490000, usual) == "high" and odd(149, usual) == "low"
    assert odd(1490000, usual[:-1]) is None and odd(0, usual) is None                      # too few to compare with; free is free
    assert odd(14900 * 5, usual) is None                                                   # dear, but not a slip
    assert odd(1490000, usual[:-1] + [10**7]) == "high"                                    # one wild price doesn't hide the next


def test_seller_is_told_and_nothing_is_refused(client, admin, riya, monkeypatch):
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    with SessionLocal() as db:
        mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="application/zip", size=10, kind="file"))
        ids = [M.nid("p") for _ in range(LEAST)]
        db.add_all([M.Product(id=i, creator_id="u4", title="t", desc="", price=14900, media_url=None, kind="digital") for i in ids]); db.commit()
    try:
        item = {"title": "Presets", "price": 1490000, "mediaUrl": f"/media/{mid}.zip", "rightsDeclared": True}      # a paid file needs the seller's word that they may sell it
        r = client.post("/store/products", json=item, headers=riya); assert r.status_code == 200 and r.json()["priceNote"] is None, r.text   # OFF
        from app import config; from app.cache import cache; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()      # the switch is read through the cached config
        monkeypatch.setitem(BASE["features"], "priceCheck", True)
        r = client.post("/store/products", json=item, headers=riya).json()
        assert "much higher" in r["priceNote"] and r["price"]["amount"] == 1490000 and r["active"]                                 # listed as asked
        assert client.patch(f"/store/products/{r['id']}", json={"title": "Preset"}, headers=riya).json()["priceNote"] is None      # price not touched
        assert client.patch(f"/store/products/{r['id']}", json={"price": 14900}, headers=riya).json()["priceNote"] is None
        assert "much lower" in client.patch(f"/store/products/{r['id']}", json={"price": 149}, headers=riya).json()["priceNote"]
        ids.append(r["id"])
    finally:
        with SessionLocal() as db: db.query(M.Product).filter((M.Product.id.in_(ids)) | (M.Product.title.in_(("Presets", "Preset")))).delete(); db.commit()
