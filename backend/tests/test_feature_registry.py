"""§04 feature registry: typed list, protected keys, holds, dependencies, maker-checker rollouts, pause/archive/rollback."""
from app.db import SessionLocal
from app import models as M
from app import feature_registry as FR
from tests.conftest import login

WHY = {"reason": "staged launch check"}


def second_staff(client):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "owner"; db.commit(); email = u.email; db.close()
    return login(client, email)

def feats(client, h=None): return client.get("/app-config", headers=h or {}).json()["features"]

def cohort_users(key, salt, pct):
    db = SessionLocal(); ids = [u.id for u in db.query(M.User).all()]; db.close()
    return [i for i in ids if FR.in_cohort(salt, key, i, pct)], [i for i in ids if not FR.in_cohort(salt, key, i, pct)]


def test_registry_is_typed_and_complete(client, admin):
    r = client.get("/admin/features/registry", headers=admin); assert r.status_code == 200
    rows = {e["key"]: e for e in r.json()}
    from app.config_resolver import BASE
    assert set(rows) == set(BASE["features"]) | set(FR.V2_KEYS)
    for e in rows.values():
        assert {"key", "module", "platform", "owner", "default", "allowed", "scopes", "dependsOn", "sensitivity", "testId", "baseValue"} <= set(e)
    assert rows["e2ee"]["sensitivity"] == "protected" and rows["e2ee"]["allowed"] == [True, False]
    assert rows["callsV2"]["dependsOn"] == ["calls"] and rows["tips"]["sensitivity"] == "money"


def test_staff_only(client, riya):
    assert client.get("/admin/features/registry", headers=riya).status_code == 403
    assert client.put("/admin/features/holds/live", headers=riya, json={"kind": "safety", **WHY}).status_code == 403


def test_protected_keys_follow_the_admin_layer_and_nothing_else(client, admin):
    """As on develop before the registry: the admin's ON/OFF works. The registry's own tools can't switch them off. (Owner decides whether OFF is refused.)"""
    assert client.put("/admin/features/holds/e2ee", headers=admin, json={"kind": "legal", **WHY}).status_code == 400
    assert client.put("/admin/features/rollouts/speakUp", headers=admin, json={"pct": 10, **WHY}).status_code == 400
    f = feats(client); assert f["e2ee"] is True and f["speakUp"] is True
    from app import feature_registry as FR
    n = {"e2ee": True, "speakUp": True}   # even a stored hold, rollout or mode (written some other way) is ignored
    out, _ = FR.apply(n, {"speakUp": {"state": "published", "pct": 0, "salt": "s"}}, {"e2ee": {"kind": "emergency"}}, "u1", {"speakUp": {"mode": "off"}})
    assert out["e2ee"] is True and out["speakUp"] is True
    # timed schedules: refused when saved, ignored if one is already stored, both directions
    for k in ("e2ee", "speakUp"):
        r = client.put("/admin/feature-schedules", headers=admin, json=[{"key": "night", "feature": k, "on": False, "startAt": 1}]); assert r.status_code == 400, r.text
    from app import feature_schedule as FS
    for on in (True, False):
        cfg = FS.apply({"features": {"e2ee": not on, "speakUp": not on, "echoes": not on}}, [{"key": "a", "feature": k, "on": on, "startAt": 1} for k in ("e2ee", "speakUp", "echoes")], "IN-ALL")
        assert cfg["features"] == {"e2ee": not on, "speakUp": not on, "echoes": on} and [x["feature"] for x in cfg["scheduledFeatures"]] == ["echoes"]
    for lim in ({"platforms": ["ios"]}, {"minAppVersion": "9.0.0"}):
        mode = {"e2ee": {"mode": "on", **lim}, "speakUp": {"mode": "on", **lim}}
        out, _ = FR.apply(n, {}, {}, "u1", mode, None, {"platform": "android", "version": "1.0.0"}); assert out["e2ee"] and out["speakUp"]
    assert client.put("/admin/config/base", headers=admin, json={"features": {"e2ee": False, "speakUp": False}}).status_code == 200
    f = feats(client); assert f["e2ee"] is False and f["speakUp"] is False
    assert client.put("/admin/config/base", headers=admin, json={"features": {"e2ee": True, "speakUp": True}}).status_code == 200

def test_hold_wins_over_layers_and_blocks_routes(client, admin, riya):
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    assert client.put("/admin/features/holds/wellbeing", headers=admin, json={"kind": "safety"}).status_code == 422  # reason required
    assert client.put("/admin/features/holds/wellbeing", headers=admin, json={"kind": "safety", **WHY}).status_code == 200
    assert feats(client, riya)["wellbeing"] is False
    assert client.get("/me/wellbeing", headers=riya).status_code == 403          # server-enforced, not only hidden
    assert client.request("DELETE", "/admin/features/holds/wellbeing", headers=admin, json=WHY).status_code == 200
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    db = SessionLocal(); acts = [a.action for a in db.query(M.Audit).all()]; db.close()
    assert "feature.hold" in acts and "feature.hold.release" in acts


def test_dependency_off_turns_dependant_off(client, admin):
    assert feats(client)["callsV2"] is True
    client.put("/admin/config/base", headers=admin, json={"features": {"calls": False}})
    assert feats(client)["callsV2"] is False and feats(client)["groupCalls"] is False


def test_unknown_key_and_bad_pct(client, admin):
    assert client.put("/admin/features/rollouts/nope", headers=admin, json={"pct": 5, **WHY}).status_code == 404
    for bad in (-1, 101, 5.5, True, "10"):
        assert client.put("/admin/features/rollouts/live", headers=admin, json={"pct": bad, **WHY}).status_code == 422


def test_rollout_maker_checker_and_stable_cohort(client, admin):
    checker = second_staff(client)
    r = client.put("/admin/features/rollouts/wellbeing", headers=admin, json={"pct": 30, **WHY}); assert r.status_code == 200
    assert r.json()["state"] == "draft"
    assert feats(client)["wellbeing"] is True                                     # a draft changes nothing
    assert client.post("/admin/features/rollouts/wellbeing/submit", headers=admin, json=WHY).json()["state"] == "review"
    assert client.post("/admin/features/rollouts/wellbeing/publish", headers=admin, json=WHY).status_code == 403  # maker ≠ checker
    r = client.post("/admin/features/rollouts/wellbeing/publish", headers=checker, json=WHY); assert r.status_code == 200
    ro = r.json(); assert ro["state"] == "published" and ro["pct"] == 30 and ro["version"] == 1
    assert feats(client)["wellbeing"] is False                                    # signed-out = outside cohort below 100 %
    inside, outside = cohort_users("wellbeing", ro["salt"], 30)
    assert inside and outside
    db = SessionLocal()
    from app import config_resolver as R
    for uid in inside[:3]: assert R.resolve(db, db.get(M.User, uid))["features"]["wellbeing"] is True
    for uid in outside[:3]: assert R.resolve(db, db.get(M.User, uid))["features"]["wellbeing"] is False
    again = [R.resolve(db, db.get(M.User, u))["features"]["wellbeing"] for u in inside[:3]]; db.close()
    assert all(again)                                                             # stable across calls


def _publish(client, maker, checker, key, pct):
    assert client.put(f"/admin/features/rollouts/{key}", headers=maker, json={"pct": pct, **WHY}).status_code == 200
    assert client.post(f"/admin/features/rollouts/{key}/submit", headers=maker, json=WHY).status_code == 200
    r = client.post(f"/admin/features/rollouts/{key}/publish", headers=checker, json=WHY); assert r.status_code == 200, r.text
    return r.json()


def test_pause_archive_restore_rollback_and_last_known_good(client, admin):
    checker = second_staff(client)
    _publish(client, admin, checker, "highlights", 10)
    assert client.post("/admin/features/rollouts/highlights/rollback", headers=admin, json=WHY).status_code == 409  # nothing earlier
    assert client.post("/admin/features/rollouts/highlights/mark-good", headers=admin, json=WHY).json()["lastKnownGood"]["pct"] == 10
    _publish(client, admin, checker, "highlights", 50)
    v3 = _publish(client, admin, checker, "highlights", 90); assert v3["version"] == 3
    r = client.post("/admin/features/rollouts/highlights/rollback", headers=admin, json=WHY).json()
    assert r["pct"] == 50 and r["version"] == 4 and r["rolledBackTo"] == 2
    r = client.post("/admin/features/rollouts/highlights/rollback", headers=admin, json={"to": "good", **WHY}).json()
    assert r["pct"] == 10 and r["rolledBackTo"] == 1
    assert client.post("/admin/features/rollouts/highlights/pause", headers=admin, json=WHY).json()["state"] == "paused"
    assert feats(client)["highlights"] is False                                   # paused keeps the cohort, still narrowed
    assert client.post("/admin/features/rollouts/highlights/resume", headers=admin, json=WHY).json()["state"] == "published"
    assert client.post("/admin/features/rollouts/highlights/archive", headers=admin, json=WHY).json()["state"] == "archived"
    assert feats(client)["highlights"] is True                                    # archived: layers decide again
    assert client.post("/admin/features/rollouts/highlights/pause", headers=admin, json=WHY).status_code == 409
    assert client.post("/admin/features/rollouts/highlights/restore", headers=admin, json=WHY).json()["state"] == "draft"


def test_rollout_never_turns_on_a_layer_off_key(client, admin):
    checker = second_staff(client)
    _publish(client, admin, checker, "orbit", 100)
    assert feats(client)["orbit"] is False                                        # BASE orbit=False: rollouts only narrow


def test_inspector_explains(client, admin):
    checker = second_staff(client)
    _publish(client, admin, checker, "echoes", 0)
    i = client.get("/admin/features/inspect?uid=usr_riya", headers=admin).json()
    assert i["features"]["echoes"] == {"value": False, "layers": True, "decidedBy": "rollout:0%"}
    assert i["features"]["live"]["decidedBy"] == "layers"
    assert client.get("/admin/features/inspect?uid=nobody", headers=admin).status_code == 404


# ---------------------------------------------------------------- V2 §0.5 precedence / modes (vlq #351)
def test_v2_keys_registered_default_off_and_aliases(client, admin):
    rows = {e["key"]: e for e in client.get("/admin/features/registry", headers=admin).json()}
    assert rows["hush.connect"]["testId"] == "F016" and rows["hush.connect"]["default"] is False
    assert "glow.video.live" not in rows and "glow.video.live" in rows["live"]["aliases"]          # reuse the existing switch
    f = feats(client)
    assert f["hush.connect"] is False and f["glow.remix"] is False and f["glow.trails"] is False    # new features OFF; trails' target not built yet
    assert f["glow.spaces"] == f["towns"]                                                            # owner name → existing Towns switch
    assert f["glow.video.live"] == f["live"] and f["hush.vault"] == f["hiddenVault"]


def test_child_on_never_bypasses_module_off(client, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"glow.remix": True, "hush.connect": True}})
    f = feats(client); assert f["glow.remix"] is True and f["hush.connect"] is True
    client.put("/admin/config/base", headers=admin, json={"features": {"glow.remix": True, "hush.connect": True}, "modules": {"chat": False}})  # PUT replaces the layer
    f = feats(client); assert f["hush.connect"] is False and f["glow.remix"] is True
    i = client.get("/admin/features/inspect", headers=admin).json()["features"]["hush.connect"]
    assert i["decidedBy"] == "module:chat:off"


def test_mode_off_beats_layers_and_emergency_hold_first(client, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"glow.remix": True}})
    assert client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "off", **WHY}).status_code == 200
    assert feats(client)["glow.remix"] is False
    assert client.get("/admin/features/inspect", headers=admin).json()["features"]["glow.remix"]["decidedBy"] == "mode:off"
    client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "on", **WHY})
    assert feats(client)["glow.remix"] is True
    client.put("/admin/features/holds/glow.remix", headers=admin, json={"kind": "emergency", **WHY})
    assert client.get("/admin/features/inspect", headers=admin).json()["features"]["glow.remix"]["decidedBy"] == "hold:emergency"


def test_platform_and_version_gating(client, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"glow.remix": True}})
    client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "on", "platforms": ["android"], "minAppVersion": "1.4.0", **WHY})
    g = lambda **h: client.get("/app-config", headers=h).json()["features"]["glow.remix"]
    assert g(**{"X-Platform": "android", "X-App-Version": "1.5.0"}) is True
    assert g(**{"X-Platform": "ios", "X-App-Version": "1.5.0"}) is False
    assert g(**{"X-Platform": "android", "X-App-Version": "1.3.9"}) is False
    assert client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "on", "platforms": ["tv"], **WHY}).status_code == 422


def test_read_only_and_maintenance_enforced_on_routes(client, admin, riya):
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    client.put("/admin/features/modes/wellbeing", headers=admin, json={"mode": "read_only", **WHY})
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    assert client.get("/app-config", headers=riya).json()["featureModes"] == {"wellbeing": "read_only"}
    client.put("/admin/features/modes/wellbeing", headers=admin, json={"mode": "maintenance", **WHY})
    r = client.get("/me/wellbeing", headers=riya); assert r.status_code == 503 and "retry-after" not in r.headers and "maint" not in r.text.lower()      # the app would close completely
    client.put("/admin/features/modes/wellbeing", headers=admin, json={"mode": "on", **WHY})
    assert client.get("/me/wellbeing", headers=riya).status_code == 200 and client.get("/app-config").json()["featureModes"] == {}


def test_modes_validation_and_protected(client, admin, riya):
    assert client.put("/admin/features/modes/e2ee", headers=admin, json={"mode": "maintenance", **WHY}).status_code == 400
    assert client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "paused", **WHY}).status_code == 422
    assert client.put("/admin/features/modes/glow.remix", headers=admin, json={"mode": "off"}).status_code == 422
    assert client.put("/admin/features/modes/glow.nope", headers=admin, json={"mode": "off", **WHY}).status_code == 404
    assert client.put("/admin/features/modes/glow.remix", headers=riya, json={"mode": "off", **WHY}).status_code == 403


# ---- parents after rollouts (vibeloop6's finding): synthetic keys, both list orders
def _fr(monkeypatch, keys):
    from app import feature_registry as FR
    monkeypatch.setattr(FR, "V2_KEYS", [*FR.V2_KEYS, *keys]); return FR

def test_parent_switched_off_by_a_rollout_takes_its_child(monkeypatch):
    p, c = "glow.synthparent.a", "glow.synthparent.a.child"; none = {p: {"state": "published", "pct": 0, "salt": "s"}}
    for keys in ([p, c], [c, p]):
        FR = _fr(monkeypatch, keys)
        assert FR.apply({p: True, c: True}, {}, {}, "u1")[0][c] is True        # control
        f, why = FR.apply({p: True, c: True}, none, {}, "u1")
        assert (f[p], f[c]) == (False, False) and why[c] == f"parent:{p}"
        monkeypatch.undo()

def test_three_level_chain_reaches_a_fixed_point(monkeypatch):
    a, b, c = "glow.synthparent.a", "glow.synthparent.a.b", "glow.synthparent.a.b.c"
    for keys in ([a, b, c], [c, b, a], [b, c, a]):
        FR = _fr(monkeypatch, keys)
        f, _ = FR.apply({a: True, b: True, c: True}, {b: {"state": "published", "pct": 0, "salt": "s"}}, {}, "u1")
        assert (f[a], f[b], f[c]) == (True, False, False); monkeypatch.undo()

def test_money_privacy_and_safety_keys_refuse_client_limits(client, admin):
    from app import feature_registry as FR
    from app.db import SessionLocal
    with SessionLocal() as db: before = dict(FR.modes(db))
    for body in ({"platforms": ["android"]}, {"minAppVersion": "2.0.0"}):
        r = client.put("/admin/features/modes/sealed", headers=admin, json={"mode": "on", "reason": "limit test", **body}); assert r.status_code == 422, r.text
    with SessionLocal() as db: assert FR.modes(db) == before

def test_second_names_of_guarded_keys_cant_carry_a_limit(client, admin):
    """An alias is no switch of its own: the modes API doesn't know it (404), and the real name refuses the limit (422). Nothing is stored either way."""
    from app import feature_registry as FR
    from app.db import SessionLocal
    with SessionLocal() as db: before = dict(FR.modes(db))
    for alias in ("glow.follow", "glow.local", "hush.vault"):
        assert FR.ALIASES[alias] in FR.NO_CLIENT_LIMIT
        for body in ({"platforms": ["ios"]}, {"minAppVersion": "2.0.0"}):
            for k, want in ((alias, 404), (FR.ALIASES[alias], 422)):
                r = client.put(f"/admin/features/modes/{k}", headers=admin, json={"mode": "on", "reason": "limit test", **body}); assert r.status_code == want, (k, r.text)
    with SessionLocal() as db: assert FR.modes(db) == before

def test_the_three_unregistered_gates_can_be_held():
    from app import config_resolver as R, feature_registry as FR
    for k in ("lifeReel", "broadcastChannels", "shoppingTags"):
        assert R.BASE["features"][k] is True                                  # unchanged behaviour
        assert FR.apply(dict(R.BASE["features"]), {}, {k: {"kind": "emergency"}}, "u1")[0][k] is False
