"""266-place motion config: defaults in /app-config, validated keys, admin artwork slots (images only, scanned, scheduled)."""
from app import motion_cfg as MC
from app.db import SessionLocal
from app import models as M


def test_catalogue_and_defaults(client):
    assert len(MC.CATALOGUE) == 948 and len(MC.KEYS) == 948 and len(MC.SLOTS) >= 10
    c = client.get("/app-config").json()["motion"]
    assert len(c["places"]) == 948 and c["places"]["admin.festival_header"] is False and c["places"]["glow.like"] is True


def test_validation(client, admin):
    put = lambda body: client.put("/admin/config/base", headers=admin, json={"motion": body})
    assert put({"places": {"nope.key": True}}).status_code == 400
    assert put({"areas": {"glow-feed": "yes"}}).status_code == 400
    assert put({"enabled": False}).status_code == 400   # master switch lives in theme.*.motion.enabled
    assert put({"areas": {"glow-feed": False}, "places": {"glow.like": False}}).status_code in (200, 201)
    c = client.get("/app-config").json()["motion"]
    assert c["areas"]["glow-feed"] is False and c["places"]["glow.like"] is False and c["places"]["hush.typing"] is True
    put({"areas": {"glow-feed": True}, "places": {"glow.like": True}})


def test_asset_slots(client, admin, riya):
    k = MC.SLOTS[0]
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/x.png"}, headers=riya).status_code == 403
    assert client.put("/admin/motion/assets/glow.like", json={"mediaUrl": None}, headers=admin).status_code == 404
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/missing.png"}, headers=admin).status_code == 400
    db = SessionLocal(); u = db.query(M.User).filter(M.User.email == "admin@vibeloop.app").one()
    db.add(M.MediaFile(id="mtnart1", owner_id=u.id, mime="image/png", size=10, kind="image", scan_status="clean"))
    db.add(M.MediaFile(id="mtnvid1", owner_id=u.id, mime="video/mp4", size=10, kind="video", scan_status="clean")); db.commit(); db.close()
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/mtnvid1.mp4"}, headers=admin).status_code == 400
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/mtnart1.png", "startAt": 5, "endAt": 4}, headers=admin).status_code == 400
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/mtnart1.png", "alt": "Diwali"}, headers=admin).status_code == 200
    assert client.get("/motion/assets").json()[k]["url"] == "/media/mtnart1.png"
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": "/media/mtnart1.png", "startAt": M.now_ms() + 86_400_000}, headers=admin).status_code == 200
    assert k not in client.get("/motion/assets").json()   # scheduled for tomorrow
    assert client.put(f"/admin/motion/assets/{k}", json={"mediaUrl": None}, headers=admin).json()["asset"] is None


def test_r72_new_motions_are_off_until_switched_on():
    """R72 (owner confirmed 2 Dec): 626 new places (300 app, 326 Ads Manager) join the ONE catalogue, every one OFF by default; the
    existing 266 keep their defaults. Mobile and server catalogues stay identical."""
    import json, pathlib
    from app import motion_cfg as MC
    new = [r for r in MC.CATALOGUE if ".r72_" in r["key"]]
    assert len(new) == 626 and all(r["default"] is False and r["area"].startswith("r72-") for r in new)
    root = pathlib.Path(__file__).resolve().parents[2]
    assert json.loads((root / "mobile/src/lib/motionCatalogue.json").read_text()) == MC.CATALOGUE
