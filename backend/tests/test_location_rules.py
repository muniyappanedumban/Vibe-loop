"""R185: location rules narrow features for a country, state, district, PIN or radius. Precedence and the emergency switch are enforced in apply()."""
from types import SimpleNamespace

import pytest

from app import feature_registry as FR, location_rules as LR
from app.db import SessionLocal
from app import models as M

KA = {"country": "IN", "state": "KA", "city": "KA:bengaluru-urban", "pin": "560001", "lat": 12.97, "lng": 77.59}
MH = {"country": "IN", "state": "MH", "city": "MH:pune", "pin": "411001"}


def run(rules, place, feats=None, ctx_extra=None):
    ctx = {"place": place, "rules": rules, "emergencyOff": False, **(ctx_extra or {})}
    return FR.apply(feats or {"polls": True}, {}, {}, "usr_1", {}, {}, None, ctx)


def test_the_most_general_level_with_a_rule_decides_first():
    assert LR.decide({"country": {"IN": "off"}, "state": {"KA": "on"}}, KA) == (False, "country")
    assert LR.decide({"state": {"KA": "off"}, "district": {"KA:bengaluru-urban": "on"}}, KA) == (False, "state")
    assert LR.decide({"district": {"KA:bengaluru-urban": "on"}, "area": {"560001": "off"}}, KA) == (True, "district")
    assert LR.decide({"area": {"560001": "off"}}, KA) == (False, "area")


def test_no_rule_for_the_place_means_no_decision():
    assert LR.decide({"state": {"KA": "off"}}, MH) is None
    assert LR.decide({"state": {"KA": "off"}}, None) is None


def test_a_radius_uses_the_person_s_own_point_only_when_they_chose_one():
    circle = {"lat": 12.97, "lng": 77.59, "km": 25, "value": "off"}
    assert LR.decide({"radius": [circle]}, KA) == (False, "radius")
    far = {"lat": 19.07, "lng": 72.87}
    assert LR.decide({"radius": [circle]}, {**far, "state": "MH"}) is None
    assert LR.decide({"radius": [circle]}, {"state": "KA"}) is None


def test_apply_takes_the_feature_away_for_the_named_state_only():
    rules = {"polls": {"state": {"KA": "off"}}}
    f, why = run(rules, KA)
    assert f["polls"] is False and why["polls"] == "where:state"
    f, why = run(rules, MH)
    assert f["polls"] is True and "polls" not in why


def test_the_emergency_switch_turns_everything_off_but_protected_keys():
    f, why = run({}, KA, feats={"polls": True, "e2ee": True}, ctx_extra={"emergencyOff": True})
    assert f["polls"] is False and why["polls"] == "emergency" and f["e2ee"] is True


def test_a_rule_names_a_known_place_only(client, admin):
    r = client.put("/admin/features/where/polls", json={"reason": "test rule", "state": {"ZZ": "off"}}, headers=admin)
    assert r.status_code == 422 and "Unknown state code ZZ" in r.text
    r = client.put("/admin/features/where/polls", json={"reason": "test rule", "district": {"KA:Nowhere": "off"}}, headers=admin)
    assert r.status_code == 422
    r = client.put("/admin/features/where/polls", json={"reason": "test rule", "area": {"999999": "off"}}, headers=admin)
    assert r.status_code == 422 and "Unknown PIN" in r.text


def test_a_rule_waits_for_a_second_person_then_applies_and_shows_in_the_effective_view(client, admin):
    from app import geo_india as G
    with SessionLocal() as db:
        G.ensure_seed(db)
        db.query(M.KV).filter(M.KV.ns == "featureWhere").delete(); db.commit()
    v = client.get("/admin/features/where/polls", headers=admin).json()["version"]
    r = client.put("/admin/features/where/polls", json={"reason": "test rule", "version": v, "state": {"KA": "off"}}, headers=admin)
    assert r.status_code == 202
    with SessionLocal() as db:
        assert LR.load(db)["rules"] == {}
        LR.apply_rules(db, "polls", {"country": {}, "state": {"KA": "off"}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
    eff = client.get("/admin/features/where/polls/effective?state=KA", headers=admin).json()
    assert eff["value"] is False and eff["decidedBy"] == "where:state"
    eff = client.get("/admin/features/where/polls/effective?state=MH", headers=admin).json()
    assert eff["value"] is True


def test_the_emergency_switch_needs_a_second_person(client, admin):
    v = client.get("/admin/features/where-emergency", headers=admin).json()["version"]
    r = client.put("/admin/features/where-emergency", json={"off": True, "reason": "test emergency", "version": v}, headers=admin)
    assert r.status_code == 202
    with SessionLocal() as db: assert LR.load(db)["emergencyOff"] is False


def test_a_per_person_effective_read_is_logged(client, admin):
    client.get("/admin/features/where/polls/people/usr_someone/effective?state=KA", headers=admin)
    with SessionLocal() as db:
        row = db.query(M.Audit).filter(M.Audit.action == "feature.where.effective_read").order_by(M.Audit.id.desc()).first()
        assert row is not None and "polls uid=usr_someone" in row.detail


def test_the_place_view_reads_no_person(client, admin):
    with SessionLocal() as db:
        before = db.query(M.Audit).filter(M.Audit.action == "feature.where.effective_read").count()
    assert client.get("/admin/features/where/polls/effective?state=KA", headers=admin).status_code == 200
    with SessionLocal() as db:
        assert db.query(M.Audit).filter(M.Audit.action == "feature.where.effective_read").count() == before


def test_the_admin_can_read_the_current_rule(client, admin):
    with SessionLocal() as db:
        LR.apply_rules(db, "polls", {"country": {}, "state": {"KA": "off"}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
    got = client.get("/admin/features/where/polls", headers=admin).json()
    assert got["rule"]["state"] == {"KA": "off"} and got["key"] == "polls"


def test_the_emergency_state_says_who_and_when(client, admin):
    with SessionLocal() as db:
        LR.set_emergency(db, {"off": False, "reason": "test state"}, SimpleNamespace(handle="owner"))
    got = client.get("/admin/features/where-emergency", headers=admin).json()
    assert got["emergencyOff"] is False and got["by"] == "owner" and got["at"]


def _country(db, key):
    return ((LR.load(db)["rules"].get(key) or {}).get("country") or {}).get("IN")


def test_a_feature_stop_is_lifted_back_to_what_was_there(client, admin):
    with SessionLocal() as db:
        LR.apply_rules(db, "polls", {"country": {"IN": "off"}, "state": {}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
        LR.set_feature_emergency(db, {"key": "polls", "off": True, "reason": "stop test"}, SimpleNamespace(handle="owner"))
        assert _country(db, "polls") == "off"
        LR.set_feature_emergency(db, {"key": "polls", "off": False, "reason": "lift test"}, SimpleNamespace(handle="owner"))
        assert _country(db, "polls") == "off"


def test_a_feature_stop_with_nothing_before_is_lifted_to_nothing(client, admin):
    with SessionLocal() as db:
        LR.apply_rules(db, "tips", {"country": {}, "state": {"KA": "off"}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
        LR.set_feature_emergency(db, {"key": "tips", "off": True, "reason": "stop test"}, SimpleNamespace(handle="owner"))
        assert _country(db, "tips") == "off"
        LR.set_feature_emergency(db, {"key": "tips", "off": False, "reason": "lift test"}, SimpleNamespace(handle="owner"))
        assert _country(db, "tips") is None
        assert LR.load(db)["rules"]["tips"]["state"] == {"KA": "off"}


def test_a_lift_with_no_recorded_stop_changes_nothing(client, admin):
    with SessionLocal() as db:
        LR.apply_rules(db, "stories", {"country": {"IN": "off"}, "state": {}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
        LR.set_feature_emergency(db, {"key": "stories", "off": False, "reason": "lift test"}, SimpleNamespace(handle="owner"))
        assert _country(db, "stories") == "off"


def test_a_rule_that_changed_since_the_request_is_refused(client, admin):
    from fastapi import HTTPException
    owner = SimpleNamespace(handle="owner")
    with SessionLocal() as db:
        LR.apply_rules(db, "polls", {"country": {}, "state": {"KA": "off"}, "district": {}, "area": {}, "radius": []}, owner)
        base = LR._rule_ver(db, "polls")
        LR.apply_rules(db, "polls", {"country": {}, "state": {"MH": "off"}, "district": {}, "area": {}, "radius": []}, owner)
        try: LR.apply_rules(db, "polls", {"country": {}, "state": {"TN": "off"}, "district": {}, "area": {}, "radius": []}, owner, "stale", base); raise AssertionError("accepted a stale rule")
        except HTTPException as e: assert e.status_code == 409 and e.detail == LR.STALE
        assert LR.load(db)["rules"]["polls"]["state"] == {"MH": "off"}


def test_a_stale_feature_stop_is_refused(client, admin):
    from fastapi import HTTPException
    owner = SimpleNamespace(handle="owner")
    with SessionLocal() as db:
        base = LR._feature_ver(db, "tips")
        LR.set_feature_emergency(db, {"key": "tips", "off": True, "reason": "first", "base": base}, owner)
        try: LR.set_feature_emergency(db, {"key": "tips", "off": True, "reason": "second", "base": base}, owner); raise AssertionError("accepted a stale stop")
        except HTTPException as e: assert e.status_code == 409


def test_pending_requests_are_listed_for_the_feature(client, admin):
    v = client.get("/admin/features/where/polls", headers=admin).json()["stopVersion"]
    r = client.put("/admin/features/where/polls/emergency", json={"off": True, "reason": "pending test", "version": v}, headers=admin)
    assert r.status_code == 202
    got = client.get("/admin/features/where/polls/pending", headers=admin).json()
    assert any(p["key"] == "polls" and p["target"] == "location.feature_emergency" and p["asked"] for p in got["pending"]), got


def test_a_write_on_an_old_read_is_refused_and_a_current_one_is_asked(client, admin):
    old = client.get("/admin/features/where/polls", headers=admin).json()["version"]
    with SessionLocal() as db:
        LR.apply_rules(db, "polls", {"country": {}, "state": {"RJ": "off"}, "district": {}, "area": {}, "radius": []}, SimpleNamespace(handle="owner"))
    stale = client.put("/admin/features/where/polls", json={"reason": "old read", "version": old, "state": {"KA": "off"}}, headers=admin)
    assert stale.status_code == 409 and stale.json()["detail"] == LR.CHANGED
    current = client.get("/admin/features/where/polls", headers=admin).json()["version"]
    ok = client.put("/admin/features/where/polls", json={"reason": "current read", "version": current, "state": {"KA": "off"}}, headers=admin)
    assert ok.status_code == 202


def test_an_emergency_on_an_old_read_is_refused(client, admin):
    old = client.get("/admin/features/where-emergency", headers=admin).json()["version"]
    with SessionLocal() as db:
        LR.set_emergency(db, {"off": True, "reason": "moved on"}, SimpleNamespace(handle="owner"))
    stale = client.put("/admin/features/where-emergency", json={"off": True, "reason": "old read", "version": old}, headers=admin)
    assert stale.status_code == 409 and stale.json()["detail"] == LR.CHANGED
    current = client.get("/admin/features/where-emergency", headers=admin).json()["version"]
    assert client.put("/admin/features/where-emergency", json={"off": True, "reason": "current read", "version": current}, headers=admin).status_code == 202


def test_a_write_without_a_version_is_refused(client, admin):
    r = client.put("/admin/features/where/polls", json={"reason": "no version", "state": {"KA": "off"}}, headers=admin)
    assert r.status_code == 422 and "version missing" in r.text
    r = client.put("/admin/features/where-emergency", json={"off": True, "reason": "no version"}, headers=admin)
    assert r.status_code == 422 and "version missing" in r.text
    r = client.put("/admin/features/where/polls/emergency", json={"off": True, "reason": "no version"}, headers=admin)
    assert r.status_code == 422 and "version missing" in r.text
