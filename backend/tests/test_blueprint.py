"""EM-03 Blueprint: validation (allowlist, props, actions), versions, two-person publish, schedule, % and user rollout,
restore, archive, switch, user endpoint."""
from app import routes_blueprint as B, models as M
from app.db import SessionLocal
import time
from app.security import make_access

def staff(uid, role="super_admin"):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role=role, password_hash="!x")); db.commit()
        return {"Authorization": f"Bearer {make_access(db.get(M.User, uid), auth=int(time.time()))}"}

SPEC = {"sections": [{"id": "hello", "component": "banner", "props": {"title": "Pongal week", "tone": "brand", "action": {"type": "navigate", "screen": "Festcraft"}}},
                     {"id": "feed", "component": "feed", "props": {"source": "local", "pageSize": 20}},
                     {"id": "btns", "component": "buttons", "props": {"items": [{"label": "Help", "action": {"type": "url", "url": "https://vibeloop.dendoadd.in/help"}}]}}]}

def draft(c, h, spec=SPEC, screen="Home"):
    return c.post("/admin/blueprint", json={"screen": screen, "platform": "glow", "spec": spec}, headers=h)

def test_validation_refuses_unsafe_or_unknown(client, admin):
    bad = [{"sections": [{"id": "x", "component": "webview", "props": {}}]},
           {"sections": [{"id": "x", "component": "banner", "props": {"title": "<script>"}}]},
           {"sections": [{"id": "x", "component": "banner", "props": {"title": "Hi", "action": {"type": "url", "url": "http://evil.test"}}}]},
           {"sections": [{"id": "x", "component": "banner", "props": {"title": "Hi", "onPress": "eval()"}}]},
           {"sections": [{"id": "x", "component": "spacer", "props": {"size": 8}}, {"id": "x", "component": "spacer", "props": {"size": 8}}]},
           {"sections": [{"id": "x", "component": "banner", "props": {"title": "Hi", "image": "https://cdn.evil.test/a.png"}}]}]
    for spec in bad: assert client.post("/admin/blueprint/validate", json={"screen": "Home", "platform": "glow", "spec": spec}, headers=admin).status_code == 400, spec
    ok = client.post("/admin/blueprint/validate", json={"screen": "Home", "platform": "glow", "spec": SPEC}, headers=admin).json()
    assert ok["ok"] and ok["spec"]["sections"][0]["props"]["action"] == {"type": "navigate", "screen": "Festcraft", "params": {}}

def test_two_person_publish_rollout_schedule_restore(client, admin, riya):
    other = staff("usr_bp_staff")
    v1 = draft(client, admin).json(); assert v1["version"] == 1 and v1["status"] == "draft"
    assert client.post(f"/admin/blueprint/{v1['id']}/publish", json={}, headers=admin).status_code == 403          # author can't publish
    assert client.post(f"/admin/blueprint/{v1['id']}/publish", json={}, headers=riya).status_code == 403           # not staff
    assert client.post(f"/admin/blueprint/{v1['id']}/publish", json={}, headers=other).json()["status"] == "published"
    client.put("/admin/config/base", headers=admin, json={"features": {"blueprint": True}})
    assert client.get("/ui/screens/Home?platform=glow", headers=riya).json()["layout"]["version"] == 1
    assert client.get("/ui/screens/Home?platform=hush", headers=riya).json()["layout"] is None                    # platforms are separate
    spec2 = {"sections": [{"id": "only", "component": "header", "props": {"title": "New home"}}]}
    v2 = draft(client, admin, spec2).json()
    client.post(f"/admin/blueprint/{v2['id']}/publish", json={"rolloutPct": 0, "rolloutUsers": ["usr_riya"]}, headers=other)
    assert client.get("/ui/screens/Home?platform=glow", headers=riya).json()["layout"]["version"] == 2           # selected user
    assert client.get(f"/admin/blueprint/preview?screen=Home&platform=glow&userId=usr_someone", headers=admin).json()["layout"]["version"] == 1   # others keep v1
    v3 = draft(client, admin, spec2).json(); future = M.now_ms() + 3_600_000
    assert client.post(f"/admin/blueprint/{v3['id']}/publish", json={"publishAt": future}, headers=other).json()["status"] == "scheduled"
    assert client.get(f"/admin/blueprint/preview?screen=Home&platform=glow&userId=usr_someone", headers=admin).json()["layout"]["version"] == 1
    assert client.get(f"/admin/blueprint/preview?screen=Home&platform=glow&userId=usr_someone&at={future + 1}", headers=admin).json()["layout"]["version"] == 3
    r = client.post(f"/admin/blueprint/{v1['id']}/restore", headers=other).json(); assert r["version"] == 4 and r["spec"] == v1["spec"] and r["status"] == "draft"
    client.post(f"/admin/blueprint/{v2['id']}/archive", headers=admin)
    assert client.get("/ui/screens/Home?platform=glow", headers=riya).json()["layout"]["version"] == 1           # v2 archived -> back to v1
    assert [x["version"] for x in client.get("/admin/blueprint?screen=Home&platform=glow", headers=admin).json()] == [4, 3, 2, 1]

def test_percentage_rollout_is_stable_and_roughly_right(client):
    x = B.Layout(id="ui_fixed", screen="Home", platform="glow", version=1, spec={}, rollout_pct=30, rollout_users=[], created_by="u")
    got = [B._in_rollout(x, f"user{i}") for i in range(2000)]
    assert got == [B._in_rollout(x, f"user{i}") for i in range(2000)] and 0.25 < sum(got) / 2000 < 0.35

def test_switch_off_returns_no_layout(client, admin, riya):
    other = staff("usr_bp_staff2"); v = draft(client, admin).json(); client.post(f"/admin/blueprint/{v['id']}/publish", json={}, headers=other)
    assert client.get("/ui/screens/Home?platform=glow", headers=riya).json()["layout"] is None


def test_full_component_set_and_screen_settings(client, admin):
    """EM-03-023..058 components validate with typed props; screen title/description/background/access/errors/minAppVersion."""
    V = lambda spec, plat="glow": client.post("/admin/blueprint/validate", json={"screen": "Explore", "platform": plat, "spec": spec}, headers=admin)
    secs = [
        {"id": "t", "component": "text", "props": {"body": "Welcome to Explore", "style": "title"}},
        {"id": "img", "component": "image", "props": {"src": "/media/abc.jpg", "alt": "Kolam art"}},
        {"id": "vid", "component": "video", "props": {"src": "/media/v1.mp4", "autoplay": False}},
        {"id": "aud", "component": "audio", "props": {"src": "/media/a1.m4a", "title": "Morning raga"}},
        {"id": "ib", "component": "iconButton", "props": {"icon": "bell", "label": "Alerts", "action": {"type": "navigate", "screen": "Notifications"}}},
        {"id": "pc", "component": "profileCard", "props": {"handle": "Riya.Makes"}},
        {"id": "cc", "component": "contentCard", "props": {"postId": "p9"}},
        {"id": "sc", "component": "storyCard", "props": {"userHandle": "@riya.makes"}},
        {"id": "rc", "component": "reelCard", "props": {"postId": "p9"}},
        {"id": "ad", "component": "adCard", "props": {"slot": "explore"}},
        {"id": "bc", "component": "businessCard", "props": {"brandId": "br_sweets"}},
        {"id": "jc", "component": "jobCard", "props": {"jobId": "job_1"}},
        {"id": "g", "component": "grid", "props": {"source": "explore", "columns": 3}},
        {"id": "l", "component": "list", "props": {"source": "hoods", "limit": 10}},
        {"id": "sb", "component": "searchBar", "props": {"placeholder": "Search Kovai", "scope": "people"}},
        {"id": "f", "component": "filters", "props": {"options": ["Food", "Music"]}},
        {"id": "tb", "component": "tabs", "props": {"options": ["Top", "Latest"]}},
        {"id": "ft", "component": "footer", "props": {"text": "Made in Dharmapuri"}},
        {"id": "bs", "component": "bottomSheet", "props": {"title": "Pick one", "buttons": [{"label": "OK", "action": {"type": "navigate", "screen": "Home"}}]}},
        {"id": "dl", "component": "dialog", "props": {"title": "Heads up", "body": "New rules from Monday"}},
        {"id": "to", "component": "toast", "props": {"text": "Saved", "tone": "success"}},
        {"id": "bd", "component": "badge", "props": {"text": "New"}},
        {"id": "pg", "component": "progress", "props": {"value": 40, "label": "Profile"}},
        {"id": "lf", "component": "leadForm", "props": {"formId": "lf_abc"}},
        {"id": "ex", "component": "expandable", "props": {"title": "FAQ", "body": "Answers here"}},
        {"id": "fab", "component": "fab", "props": {"icon": "plus", "label": "Create", "action": {"type": "navigate", "screen": "Create"}}},
        {"id": "hw", "component": "helpWidget", "props": {"topic": "payments"}},
        {"id": "sk", "component": "skeleton", "props": {"rows": 3}},
        {"id": "off", "component": "offline", "props": {"title": "You're offline"}},
    ]
    spec = {"sections": secs, "title": "Explore", "description": "Find people and posts near you", "theme": {"background": "#FFFFFF"},
            "access": {"minAge": 13}, "errors": {"offline": "No network — showing saved posts"}, "minAppVersion": "1.4.0"}
    r = V(spec); assert r.status_code == 200, r.text
    out = r.json()["spec"]; assert out["sections"][5]["props"]["handle"] == "@riya.makes" and out["minAppVersion"] == "1.4.0"
    assert len(B.COMPONENTS) >= 40
    for bad in [{"sections": [{"id": "a", "component": "tabs", "props": {"options": ["A", "a"]}}]},              # duplicate labels
                {"sections": [{"id": "a", "component": "progress", "props": {"value": 140}}]},
                {"sections": [{"id": "a", "component": "contentCard", "props": {"postId": "../x"}}]},
                {"sections": [{"id": "a", "component": "video", "props": {"src": "/media/v.mp4", "autoplay": "yes"}}]},
                {"sections": [{"id": "a", "component": "text", "props": {"body": "hi"}}], "access": {"minAge": 21}},
                {"sections": [{"id": "a", "component": "text", "props": {"body": "hi"}}], "errors": {"boom": "x"}},
                {"sections": [{"id": "a", "component": "text", "props": {"body": "hi"}}], "minAppVersion": "latest"},
                {"sections": [{"id": "a", "component": "text", "props": {"body": "hi"}}], "script": "x"}]:
        assert V(bad).status_code == 400, bad
    for comp in ("adCard", "businessCard", "jobCard"):                                                            # Hush stays ad-free
        props = {"adCard": {"slot": "feed"}, "businessCard": {"brandId": "br_x1"}, "jobCard": {"jobId": "job_1"}}[comp]
        assert V({"sections": [{"id": "a", "component": comp, "props": props}]}, "hush").status_code == 400


def test_min_app_version_and_age_gate_fall_back_to_built_in(client, admin, riya, dated):      # dated: riya is known to be an adult (the age rule refuses an unknown birth date, L1478)
    other = staff("usr_bp_staff2")
    spec = {"sections": [{"id": "t", "component": "text", "props": {"body": "18+ only"}}], "access": {"minAge": 18}, "minAppVersion": "2.0.0"}
    x = client.post("/admin/blueprint", json={"screen": "Gate", "platform": "glow", "spec": spec}, headers=admin).json()
    client.post(f"/admin/blueprint/{x['id']}/publish", json={}, headers=other)
    client.put("/admin/config/base", headers=admin, json={"features": {"blueprint": True}})
    assert client.get("/ui/screens/Gate?platform=glow&appVersion=1.9.9", headers=riya).json()["layout"] is None
    assert client.get("/ui/screens/Gate?platform=glow", headers=riya).json()["layout"] is None                    # unknown version = too old
    assert client.get("/ui/screens/Gate?platform=glow&appVersion=2.0.0", headers=riya).json()["layout"]["version"] == 1
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit()
    assert client.get("/ui/screens/Gate?platform=glow&appVersion=2.0.0", headers=riya).json()["layout"] is None   # under minAge


def test_testers_lkg_emergency_rollback_and_promotion(client, admin, riya):
    """EM-03-064 testers, 069-071 last-known-good + emergency rollback, 061-063 export/import between environments."""
    other = staff("usr_bp_staff3"); client.put("/admin/config/base", headers=admin, json={"features": {"blueprint": True}})
    T = lambda body: {"sections": [{"id": "t", "component": "text", "props": {"body": body}}]}
    mk = lambda body: client.post("/admin/blueprint", json={"screen": "Saved", "platform": "glow", "spec": T(body)}, headers=admin).json()
    assert client.put("/admin/blueprint/testers", json={"users": ["usr_nobody_x"]}, headers=admin).status_code == 400
    assert client.put("/admin/blueprint/testers", json={"users": ["usr_riya"]}, headers=admin).json() == {"users": ["usr_riya"]}
    v1 = mk("stable"); client.post(f"/admin/blueprint/{v1['id']}/publish", json={}, headers=other)
    assert client.post(f"/admin/blueprint/{v1['id']}/mark-good", headers=admin).json()["note"].startswith("lkg")
    v2 = mk("testers only"); client.post(f"/admin/blueprint/{v2['id']}/publish", json={"rolloutPct": 0, "testers": True}, headers=other)
    assert client.get("/ui/screens/Saved?platform=glow", headers=riya).json()["layout"]["version"] == 2          # tester sees v2
    assert client.get("/admin/blueprint/preview?screen=Saved&platform=glow&userId=usr_other", headers=admin).json()["layout"]["version"] == 1
    v3 = mk("broken for all"); client.post(f"/admin/blueprint/{v3['id']}/publish", json={}, headers=other)
    assert client.get("/admin/blueprint/preview?screen=Saved&platform=glow&userId=usr_other", headers=admin).json()["layout"]["version"] == 3
    assert client.post("/admin/blueprint/rollback?screen=Saved&platform=glow&reason=no", headers=admin).status_code == 422
    rb = client.post("/admin/blueprint/rollback?screen=Saved&platform=glow&reason=crash spike after v3", headers=admin).json()
    assert sorted(rb["archived"]) == [2, 3] and rb["lastKnownGood"] == 1 and rb["liveForEveryoneNow"] == 1
    assert client.get("/ui/screens/Saved?platform=glow", headers=riya).json()["layout"]["version"] == 1
    assert client.post("/admin/blueprint/rollback?screen=Saved&platform=glow&reason=x", headers=riya).status_code in (401, 403, 422)
    # promotion: export here, import elsewhere = a new draft, validated again, needs a second person
    ex = client.get("/admin/blueprint/export?screen=Saved&platform=glow", headers=admin).json()
    assert ex["format"] == "vibeloop.blueprint/1" and ex["sourceVersion"] == 1
    im = client.post("/admin/blueprint/import", json={**ex, "screen": "SavedCopy"}, headers=admin).json()
    assert im["status"] == "draft" and im["spec"] == ex["spec"] and "imported" in im["note"]
    assert client.post(f"/admin/blueprint/{im['id']}/publish", json={}, headers=admin).status_code == 403
    bad = {**ex, "spec": {"sections": [{"id": "a", "component": "webview", "props": {}}]}}
    assert client.post("/admin/blueprint/import", json=bad, headers=admin).status_code == 400
    assert client.post("/admin/blueprint/import", json={**ex, "platform": "hush", "spec": {"sections": [{"id": "a", "component": "adCard", "props": {"slot": "feed"}}]}}, headers=admin).status_code == 400


def test_the_editor_gets_every_block(client, admin, riya):
    from app.routes_blueprint import COMPONENTS
    r = client.get("/admin/blueprint/components", headers=admin).json()
    assert set(r) == set(COMPONENTS) and r["adCard"]["glowOnly"] and r["spacer"]["props"]["size"] == {"type": "int", "required": True, "extra": [4, 64]}
    assert client.get("/admin/blueprint/components", headers=riya).status_code == 403
