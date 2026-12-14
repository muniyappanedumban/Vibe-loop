"""R184: a rollout can be limited to Indian states and cities. Outside, unknown and excluded places never get it."""
from types import SimpleNamespace

import pytest

from app import feature_registry as FR, geo_india as G
from app.db import SessionLocal
from app import models as M

KA_BLR = "KA:bengaluru-urban"


def roll(**kw): return {"pct": 100, "salt": "s", "state": "published", **kw}


def on(rolls, where=None, key="polls"): return FR.apply({key: True}, {key: rolls}, {}, "usr_1", {}, {}, None, {"place": where})


def test_inside_the_named_state_gets_it():
    f, why = on(roll(states=["KA"]), {"state": "KA", "city": ""})
    assert f["polls"] is True and "polls" not in why


def test_outside_the_named_state_does_not():
    f, why = on(roll(states=["KA"]), {"state": "MH", "city": ""})
    assert f["polls"] is False and why["polls"] == "rollout:where"


def test_unknown_place_is_outside_any_named_place():
    assert on(roll(states=["KA"]), None)[0]["polls"] is False
    assert on(roll(cities=[KA_BLR]), {})[0]["polls"] is False


def test_same_district_name_in_two_states_is_two_places():
    aurangabad_mh, aurangabad_br = "MH:aurangabad", "BR:aurangabad"
    assert on(roll(cities=[aurangabad_mh]), {"state": "MH", "city": aurangabad_mh})[0]["polls"] is True
    assert on(roll(cities=[aurangabad_mh]), {"state": "BR", "city": aurangabad_br})[0]["polls"] is False


def test_exclude_wins_over_the_named_places():
    assert on(roll(states=["KA"], exclude={"states": ["KA"], "cities": []}), {"state": "KA"})[0]["polls"] is False
    assert on(roll(states=["KA"], exclude={"states": [], "cities": [KA_BLR]}), {"state": "KA", "city": KA_BLR})[0]["polls"] is False
    assert on(roll(states=["KA"], exclude={"states": [], "cities": ["KA:mysuru"]}), {"state": "KA", "city": KA_BLR})[0]["polls"] is True


def test_no_named_places_means_no_location_limit():
    assert on(roll(), None)[0]["polls"] is True
    assert on(roll(exclude={"states": ["MH"], "cities": []}), None)[0]["polls"] is True


def test_the_cohort_still_decides_first():
    f, why = FR.apply({"polls": True}, {"polls": roll(pct=0, states=["KA"])}, {}, "usr_1", {}, {}, None, {"place": {"state": "KA"}})
    assert f["polls"] is False and why["polls"] == "rollout:0%"


def test_no_place_lookup_when_no_rollout_or_rule_names_a_place(monkeypatch):
    from app import geo_india
    from app.db import SessionLocal as SL
    from app import models as MM
    with SL() as db:
        db.query(MM.KV).filter(MM.KV.ns == "featureWhere").delete(); db.commit()
    def no_lookup(db, u): raise AssertionError("a place was looked up")
    monkeypatch.setattr(geo_india, "where_of", no_lookup)
    with SL() as db:
        class U: profile = {"pin": "560001"}; state = "KA"
        ctx = FR.where_for(db, U(), {"polls": roll(pct=50)})
        assert ctx["place"] is None and ctx["rules"] == {} and ctx["emergencyOff"] is False
def test_rollback_takes_the_places_back_from_the_snapshot():
    cur = roll(states=["KA"], cities=[KA_BLR], exclude={"states": ["MH"], "cities": []})
    FR.restore_places(cur, {"pct": 10, "states": ["TN"], "cities": [], "exclude": {"states": [], "cities": []}})
    assert cur["states"] == ["TN"] and cur["cities"] == [] and cur["exclude"] == {"states": [], "cities": []}
    FR.restore_places(cur, {"pct": 10})
    assert "states" not in cur and "cities" not in cur and "exclude" not in cur


def test_the_draft_checks_states_and_cities_and_keeps_the_places_as_pending(client, admin):
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "states": ["ZZ"], "reason": "test places"}, headers=admin)
    assert r.status_code == 422 and "Unknown state code ZZ" in r.text
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "cities": ["Bengaluru Urban"], "reason": "test places"}, headers=admin)
    assert r.status_code == 422 and "STATE:District" in r.text
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "cities": ["KA:Nowhere"], "reason": "test places"}, headers=admin)
    assert r.status_code == 422 and "Unknown city" in r.text
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "states": ["KA"], "cities": ["KA:Bengaluru Urban"], "exclude": {"states": ["MH"], "cities": []}, "reason": "test places"}, headers=admin)
    assert r.status_code == 200
    assert r.json()["pending"]["where"] == {"states": ["KA"], "cities": [KA_BLR], "exclude": {"states": ["MH"], "cities": []}}
    with SessionLocal() as db:
        row = db.query(M.Audit).filter(M.Audit.action == "feature.rollout.draft", M.Audit.detail.like("polls%where: states KA%")).order_by(M.Audit.id.desc()).first()
        assert row is not None and KA_BLR in row.detail and "exclude MH" in row.detail


def test_the_person_s_city_is_the_district_id():
    with SessionLocal() as db:
        G.ensure_seed(db)
        u = SimpleNamespace(state="KA", profile={"district": KA_BLR})
        here = G.where_of(db, u)
        assert (here["state"], here["city"], here["country"]) == ("KA", KA_BLR, "IN")
        there = G.where_of(db, SimpleNamespace(state="", profile={"pin": "560001"}))
        assert (there["state"], there["city"], there["pin"]) == ("KA", KA_BLR, "560001")


def test_on_only_in_tamil_nadu_when_the_switch_is_on():
    rolls = roll(states=["TN"])
    assert on(rolls, {"state": "TN"})[0]["polls"] is True
    assert on(rolls, {"state": "KA"})[0]["polls"] is False
    assert on(rolls, None)[0]["polls"] is False


def test_a_rollout_never_turns_on_a_switch_that_is_off():
    f, _ = FR.apply({"polls": False}, {"polls": roll(states=["TN"])}, {}, "usr_1", {}, {}, None, {"place": {"state": "TN"}})
    assert f["polls"] is False
