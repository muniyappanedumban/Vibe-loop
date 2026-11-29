"""Our apps section: hidden until approved, maker-checker, per-platform links, region targeting, update info."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

PLAY, IOS = "https://play.google.com/store/apps/details?id=store.dendo.app", "https://apps.apple.com/in/app/dendo/id000000000"
DENDO = {"name": "Dendo", "tagline": "Shop local", "enabled": True, "order": 1, "android": {"url": PLAY}, "ios": {"url": IOS},
         "where": {"scope": "global"}, "reason": "launch card"}

def second_staff(client):
    h = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).role = "marketing_admin"; db.commit()
    return h

def approve_all(client, h):
    for c in client.get("/admin/app-family", headers=h).json()["pending"]:
        assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=h, json={"note": "ok"}).status_code == 200

def test_hidden_until_approved_and_platform_links(client, admin, riya):
    assert client.get("/apps/family?platform=android", headers=riya).json() == {"enabled": False, "items": []}
    client.put("/admin/app-family/apps/dendo", headers=admin, json=DENDO)
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "go live"})
    assert client.get("/apps/family", headers=riya).json()["enabled"] is False          # still pending
    mk = second_staff(client)
    pend = client.get("/admin/app-family", headers=mk).json()["pending"]; assert len(pend) == 2
    approve_all(client, mk)
    a = client.get("/apps/family?platform=android", headers=riya).json()
    assert a["enabled"] and a["items"][0]["link"] == {"platform": "android", "url": PLAY, "kind": "play_store", "appUrl": None}
    assert client.get("/apps/family?platform=ios", headers=riya).json()["items"][0]["link"]["kind"] == "app_store"
    assert client.get("/apps/family?platform=web", headers=riya).json()["enabled"] is False   # no web link → no dead card
    assert [i["id"] for i in a["items"]] == ["dendo"]                                       # NXA Ride still off, VibeLoop never a card
    assert client.post("/apps/family/dendo/open", headers=riya, json={"platform": "android"}).json()["ok"]
    assert client.get("/admin/app-family", headers=mk).json()["taps"]["dendo:android"] == 1

def test_maker_cannot_approve_own_change(client, admin, riya):
    mk = second_staff(client)
    c = client.put("/admin/app-family/apps/nxaride", headers=mk, json={**DENDO, "name": "NXA Ride"}).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 403
    assert client.post(f"/admin/app-family/changes/{c['id']}/reject", headers=admin, json={"note": "links not final"}).status_code == 200
    assert client.put("/admin/app-family/apps/x1", headers=mk, json={**DENDO, "android": {"url": "http://insecure.example"}}).status_code == 400

def test_region_targeting_and_link_off(client, admin, riya):
    mk = second_staff(client)
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "turn on"})
    client.put("/admin/app-family/apps/nxaride", headers=admin, json={**DENDO, "name": "NXA Ride", "where": {"scope": "regions", "states": ["Tamil Nadu"]},
                                                                      "android": {"url": "https://example.test/nxa", "enabled": False}, "web": {"url": "https://nxa.example.test", "enabled": True}})
    approve_all(client, mk)
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=riya).json()["id"]).state = "KA"; db.commit()
    assert client.get("/apps/family?platform=android", headers=riya).json()["enabled"] is False      # outside TN
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=riya).json()["id"]).state = "TN"; db.commit()
    it = client.get("/apps/family?platform=android", headers=riya).json()["items"][0]
    assert it["id"] == "nxaride" and it["link"] == {"platform": "web", "url": "https://nxa.example.test", "kind": "link", "appUrl": None}   # Android link off → web

def test_update_info(client, admin):
    mk = second_staff(client)
    client.put("/admin/app-family/apps/vibeloop", headers=admin, json={"name": "VibeLoop", "enabled": True, "reason": "release 2.4",
               "android": {"url": "https://play.google.com/store/apps/details?id=app.vibeloop.mobile", "latestVersion": "2.4.0", "minVersion": "2.0.0"}})
    approve_all(client, mk)
    r = client.get("/apps/update?platform=android&version=2.3.9").json()
    assert r["updateAvailable"] and not r["required"] and r["kind"] == "play_store" and r["latest"] == "2.4.0"
    assert client.get("/apps/update?platform=android&version=1.9").json()["required"]
    assert not client.get("/apps/update?platform=android&version=2.4.0").json()["updateAvailable"]
    assert client.get("/apps/update?platform=ios&version=1.0").json()["updateAvailable"] is False    # no iOS release set

def test_layout_app_links_and_logo_upload(client, admin, riya):
    from tests.test_v4 import upload, PNG
    mk = second_staff(client)
    logo = upload(client, admin, "dendo.png", PNG)["url"]
    assert client.put("/admin/app-family/apps/dendo", headers=admin, json={**DENDO, "iconUrl": logo, "android": {"url": PLAY, "appUrl": "dendo://home"},
                                                                           "ios": {"url": IOS, "appUrl": "javascript://x"}}).status_code == 400
    client.put("/admin/app-family/apps/dendo", headers=admin, json={**DENDO, "iconUrl": logo, "android": {"url": PLAY, "appUrl": "intent://home#Intent;package=store.dendo.app;end"},
                                                                    "ios": {"url": IOS, "appUrl": "dendo://home"}})
    assert client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "placement": "both", "style": "icons",
                                                                        "topIcon": "nope", "reason": "layout"}).status_code == 400
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "placement": "both", "style": "icons", "topIcon": "library",
                                                                 "topLabel": "Apps", "openLabel": "Open", "reason": "layout"})
    approve_all(client, mk)
    r = client.get("/apps/family?platform=ios", headers=riya).json()
    assert r["placement"] == "both" and r["style"] == "icons" and r["top"] == {"icon": "library", "imageUrl": None, "label": "Apps"} and r["openLabel"] == "Open"
    it = r["items"][0]; assert it["iconUrl"] == logo and it["link"]["appUrl"] == "dendo://home"
    assert client.get(logo, headers=riya).status_code == 200                                    # logo is public once used
    assert client.get("/apps/family?platform=android", headers=riya).json()["items"][0]["link"]["appUrl"].startswith("intent://")

def test_owner_cannot_decide_own_change(client, admin, riya):
    """Owner decision 29 Nov 2026: always a different second person. Fails on the old rule (the owner could approve alone)."""
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=admin).json()["id"]).role = "owner"; db.commit()
    sec = client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "go live"}).json()
    app = client.put("/admin/app-family/apps/dendo", headers=admin, json=DENDO).json()
    for c in (sec, app):
        for d in ("approve", "reject"):
            assert client.post(f"/admin/app-family/changes/{c['id']}/{d}", headers=admin, json={"note": "me"}).status_code == 403
    assert {c["id"] for c in client.get("/admin/app-family", headers=admin).json()["pending"]} >= {sec["id"], app["id"]}
    assert client.get("/apps/family?platform=android", headers=riya).json()["enabled"] is False
    approve_all(client, second_staff(client))
    assert client.get("/apps/family?platform=android", headers=riya).json()["enabled"] is True

def test_owner_decides_someone_elses_change_and_removal_needs_two(client, admin):
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=admin).json()["id"]).role = "owner"; db.commit()
    mk = second_staff(client)
    c = client.put("/admin/app-family/apps/dendo", headers=mk, json=DENDO).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=admin, json={}).status_code == 200
    rm = client.delete("/admin/app-family/apps/dendo?reason=closing", headers=admin).json()
    assert client.post(f"/admin/app-family/changes/{rm['id']}/approve", headers=admin, json={}).status_code == 403
    assert client.post(f"/admin/app-family/changes/{rm['id']}/approve", headers=mk, json={}).status_code == 200
    assert "dendo" not in client.get("/admin/app-family", headers=mk).json()["live"]["apps"]

def _public(url):
    with SessionLocal() as db: return db.get(M.MediaFile, url.split("/")[-1].split(".")[0]).public

def test_logo_becomes_public_only_on_approval(client, admin):
    """Fails on the old code, which marked the file public when the change was proposed."""
    from tests.test_v4 import upload, PNG
    mk = second_staff(client)
    no, yes, top = (upload(client, admin, f"{n}.png", PNG)["url"] for n in ("no", "yes", "top"))
    c1 = client.put("/admin/app-family/apps/dendo", headers=admin, json={**DENDO, "iconUrl": no}).json()
    assert _public(no) is False
    assert client.post(f"/admin/app-family/changes/{c1['id']}/reject", headers=mk, json={}).status_code == 200
    assert _public(no) is False                                                             # rejected: never public
    c2 = client.put("/admin/app-family/apps/dendo", headers=admin, json={**DENDO, "iconUrl": yes}).json()
    c3 = client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "topImageUrl": top, "reason": "top image"}).json()
    assert _public(yes) is False and _public(top) is False
    assert client.post(f"/admin/app-family/changes/{c2['id']}/approve", headers=mk, json={}).status_code == 200
    assert _public(yes) is True and _public(top) is False                                   # only what was approved
    assert client.post(f"/admin/app-family/changes/{c3['id']}/approve", headers=mk, json={}).status_code == 200
    assert _public(top) is True

def test_logo_rules(client, admin):
    from tests.test_v4 import upload, PNG
    mk = second_staff(client)
    mine, other, held = (upload(client, h, f"{n}.png", PNG)["url"] for h, n in ((admin, "mine"), (mk, "other"), (admin, "held")))
    put = lambda h, url: client.put("/admin/app-family/apps/dendo", headers=h, json={**DENDO, "iconUrl": url})
    assert put(admin, other).status_code == 400 and _public(other) is False                 # someone else's private upload
    c = put(admin, mine).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 200
    assert put(mk, mine).status_code == 200                                                 # already live: a colleague may keep it
    c = put(admin, held).json()
    with SessionLocal() as db: db.get(M.MediaFile, held.split("/")[-1].split(".")[0]).scan_status = "pending"; db.commit()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 409
    assert _public(held) is False
    assert c["id"] in [x["id"] for x in client.get("/admin/app-family", headers=mk).json()["pending"]]   # still pending, can be tried again
