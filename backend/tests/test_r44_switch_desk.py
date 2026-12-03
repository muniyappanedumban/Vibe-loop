"""R44 (owner): every switch has one admin page: master default, Hush/Glow sides, mode and platforms, hold, rollout, whether the
person may toggle it, and a history of who changed what, when and why, from which any change can be put back."""
from tests.test_admin_roles import as_role

K, R = "swipeWorlds", {"reason": "R44 switch desk test"}

def view(c, h, k=K): r = c.get(f"/admin/features/switch/{k}", headers=h); assert r.status_code == 200, r.text; return r.json()

def test_one_page_has_everything(client, admin):
    v = view(client, admin)
    assert v["key"] == K and v["mode"] == {"mode": "on"} and v["hold"] is None and v["userToggle"] is False and v["history"] == []
    assert {"registry", "default", "sides", "sideModes", "rollout", "protected", "clientLimitAllowed"} <= set(v)
    assert view(client, admin, "oneTap")["sides"] == {"glow": "glow.oneTap", "hush": "hush.oneTap"}       # a paired key shows its Hush and Glow sides
    assert client.get("/admin/features/switch/noSuchKey", headers=admin).status_code == 404

def test_every_change_is_kept_and_can_be_put_back(client, admin):
    assert client.put(f"/admin/features/modes/{K}", headers=admin, json={"mode": "maintenance", "platforms": ["web"], **R}).status_code == 200
    assert client.put(f"/admin/features/holds/{K}", headers=admin, json={"kind": "safety", **R}).status_code == 200
    assert client.put(f"/admin/features/user-toggle/{K}", headers=admin, json={"allowed": True, **R}).status_code == 200
    v = view(client, admin)
    assert [e["kind"] for e in v["history"]] == ["userToggle", "hold", "mode"] and v["userToggle"] is True
    assert all(e["by"] and e["at"] and e["reason"] for e in v["history"]) and v["history"][2]["before"] is None and v["history"][2]["after"]["mode"] == "maintenance"
    v = client.post(f"/admin/features/history/{K}/rollback", headers=admin, json={"index": 2, **R}).json()   # the mode change, put back
    assert v["mode"] == {"mode": "on"} and v["hold"]["kind"] == "safety" and v["history"][0]["kind"] == "mode" and v["history"][0]["reason"].startswith("rollback")
    v = client.post(f"/admin/features/history/{K}/rollback", headers=admin, json={"index": 1, **R}).json()   # the user-toggle allow, put back
    assert v["userToggle"] is False
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action.in_(("feature.user_toggle", "feature.rollback_change"))).count() >= 3

def test_rules_hold(client, admin):
    assert client.put(f"/admin/features/user-toggle/{K}", headers=admin, json={"allowed": "yes", **R}).status_code == 422
    assert client.put(f"/admin/features/user-toggle/{K}", headers=admin, json={"allowed": True}).status_code == 422          # a reason is required
    assert client.post(f"/admin/features/history/{K}/rollback", headers=admin, json={"index": 0, **R}).status_code == 422     # nothing to put back
    assert client.post(f"/admin/features/history/{K}/rollback", headers=admin, json={"index": True, **R}).status_code == 422
    nobody = as_role(client, "analyst")
    assert client.get(f"/admin/features/switch/{K}", headers=nobody).status_code == 403
    assert client.put(f"/admin/features/user-toggle/{K}", headers=nobody, json={"allowed": True, **R}).status_code == 403

def test_user_toggle_is_off_unless_allowed():
    from app.feature_registry import user_may_toggle
    from app.db import SessionLocal
    with SessionLocal() as db: assert user_may_toggle(db, K) is False


def test_putting_back_follows_todays_rules(client, admin, monkeypatch):
    """vibeloop2 MED: a key that later guards money, privacy or safety can't get a platform limit back through history."""
    from app import feature_registry as FR
    assert client.put(f"/admin/features/modes/{K}", headers=admin, json={"mode": "on", "platforms": ["web"], **R}).status_code == 200
    assert client.put(f"/admin/features/modes/{K}", headers=admin, json={"mode": "on", **R}).status_code == 200
    monkeypatch.setattr(FR, "NO_CLIENT_LIMIT", FR.NO_CLIENT_LIMIT | {K})
    r = client.post(f"/admin/features/history/{K}/rollback", headers=admin, json={"index": 0, **R}); assert r.status_code == 422 and "platform" in r.text
    assert view(client, admin)["mode"] == {"mode": "on"}


def test_what_it_needs_and_what_stops_with_it(client, admin, monkeypatch):
    from app import feature_registry as F
    from app.config_resolver import BASE
    monkeypatch.setitem(F.META, "loops", (*F.META.get("loops", ("glow", "", "normal", []))[:3], ["blog"])); monkeypatch.setitem(BASE["features"], "loops", True); monkeypatch.setitem(BASE["features"], "blog", True)
    assert view(client, admin, "loops")["needsOff"] == [] and "loops" in view(client, admin, "blog")["stopsWithIt"]
    client.put("/admin/features/holds/blog", headers=admin, json={"kind": "safety", "reason": "for the test"})
    try: assert view(client, admin, "loops")["needsOff"] == ["blog"] and "loops" not in view(client, admin, "blog")["stopsWithIt"]
    finally: client.request("DELETE", "/admin/features/holds/blog", headers=admin, json={"reason": "for the test"})
