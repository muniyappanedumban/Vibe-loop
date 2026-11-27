"""EM-03 Blueprint: validation (allowlist, props, actions), versions, two-person publish, schedule, % and user rollout,
restore, archive, switch, user endpoint."""
from app import routes_blueprint as B, models as M
from app.db import SessionLocal
from app.security import make_access

def staff(uid, role="super_admin"):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role=role, password_hash="!x")); db.commit()
        return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}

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
