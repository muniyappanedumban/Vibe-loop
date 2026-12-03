"""V4: a VibeMoji with a picture staff uploaded."""
from app import models as M
from app.db import SessionLocal

def media(mid, **kw):
    with SessionLocal() as db: db.merge(M.MediaFile(**{"id": mid, "owner_id": "usr_admin", "mime": "image/png", "size": 2000, "kind": "image", "scan_status": "clean", **kw})); db.commit()
    return f"/media/{mid}.png"

def test_a_picture_is_set_shown_and_taken_back(client, admin, riya):
    ok = media("vmart1"); put = lambda i, url, h=admin: client.put(f"/admin/vibemoji/pictures/{i}", headers=h, json={"mediaUrl": url, "reason": "festival"})  # noqa: E731
    seen = lambda: client.get("/app-config").json()["vibemojiPictures"]  # noqa: E731
    assert put(7, ok, riya).status_code == 403 and put(1001, ok).status_code == 422 and put(0, ok).status_code == 422
    assert put(7, "https://example.com/a.png").status_code == 400 and put(7, media("vmvid", mime="video/mp4")).status_code == 400 and put(7, media("vmsvg", mime="image/svg+xml")).status_code == 400
    assert put(7, media("vmheld", scan_status="pending")).status_code == 409 and put(7, media("vmbig", size=300_001)).status_code == 413
    with SessionLocal() as db: assert db.get(M.MediaFile, "vmbig").public is False      # refused: nothing was made public
    assert put(7, "/media/vmart1").json() == {"7": ok}      # a link without its ending gets one
    assert put(7, ok).json() == {"7": ok} == client.get("/admin/vibemoji/pictures", headers=admin).json() and seen() == {}      # OFF: nobody sees it
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    on = {**base, "features": {**(base.get("features") or {}), "vibemojiPictures": True}}
    assert client.put("/admin/config/base", headers=admin, json=on).status_code == 200 and seen() == {"7": ok}
    with SessionLocal() as db: assert db.get(M.MediaFile, "vmart1").public is True
    assert put(7, None).json() == {} == seen()

def test_taken_out_of_the_pickers(client, admin, riya):
    put = lambda i, on, h=admin: client.put(f"/admin/kv/emoji/{i}", headers=h, json={"enabled": on, "name": "x"}).status_code  # noqa: E731
    seen = lambda: client.get("/app-config").json()["vibemojiHidden"]  # noqa: E731
    was = seen(); assert put(12, False, riya) == 403 and 12 not in was and put(12, False) == 200 and put(13, True) == 200
    assert seen() == sorted([*was, 12]); assert put("junk", False) == 200 and put(1001, False) == 200 and seen() == sorted([*was, 12])
    assert put(12, True) == 200 and seen() == was
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "emoji", M.KV.key.in_(["12", "13", "junk", "1001"])).delete(); db.commit()
