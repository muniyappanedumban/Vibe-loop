"""R185: a per-person override (an allow grant) sits below the place rules. A place "off" and the emergency stop win over it;
where no place rule decides, the grant still turns the feature on for that person."""
from types import SimpleNamespace

import pytest

from app import location_rules as LR
from app import models as M
from app.db import SessionLocal
from tests.test_per_person_enable import F, grant, on, route, v2  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")
OWNER = SimpleNamespace(handle="owner")
NO_RULE = {"country": {}, "state": {}, "district": {}, "area": {}, "radius": []}


def lives_in(uid, state):
    with SessionLocal() as db: db.get(M.User, uid).state = state; db.commit()


def place_rule(rule):
    with SessionLocal() as db: LR.apply_rules(db, F, {**NO_RULE, **rule}, OWNER)


def emergency(off):
    with SessionLocal() as db: LR.set_emergency(db, {"off": off, "reason": "override test"}, OWNER)


@pytest.fixture(autouse=True)
def clean():
    with SessionLocal() as db: was = db.get(M.User, "usr_riya").state
    place_rule({}); emergency(False)
    yield
    place_rule({}); emergency(False)
    lives_in("usr_riya", was)      # put riya's state back for later tests


def test_a_place_off_wins_over_a_persons_allow(client, admin, riya, v2):
    lives_in("usr_riya", "KA"); grant(client, admin)
    assert on(client, riya) is True and route(client, riya) == 200
    place_rule({"state": {"KA": "off"}})
    assert on(client, riya) is False and route(client, riya) == 403


def test_the_allow_still_works_outside_the_place(client, admin, riya, v2):
    lives_in("usr_riya", "TN"); grant(client, admin)
    place_rule({"state": {"KA": "off"}})
    assert on(client, riya) is True and route(client, riya) == 200


def test_the_emergency_stop_wins_over_a_persons_allow(client, admin, riya, v2):
    lives_in("usr_riya", "TN"); grant(client, admin)
    emergency(True)
    assert on(client, riya) is False and route(client, riya) == 403
    emergency(False)
    assert on(client, riya) is True and route(client, riya) == 200
