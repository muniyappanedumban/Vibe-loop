"""L1415 creator early access: OFF = 404; price and window are admin settings; others see a locked card until they pay."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_earn import on, fake_provider  # noqa: F401


def test_early_access(client, admin, riya, monkeypatch):
    pid = client.post("/posts", json={"kind": "thought", "text": "first look"}, headers=riya).json()["id"]
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 5}, headers=riya).status_code == 404      # switch OFF
    monkeypatch.setitem(BASE["features"], "earlyAccess", True); monkeypatch.setitem(BASE["features"], "tips", True); from app.cache import cache; cache.clear()
    import app.monetize_eligibility as ME; monkeypatch.setattr(ME, "eligible", lambda db, u: True)
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 5}, headers=riya).status_code == 409      # no price set yet
    fan = login(client, "u4@demo.vibeloop.app")
    assert client.put("/admin/early-access/settings", json={"pricePaise": 4900, "maxHours": 24}, headers=fan).status_code == 403
    assert client.put("/admin/early-access/settings", json={"pricePaise": 4900, "maxHours": 24}, headers=admin).status_code == 200
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 30}, headers=riya).status_code == 400     # longer than admin allows
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 5}, headers=fan).status_code == 404       # not your Drop
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 5}, headers=riya).status_code == 200
    def seen(h): return client.get(f"/posts/{pid}", headers=h).json()
    p = seen(fan); assert p["earlyAccess"]["locked"] and p["text"] is None and p["earlyAccess"]["pricePaise"] == 4900
    monkeypatch.setitem(BASE["features"], "tips", False); cache.clear(); assert seen(fan)["earlyAccess"]["pricePaise"] is None      # paying is off: no buy button
    monkeypatch.setitem(BASE["features"], "tips", True); cache.clear()
    assert seen(riya)["text"] == "first look"                                                                 # the author always sees it
    on(client, admin)
    o = client.post(f"/posts/{pid}/early-access/buy", json={}, headers=fan); assert o.status_code == 200, o.text
    assert seen(fan)["text"] is None                                                                          # not paid yet: still locked
    with SessionLocal() as db: mark_paid(db, o.json()["orderId"], "razorpay"); db.commit()
    p = seen(fan); assert p["text"] == "first look" and p["earlyAccess"]["unlocked"]
    assert client.post(f"/posts/{pid}/early-access/buy", json={}, headers=fan).status_code == 409             # one payment is enough


def test_a_locked_drop_sends_no_file(client, admin, riya, monkeypatch, tmp_path):
    """26 Dec: the list of files stayed in the answer, so whoever hadn't paid was given the address."""
    from app import models as M, routes_media
    from tests.test_media_privacy import jpeg_with_exif
    import app.monetize_eligibility as ME
    monkeypatch.setattr(routes_media, "MEDIA_DIR", str(tmp_path)); monkeypatch.setattr(ME, "eligible", lambda db, u: True)
    monkeypatch.setitem(BASE["features"], "earlyAccess", True); from app.cache import cache; cache.clear()
    up = client.post("/media", headers=riya, files={"file": ("p.jpg", jpeg_with_exif(), "image/jpeg")}).json()
    pid = client.post("/posts", json={"kind": "photo", "text": "first look", "mediaUrl": up["url"]}, headers=riya).json()["id"]
    with SessionLocal() as db: x = db.get(M.Post, pid); x.canvas = {"hook": {"text": "first look"}}; db.commit()
    assert client.put("/admin/early-access/settings", json={"pricePaise": 4900, "maxHours": 24}, headers=admin).status_code == 200
    fan = login(client, "u4@demo.vibeloop.app"); assert up["id"] in client.get(f"/posts/{pid}", headers=fan).text
    assert client.put(f"/posts/{pid}/early-access", json={"hours": 5}, headers=riya).status_code == 200
    r = client.get(f"/posts/{pid}", headers=fan); assert r.json()["earlyAccess"]["locked"] and up["id"] not in r.text and "first look" not in r.text
    assert up["id"] in client.get(f"/posts/{pid}", headers=riya).text      # its author sees it as always
