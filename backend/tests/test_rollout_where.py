"""R184: a rollout can be limited to Indian states and cities. Outside, unknown and excluded places never get it."""
from app import feature_registry as FR
from app.db import SessionLocal
from app import models as M


def roll(**kw): return {"pct": 100, "salt": "s", "state": "published", **kw}


def on(rolls, where=None, key="polls"): return FR.apply({key: True}, {key: rolls}, {}, "usr_1", {}, {}, None, where)


def test_inside_the_named_state_gets_it():
    f, why = on(roll(states=["KA"]), {"state": "KA", "city": ""})
    assert f["polls"] is True and "polls" not in why


def test_outside_the_named_state_does_not():
    f, why = on(roll(states=["KA"]), {"state": "MH", "city": ""})
    assert f["polls"] is False and why["polls"] == "rollout:where"


def test_unknown_place_is_outside_any_named_place():
    assert on(roll(states=["KA"]), None)[0]["polls"] is False
    assert on(roll(cities=["Pune"]), {})[0]["polls"] is False


def test_a_named_city_counts_inside_its_state_or_alone():
    assert on(roll(cities=["Pune"]), {"state": "MH", "city": "pune"})[0]["polls"] is True
    assert on(roll(cities=["Pune"]), {"state": "MH", "city": "Nagpur"})[0]["polls"] is False


def test_exclude_wins_over_the_named_places():
    assert on(roll(states=["KA"], exclude={"states": ["KA"], "cities": []}), {"state": "KA"})[0]["polls"] is False
    assert on(roll(states=["KA"], exclude={"states": [], "cities": ["mysuru"]}), {"state": "KA", "city": "Mysuru"})[0]["polls"] is False
    assert on(roll(states=["KA"], exclude={"states": [], "cities": ["mysuru"]}), {"state": "KA", "city": "Hubballi"})[0]["polls"] is True


def test_no_named_places_means_no_location_limit():
    assert on(roll(), None)[0]["polls"] is True
    assert on(roll(exclude={"states": ["MH"], "cities": []}), None)[0]["polls"] is True


def test_the_cohort_still_decides_first():
    f, why = FR.apply({"polls": True}, {"polls": roll(pct=0, states=["KA"])}, {}, "usr_1", {}, {}, None, {"state": "KA"})
    assert f["polls"] is False and why["polls"] == "rollout:0%"


def test_the_draft_checks_the_state_codes_and_keeps_the_places_as_pending(client, admin):
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "states": ["ZZ"], "reason": "test places"}, headers=admin)
    assert r.status_code == 422 and "Unknown state code ZZ" in r.text
    r = client.put("/admin/features/rollouts/polls", json={"pct": 10, "states": ["KA"], "cities": ["Mysuru"], "exclude": {"states": ["MH"], "cities": []}, "reason": "test places"}, headers=admin)
    assert r.status_code == 200
    p = r.json()["pending"]
    assert p["where"] == {"states": ["KA"], "cities": ["Mysuru"], "exclude": {"states": ["MH"], "cities": []}}
    with SessionLocal() as db:
        row = db.query(M.Audit).filter(M.Audit.action == "feature.rollout.draft", M.Audit.detail.like("polls%where: states KA%")).order_by(M.Audit.id.desc()).first()
        assert row is not None and "cities Mysuru" in row.detail and "exclude MH" in row.detail


def test_no_lookup_when_no_rollout_names_a_place():
    assert FR.where_for(None, object(), {"polls": roll(pct=50)}) is None
    assert FR.where_for(None, object(), {}) is None
