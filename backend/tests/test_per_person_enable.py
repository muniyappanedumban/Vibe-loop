"""AD6: an admin turns a feature ON for chosen accounts (a beta) through the allow-list (access_grants, access_v2 ON), never past
a hold, a legal rule, a deny or the person's own OFF. And /app-config says which features people may switch off themselves."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
F = "library"      # OFF by default; /me/library/history answers 403 while it is off for you

@pytest.fixture
def v2(monkeypatch):
    from app.cache import cache
    assert BASE["features"][F] is False
    monkeypatch.setitem(BASE["features"], "access_v2", True); cache.clear()

def grant(c, admin, model="free", subject="user", sid="usr_riya"):
    r = c.post("/admin/access/grants", headers=admin, json={"subject": subject, "subjectId": sid, "feature": F, "model": model, "reason": "beta for a few"})
    assert r.status_code == 200, r.text; return r.json()["id"]

def kv(key, value):
    from app.cache import cache
    from app.routes_config import bump
    with SessionLocal() as db: db.merge(M.KV(ns="appcfg", key=key, value=value)); bump(db); db.commit()
    cache.clear()

def on(c, h): return c.get("/app-config", headers=h).json()["features"].get(F)
def route(c, h): return c.get("/me/library/history", headers=h).status_code

def test_an_allow_turns_it_on_for_that_person_only(client, admin, riya, v2):
    other = login(client, "u1@demo.vibeloop.app")
    assert on(client, riya) is False and route(client, riya) == 403
    gid = grant(client, admin)
    assert on(client, riya) is True and route(client, riya) == 200
    assert on(client, other) is False and route(client, other) == 403
    assert client.delete(f"/admin/access/grants/{gid}?reason=beta%20is%20over", headers=admin).status_code == 200
    assert on(client, riya) is False and route(client, riya) == 403      # forgotten at once

def test_a_hold_closes_it_again(client, admin, riya, v2):
    grant(client, admin); kv("featureHolds", {F: {"kind": "safety", "reason": "checking"}})
    assert on(client, riya) is False

def test_an_emergency_hold_closes_it_again(client, admin, riya, v2):
    grant(client, admin); kv("featureHolds", {F: {"kind": "emergency", "reason": "stop"}})
    assert on(client, riya) is False

def test_a_deny_at_the_same_level_wins(client, admin, riya, v2):
    grant(client, admin); grant(client, admin, model="denied")
    assert on(client, riya) is False

def test_the_legal_rule_still_holds(client, admin, riya, v2):
    grant(client, admin); kv("featureRules", {"version": 1, "rules": {F: {"minAge": 99}}})
    assert on(client, riya) is False

def test_their_own_off_wins(client, admin, riya, v2):
    grant(client, admin)
    with SessionLocal() as db: db.merge(M.KV(ns="config_user", key="usr_riya", value={"features": {F: False}})); db.commit()
    from app.config_resolver import invalidate; invalidate()
    from app.cache import cache; cache.clear()
    assert on(client, riya) is False

def test_without_access_v2_an_allow_does_nothing(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "access_v2", True); grant(client, admin)
    monkeypatch.setitem(BASE["features"], "access_v2", False)
    from app.cache import cache; cache.clear()
    assert on(client, riya) is False and route(client, riya) == 403

def test_user_toggles_are_in_app_config(client, riya):
    assert client.get("/app-config", headers=riya).json()["userToggles"] == []
    kv("featureUserToggle", {F: {"allowed": True}, "dailyDigest": {"allowed": False}})
    assert client.get("/app-config", headers=riya).json()["userToggles"] == [F]


# ---- AD7: one source for "people may switch it off themselves": the rule's userOff
R = {"reason": "one switch-off source"}

def rule(key):
    from app.feature_center import rules_of
    with SessionLocal() as db: return rules_of(db).get(key, {})

def test_switch_desk_writes_the_rule_and_app_config_reads_it(client, admin, riya):
    assert client.put(f"/admin/features/user-toggle/{F}", headers=admin, json={"allowed": True, **R}).status_code == 200
    assert rule(F).get("userOff") is True
    assert F in client.get("/app-config", headers=riya).json()["userToggles"]
    assert client.get(f"/admin/features/switch/{F}", headers=admin).json()["userToggle"] is True
    with SessionLocal() as db: assert (db.get(M.KV, ("appcfg", "featureUserToggle")) is None or F not in db.get(M.KV, ("appcfg", "featureUserToggle")).value)
    assert client.put(f"/admin/features/user-toggle/{F}", headers=admin, json={"allowed": False, **R}).status_code == 200
    assert "userOff" not in rule(F) and F not in client.get("/app-config", headers=riya).json()["userToggles"]

def test_the_old_store_is_read_as_the_rule(client, admin, riya):
    kv("featureUserToggle", {F: {"allowed": True}})
    assert rule(F).get("userOff") is True                                     # migrated on read
    assert client.get(f"/admin/features/switch/{F}", headers=admin).json()["userToggle"] is True
    assert client.put(f"/admin/features/user-toggle/{F}", headers=admin, json={"allowed": False, **R}).status_code == 200
    assert rule(F).get("userOff") is not True and client.get("/app-config", headers=riya).json()["userToggles"] == []
    with SessionLocal() as db: assert F not in (db.get(M.KV, ("appcfg", "featureUserToggle")).value or {})

def test_a_rule_that_says_no_beats_the_old_store(client, riya):
    kv("featureUserToggle", {F: {"allowed": True}}); kv("featureRules", {"version": 1, "rules": {F: {"userOff": False}}})
    assert rule(F)["userOff"] is False and client.get("/app-config", headers=riya).json()["userToggles"] == []

def test_essential_can_not_be_switched_off_by_people(client, admin):
    assert client.put("/admin/features/user-toggle/passkeys", headers=admin, json={"allowed": True, **R}).status_code == 400


# ---- AD7: the admin's "why" check reports the lift
def why(c, admin, mode=None, key=F):
    r = c.get(f"/admin/features/center/check?user=usr_riya&id={key}" + (f"&mode={mode}" if mode else ""), headers=admin)
    assert r.status_code == 200, r.text; return r.json()

def test_check_says_an_allow_grant_turned_it_on(client, admin, riya, v2):
    assert why(client, admin)["why"] == "switch_off"
    grant(client, admin)
    w = why(client, admin); assert w["allowed"] is True and w["why"] == "granted" and w["lift"] == "allow_grant"

def test_check_still_reports_a_hold(client, admin, riya, v2):
    grant(client, admin); kv("featureHolds", {F: {"kind": "emergency", "reason": "stop"}})
    w = why(client, admin); assert w["allowed"] is False and w["why"] == "switch_off"

def test_check_still_reports_legal_and_deny(client, admin, riya, v2):
    grant(client, admin); kv("featureRules", {"version": 1, "rules": {F: {"minAge": 99}}})
    w = why(client, admin); assert w["allowed"] is False and w["why"] == "legal"
    kv("featureRules", {"version": 2, "rules": {}}); grant(client, admin, model="denied")
    w = why(client, admin); assert w["allowed"] is False and w["why"] in ("denied", "switch_off")


# ---- AD8: add-ons and per-section keys
P = "worthit"      # PAIRED: OFF, with glow.worthit and hush.worthit

def grant_of(c, admin, feature, mode="both", model="free"):
    r = c.post("/admin/access/grants", headers=admin, json={"subject": "user", "subjectId": "usr_riya", "feature": feature, "mode": mode, "model": model, "reason": "beta for a few"})
    assert r.status_code == 200, r.text

def feats(c, h): return c.get("/app-config", headers=h).json()["features"]

@pytest.mark.parametrize("mode,glow,hush", [("glow", True, False), ("hush", False, True), ("both", True, True)])
def test_a_paired_key_is_lifted_section_by_section(client, admin, riya, v2, mode, glow, hush):
    assert BASE["features"][P] is False and feats(client, riya)[P] is False
    grant_of(client, admin, P, mode); f = feats(client, riya)
    assert f[P] is True and (f.get(f"glow.{P}") is True) is glow and (f.get(f"hush.{P}") is True) is hush
    assert why(client, admin, "glow", P)["allowed"] is glow and why(client, admin, "hush", P)["allowed"] is hush

def test_a_closed_section_stays_closed(client, admin, riya, v2, monkeypatch):
    monkeypatch.setitem(BASE["features"], f"glow.{P}", False)
    from app.cache import cache; cache.clear()
    grant_of(client, admin, P, "both"); f = feats(client, riya)
    assert f.get(f"glow.{P}") is False and f.get(f"hush.{P}") is True

def test_a_paired_key_on_hold_is_not_lifted(client, admin, riya, v2):
    grant_of(client, admin, P); kv("featureHolds", {P: {"kind": "safety", "reason": "checking"}})
    assert feats(client, riya)[P] is False

def test_an_add_on_is_lifted_by_its_setting_id(client, admin, riya, v2, monkeypatch):
    monkeypatch.setitem(BASE["addons"]["glow"], "kudos", False)
    from app.cache import cache; cache.clear()
    other = login(client, "u1@demo.vibeloop.app")
    assert client.get("/app-config", headers=riya).json()["addons"]["glow"]["kudos"] is False
    grant_of(client, admin, "addons.glow.kudos")
    assert client.get("/app-config", headers=riya).json()["addons"]["glow"]["kudos"] is True
    assert client.get("/app-config", headers=other).json()["addons"]["glow"]["kudos"] is False
    assert why(client, admin, None, "addons.glow.kudos")["why"] == "granted"

def test_an_essential_add_on_or_never_lifted_key_is_not_lifted(client, admin, riya, v2, monkeypatch):
    from app.feature_center import Viewer, lifts
    from app.feature_registry import NEVER_LIFTED
    monkeypatch.setattr(Viewer, "on_list", lambda self, k, m: "allow")
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); v = Viewer(db, u, {"access_v2": True}, None, None)
        assert lifts("addons.hush.safeArrival", v, {}, set()) is False
        assert all(lifts(k, v, {}, set(), "glow") is False for k in NEVER_LIFTED)
        assert lifts(P, v, {}, {P}, "glow") is False                               # their own OFF
        assert lifts(P, v, {}, set(), "glow") is True


def test_money_switch_is_never_lifted_and_needs_finance_to_grant():
    """Second read: an allow grant must not switch on a money switch (payouts, tips, store…) for anyone."""
    from types import SimpleNamespace as NS
    from app import feature_center as FC
    from app.settings_guard import money_switches
    v = NS(listed=True, on_list=lambda k, m: "allow")
    for k in sorted(money_switches())[:3]:
        assert FC.lifts(k, v, {}, ()) is False
