"""266-place motion config: defaults in /app-config, validated keys, admin artwork slots (images only, scanned, scheduled)."""
import json, pathlib

from app import motion_cfg as MC
from app.db import SessionLocal
from app import models as M

# An explicit expected count, changed on purpose (and logged in CHANGED_EXPECTATIONS) whenever motion keys are added.
# The server catalogue and its mirror file must both equal it, so a key added in one place only fails here.
CATALOGUE_ROWS = 1385      # + both.raji_orb_breath (19 Dec redesign); + 8 hush.mood_* / both.mood_picker_cell (vibeloop8 26 Dec, LoopVib Chat effects; behind chatMoodSet / chatSendFx OFF)
MIRROR_ROWS = len(json.loads((pathlib.Path(__file__).resolve().parents[1] / "app" / "data" / "motion_catalogue.json").read_text()))
assert MIRROR_ROWS == CATALOGUE_ROWS, "app/data/motion_catalogue.json and the expected count differ: log the change in CHANGED_EXPECTATIONS"


def test_catalogue_and_defaults(client):
    assert len(MC.CATALOGUE) == CATALOGUE_ROWS and len(MC.KEYS) == CATALOGUE_ROWS and len(MC.SLOTS) >= 10
    c = client.get("/app-config").json()["motion"]
    assert len(c["places"]) == CATALOGUE_ROWS and c["places"]["admin.festival_header"] is False and c["places"]["glow.like"] is True


def test_validation(client, admin):
    put = lambda body: client.put("/admin/config/base", headers=admin, json={"motion": body})
    assert put({"places": {"nope.key": True}}).status_code == 400
    assert put({"areas": {"glow-feed": "yes"}}).status_code == 400
    assert put({"enabled": False}).status_code == 400   # master switch lives in theme.*.motion.enabled
    assert put({"areas": {"glow-feed": False}, "places": {"glow.like": False}}).status_code in (200, 201)
    c = client.get("/app-config").json()["motion"]
    assert c["areas"]["glow-feed"] is False and c["places"]["glow.like"] is False and c["places"]["hush.chats_list"] is True   # untouched ON key (hush.typing went OFF in the R124 interaction pass)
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


def test_reduced_and_user_control(client, admin, riya):
    put = lambda body, h=admin: client.put("/admin/config/base", headers=h, json={"motion": body})
    off = {"social": False, "chat": False}
    c = client.get("/app-config").json()["motion"]
    assert c["reduced"] == off and c["userControl"] == off
    assert put({"reduced": {"social": "yes"}}).status_code == 400
    assert put({"userControl": {"glow": True}}).status_code == 400
    assert put({"userControl": {"chat": True}}, riya).status_code == 403
    try:
        assert put({"reduced": {"chat": True}, "userControl": {"social": True}}).status_code in (200, 201)
        c = client.get("/app-config").json()["motion"]
        assert c["reduced"] == {"social": False, "chat": True} and c["userControl"] == {"social": True, "chat": False}
        assert len(c["places"]) == len(__import__("app.motion_cfg", fromlist=["KEYS"]).KEYS)   # the whole catalogue (948 today)
    finally: put({"reduced": off, "userControl": off})


def test_r124_master_kill_switch_and_games_area():
    """R124: one app-wide master (games included) and a Games area switch, both validated like the rest."""
    from app import motion_cfg as MC
    assert MC.DEFAULT["master"] is True and MC.GAMES in MC.AREAS
    assert MC.validate({"master": False, "areas": {"games": False}}) is None
    assert MC.validate({"master": "no"}) is not None and MC.validate({"areas": {"nope": False}}) is not None


def test_moments_family_210_keys_all_off():   # R114 port (vibeloop1): the 210 "drawings that move once" kept as catalogue keys, OFF
    m = [r for r in MC.CATALOGUE if r["key"].startswith("both.moment_")]   # (an older "moments-magic-filters" area exists; these are keyed both.moment_*)
    assert len(m) == 210 and all(r["default"] is False and r["key"].startswith("both.moment_") for r in m)
    assert {r["area"] for r in m} == {"moments-onetap", "moments-worthit", "moments-adsloc"}


def test_heavy_motion_on_low_end_phones_is_an_admin_switch_off_by_default(client, admin):
    """R190 Skyline (preview "Heavy motion on low-end phones"): motion.heavyLowEnd, default OFF; only true/false accepted."""
    assert MC.DEFAULT["heavyLowEnd"] is False
    assert MC.validate({"heavyLowEnd": True}) is None and MC.validate({"heavyLowEnd": "yes"}) is not None
