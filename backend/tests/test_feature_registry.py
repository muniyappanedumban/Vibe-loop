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
    assert set(rows) == set(BASE["features"])
    for e in rows.values():
        assert {"key", "module", "platform", "owner", "default", "allowed", "scopes", "dependsOn", "sensitivity", "testId", "baseValue"} <= set(e)
    assert rows["e2ee"]["sensitivity"] == "protected" and rows["e2ee"]["allowed"] == [True]
    assert rows["callsV2"]["dependsOn"] == ["calls"] and rows["tips"]["sensitivity"] == "money"


def test_staff_only(client, riya):
    assert client.get("/admin/features/registry", headers=riya).status_code == 403
    assert client.put("/admin/features/holds/live", headers=riya, json={"kind": "safety", **WHY}).status_code == 403


def test_protected_keys_cannot_be_turned_off(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"e2ee": False, "speakUp": False}}).status_code == 200
    f = feats(client); assert f["e2ee"] is True and f["speakUp"] is True
    assert client.put("/admin/features/holds/e2ee", headers=admin, json={"kind": "legal", **WHY}).status_code == 400
    assert client.put("/admin/features/rollouts/speakUp", headers=admin, json={"pct": 10, **WHY}).status_code == 400
    ins = client.get("/admin/features/inspect", headers=admin).json()["features"]["e2ee"]
    assert ins["value"] is True and ins["layers"] is False and ins["decidedBy"].startswith("protected")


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
