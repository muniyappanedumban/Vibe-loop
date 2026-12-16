"""Our apps section: hidden until approved, maker-checker, per-platform links, region targeting, update info."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

PLAY, IOS = "https://play.google.com/store/apps/details?id=store.shopkart.app", "https://apps.apple.com/in/app/shopkart/id000000000"
SHOPKT = {"name": "Shopkart", "tagline": "Shop local", "enabled": True, "order": 1, "android": {"url": PLAY}, "ios": {"url": IOS},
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
    client.put("/admin/app-family/apps/shopkart", headers=admin, json=SHOPKT)
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "go live"})
    assert client.get("/apps/family", headers=riya).json()["enabled"] is False          # still pending
    mk = second_staff(client)
    pend = client.get("/admin/app-family", headers=mk).json()["pending"]; assert len(pend) == 2
    approve_all(client, mk)
    a = client.get("/apps/family?platform=android", headers=riya).json()
    assert a["enabled"] and a["items"][0]["link"] == {"platform": "android", "url": PLAY, "kind": "play_store", "appUrl": None, "package": "store.shopkart.app"}
    assert client.get("/apps/family?platform=ios", headers=riya).json()["items"][0]["link"]["kind"] == "app_store"
    assert client.get("/apps/family?platform=web", headers=riya).json()["enabled"] is False   # no web link → no dead card
    assert [i["id"] for i in a["items"]] == ["shopkart"]                                       # NXA Ride still off, LoopVib never a card
    assert client.post("/apps/family/shopkart/open", headers=riya, json={"platform": "android"}).json()["ok"]
    assert client.get("/admin/app-family", headers=mk).json()["taps"]["shopkart:android"] == 1

def test_maker_cannot_approve_own_change(client, admin, riya):
    mk = second_staff(client)
    c = client.put("/admin/app-family/apps/nxaride", headers=mk, json={**SHOPKT, "name": "NXA Ride"}).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 403
    assert client.post(f"/admin/app-family/changes/{c['id']}/reject", headers=admin, json={"note": "links not final"}).status_code == 200
    assert client.put("/admin/app-family/apps/x1", headers=mk, json={**SHOPKT, "android": {"url": "http://insecure.example"}}).status_code == 400

def test_region_targeting_and_link_off(client, admin, riya):
    mk = second_staff(client)
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "turn on"})
    client.put("/admin/app-family/apps/nxaride", headers=admin, json={**SHOPKT, "name": "NXA Ride", "where": {"scope": "regions", "states": ["Tamil Nadu"]},
                                                                      "android": {"url": "https://example.test/nxa", "enabled": False}, "web": {"url": "https://nxa.example.test", "enabled": True}})
    approve_all(client, mk)
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=riya).json()["id"]).state = "KA"; db.commit()
    assert client.get("/apps/family?platform=android", headers=riya).json()["enabled"] is False      # outside TN
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=riya).json()["id"]).state = "TN"; db.commit()
    it = client.get("/apps/family?platform=android", headers=riya).json()["items"][0]
    assert it["id"] == "nxaride" and it["link"] == {"platform": "web", "url": "https://nxa.example.test", "kind": "link", "appUrl": None}   # Android link off → web

def test_update_info(client, admin):
    mk = second_staff(client)
    client.put("/admin/app-family/apps/vibeloop", headers=admin, json={"name": "LoopVib", "enabled": True, "reason": "release 2.4",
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
    logo = upload(client, admin, "shopkart.png", PNG)["url"]
    assert client.put("/admin/app-family/apps/shopkart", headers=admin, json={**SHOPKT, "iconUrl": logo, "android": {"url": PLAY, "appUrl": "shopkart://home"},
                                                                           "ios": {"url": IOS, "appUrl": "javascript://x"}}).status_code == 400
    client.put("/admin/app-family/apps/shopkart", headers=admin, json={**SHOPKT, "iconUrl": logo, "android": {"url": PLAY, "appUrl": "intent://home#Intent;package=store.shopkart.app;end"},
                                                                    "ios": {"url": IOS, "appUrl": "shopkart://home"}})
    assert client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "placement": "both", "style": "icons",
                                                                        "topIcon": "nope", "reason": "layout"}).status_code == 400
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "placement": "both", "style": "icons", "topIcon": "library",
                                                                 "topLabel": "Apps", "openLabel": "Open", "reason": "layout"})
    approve_all(client, mk)
    r = client.get("/apps/family?platform=ios", headers=riya).json()
    assert r["placement"] == "both" and r["style"] == "icons" and r["top"] == {"icon": "library", "imageUrl": None, "label": "Apps"} and r["openLabel"] == "Open"
    it = r["items"][0]; assert it["iconUrl"] == logo and it["link"]["appUrl"] == "shopkart://home"
    assert client.get(logo, headers=riya).status_code == 200                                    # logo is public once used
    assert client.get("/apps/family?platform=android", headers=riya).json()["items"][0]["link"]["appUrl"].startswith("intent://")

def test_owner_cannot_decide_own_change(client, admin, riya):
    """Default (second person ON): the owner too needs someone else. Fails on the old rule (the owner could approve alone)."""
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=admin).json()["id"]).role = "owner"; db.commit()
    sec = client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "go live"}).json()
    app = client.put("/admin/app-family/apps/shopkart", headers=admin, json=SHOPKT).json()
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
    c = client.put("/admin/app-family/apps/shopkart", headers=mk, json=SHOPKT).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=admin, json={}).status_code == 200
    rm = client.delete("/admin/app-family/apps/shopkart?reason=closing", headers=admin).json()
    assert client.post(f"/admin/app-family/changes/{rm['id']}/approve", headers=admin, json={}).status_code == 403
    assert client.post(f"/admin/app-family/changes/{rm['id']}/approve", headers=mk, json={}).status_code == 200
    assert "shopkart" not in client.get("/admin/app-family", headers=mk).json()["live"]["apps"]

def _public(url):
    with SessionLocal() as db: return db.get(M.MediaFile, url.split("/")[-1].split(".")[0]).public

def test_logo_becomes_public_only_on_approval(client, admin):
    """Fails on the old code, which marked the file public when the change was proposed."""
    from tests.test_v4 import upload, PNG
    mk = second_staff(client)
    no, yes, top = (upload(client, admin, f"{n}.png", PNG)["url"] for n in ("no", "yes", "top"))
    c1 = client.put("/admin/app-family/apps/shopkart", headers=admin, json={**SHOPKT, "iconUrl": no}).json()
    assert _public(no) is False
    assert client.post(f"/admin/app-family/changes/{c1['id']}/reject", headers=mk, json={}).status_code == 200
    assert _public(no) is False                                                             # rejected: never public
    c2 = client.put("/admin/app-family/apps/shopkart", headers=admin, json={**SHOPKT, "iconUrl": yes}).json()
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
    put = lambda h, url: client.put("/admin/app-family/apps/shopkart", headers=h, json={**SHOPKT, "iconUrl": url})
    assert put(admin, other).status_code == 400 and _public(other) is False                 # someone else's private upload
    c = put(admin, mine).json()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 200
    assert put(mk, mine).status_code == 200                                                 # already live: a colleague may keep it
    c = put(admin, held).json()
    with SessionLocal() as db: db.get(M.MediaFile, held.split("/")[-1].split(".")[0]).scan_status = "pending"; db.commit()
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 409
    assert _public(held) is False
    assert c["id"] in [x["id"] for x in client.get("/admin/app-family", headers=mk).json()["pending"]]   # still pending, can be tried again

OFF = {"on": False, "reason": "small team", "confirm": "ONE PERSON CAN APPROVE"}

def make_owner(client, admin):
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=admin).json()["id"]).role = "owner"; db.commit()

def switch(client, h, **kv): return client.put("/admin/app-family/second-person", headers=h, json=kv)

def audits(action):
    with SessionLocal() as db: return [x.detail for x in db.query(M.Audit).filter(M.Audit.action == action).all()]

def test_only_the_owner_switches_second_person(client, admin, riya):
    make_owner(client, admin); mk = second_staff(client)
    v = client.get("/admin/app-family", headers=mk).json()
    assert v["secondPerson"] is True and v["canSwitchSecondPerson"] is False            # default ON
    assert switch(client, mk, **OFF).status_code == 403
    assert switch(client, riya, **OFF).status_code == 403
    for role in ("super_admin", "admin"):
        with SessionLocal() as db: db.get(M.User, client.get("/me", headers=mk).json()["id"]).role = role; db.commit()
        assert switch(client, mk, **OFF).status_code == 403
    assert switch(client, admin, **{**OFF, "confirm": "yes"}).status_code == 400
    assert client.get("/admin/app-family", headers=admin).json()["secondPerson"] is True and not audits("app_family.second_person")
    r = switch(client, admin, **OFF); assert r.status_code == 200 and r.json()["secondPerson"] is False
    assert switch(client, admin, on=True, reason="two people now").json()["secondPerson"] is True      # turning on needs no text
    assert switch(client, admin, on=True, reason="again").status_code == 200
    assert sorted(a.split(" ·")[0] for a in audits("app_family.second_person")) == ["old=off new=on", "old=on new=off"]   # no entry when nothing changed

def test_off_lets_the_proposer_approve_as_a_separate_recorded_step(client, admin, riya):
    make_owner(client, admin); mk = second_staff(client)
    assert switch(client, admin, **OFF).status_code == 200
    c = client.put("/admin/app-family/apps/retired1", headers=mk, json=SHOPKT).json()   # an app already in the live list (the retired listing, R111)
    assert c["status"] == "pending" and not client.get("/admin/app-family", headers=mk).json()["live"]["apps"]["retired1"]["enabled"]   # never automatic
    assert client.post(f"/admin/app-family/changes/{c['id']}/reject", headers=mk, json={}).status_code == 403
    r = client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}); assert r.status_code == 200
    h = next(x for x in r.json()["history"] if x["id"] == c["id"]); assert h["status"] == "approved" and h["selfApproved"] is True
    assert any(c["id"] in x for x in audits("app_family.self_approve")) and not any(c["id"] in x for x in audits("app_family.approve"))
    c2 = client.put("/admin/app-family/section", headers=mk, json={"enabled": True, "title": "Our apps", "reason": "go live"}).json()
    r = client.post(f"/admin/app-family/changes/{c2['id']}/approve", headers=admin, json={}); assert r.status_code == 200
    assert next(x for x in r.json()["history"] if x["id"] == c2["id"])["selfApproved"] is False
    assert client.get("/apps/family?platform=android", headers=riya).json()["enabled"] is True

def test_a_change_stays_under_the_stricter_rule(client, admin):
    make_owner(client, admin); mk = second_staff(client)
    made_on = client.put("/admin/app-family/apps/shopkart", headers=admin, json=SHOPKT).json()
    old = client.put("/admin/app-family/apps/nxaride", headers=admin, json={**SHOPKT, "name": "NXA Ride"}).json()
    with SessionLocal() as db:                                                              # as stored before the switch existed
        r = db.get(M.KV, ("app_family", f"change:{old['id']}")); r.value = {k: v for k, v in r.value.items() if k != "needsSecond"}; db.commit()
    switch(client, admin, **OFF)
    for c in (made_on, old): assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=admin, json={}).status_code == 403
    made_off = client.put("/admin/app-family/apps/third", headers=admin, json={**SHOPKT, "name": "Third"}).json()
    switch(client, admin, on=True, reason="back on")
    assert client.post(f"/admin/app-family/changes/{made_off['id']}/approve", headers=admin, json={}).status_code == 403
    for c in (made_on, old, made_off): assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=mk, json={}).status_code == 200

def test_logo_still_waits_for_approval_when_off(client, admin):
    from tests.test_v4 import upload, PNG
    make_owner(client, admin); switch(client, admin, **OFF)
    logo = upload(client, admin, "solo.png", PNG)["url"]
    c = client.put("/admin/app-family/apps/shopkart", headers=admin, json={**SHOPKT, "iconUrl": logo}).json()
    assert _public(logo) is False
    assert client.post(f"/admin/app-family/changes/{c['id']}/approve", headers=admin, json={}).status_code == 200 and _public(logo) is True

def test_generic_kv_writer_cannot_reach_the_switch(client, admin):
    make_owner(client, admin)
    assert client.put("/admin/kv/app_family/policy", headers=admin, json={"secondPerson": False}).status_code == 400
    assert client.get("/admin/app-family", headers=admin).json()["secondPerson"] is True

def test_proposer_withdraws_own_change_in_both_positions(client, admin, riya):
    make_owner(client, admin); mk = second_staff(client)
    act = lambda h, c, what: client.post(f"/admin/app-family/changes/{c['id']}/{what}", headers=h, json={}).status_code
    before = client.get("/admin/app-family", headers=admin).json()["live"]
    for on in (True, False):
        if not on: assert switch(client, admin, **OFF).status_code == 200
        for h, other in ((admin, mk), (mk, admin)):
            c = client.put("/admin/app-family/apps/shopkart", headers=h, json=SHOPKT).json()
            assert act(other, c, "withdraw") == 403 and act(riya, c, "withdraw") == 403       # only the proposer
            assert act(h, c, "withdraw") == 200
            v = client.get("/admin/app-family", headers=mk).json()
            x = next(i for i in v["history"] if i["id"] == c["id"])
            assert x["status"] == "withdrawn" and x["selfApproved"] is False and c["id"] not in [i["id"] for i in v["pending"]]
            assert any(c["id"] in d for d in audits("app_family.withdraw"))
            assert not any(c["id"] in d for k in ("approve", "self_approve", "reject") for d in audits(f"app_family.{k}"))
            assert [act(u, c, w) for u in (h, other) for w in ("approve", "reject", "withdraw")] == [404] * 6      # final
        assert client.get("/admin/app-family", headers=admin).json()["live"] == before                             # nothing went live
    done = client.put("/admin/app-family/apps/shopkart", headers=admin, json=SHOPKT).json()
    assert act(mk, done, "approve") == 200 and act(admin, done, "withdraw") == 404             # a decided change can't be withdrawn

def test_our_own_apps_start_off_and_go_to_the_right_people(client, admin, riya, monkeypatch):
    """16 Dec: five own apps with their store pages, all OFF; partner apps go to stores or drivers; Android gets the app's name; a removed one stays away."""
    import pathlib, re
    from app import make_send, routes_app_family as F
    food, shop = F.OWN_APPS[0][0], F.OWN_APPS[1][0]
    ts = (pathlib.Path(__file__).parents[2] / "mobile/src/lib/sisterApps.ts").read_text()
    assert re.findall(r"'([\w.]+)'", re.search(r"PACKAGES = \[(.*?)\]", ts).group(1)) == [a[3] for a in F.OWN_APPS]
    mk = second_staff(client); apps = client.get("/admin/app-family", headers=mk).json()["live"]["apps"]
    assert all(apps[a[0]]["enabled"] is False for a in F.OWN_APPS) and apps[food]["ios"]["kind"] == "app_store"
    client.put("/admin/app-family/section", headers=admin, json={"enabled": True, "title": "Our apps", "reason": "turn on"})
    for aid in (food, shop):
        x = {k: v for k, v in apps[aid].items() if k in F.AppIn.model_fields}
        for p in ("android", "ios", "web"): x[p].pop("kind", None)
        r = client.put(f"/admin/app-family/apps/{aid}", headers=admin, json={**x, "enabled": True, "reason": "turn on"}); assert r.status_code == 200, r.text
    approve_all(client, mk); see = lambda p="android": client.get(f"/apps/family?platform={p}", headers=riya).json()["items"]      # noqa: E731
    monkeypatch.setattr(make_send, "people_ids", lambda db, who, ids: set())
    assert [i["id"] for i in see()] == [food] and see()[0]["link"]["package"] == F.OWN_APPS[0][3] and "package" not in see("ios")[0]["link"] and F.OWN_APPS[0][5] in see("ios")[0]["link"]["url"]
    monkeypatch.setattr(make_send, "people_ids", lambda db, who, ids: set(ids) if who == "stores" else set())
    assert [i["id"] for i in see()] == [food, shop]
    client.delete("/admin/app-family/apps/nxadriver?reason=not%20now", headers=admin); approve_all(client, mk)
    left = client.get("/admin/app-family", headers=mk).json()["live"]["apps"]; assert "nxadriver" not in left and F.OWN_APPS[2][0] in left
