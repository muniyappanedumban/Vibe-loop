"""Live Lane on /bootstrap (vibeloop4's finding): only upcoming or running lives; never a blocked person's, either way; a
followers-only live only for followers."""
import itertools
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

_n = itertools.count()


def live(author, status="scheduled", audience="everyone", at=None):
    with SessionLocal() as db:
        i = f"lv_t{next(_n)}"; db.add(M.LiveEvent(id=i, author_id=author, title="t " + i, at=at or M.now_ms() + 3_600_000, hue=1, status=status, audience=audience)); db.commit(); return i


def lane(client, h): return [x["id"] for x in client.get("/bootstrap", headers=h).json()["social"]["lives"]]


def test_only_upcoming_or_running(client, riya):
    up, on, done, gone, old = live("u1"), live("u1", "live"), live("u1", "ended"), live("u1", "cancelled"), live("u1", at=M.now_ms() - 86_400_000)
    got = lane(client, riya); assert up in got and on in got and done not in got and gone not in got and old not in got


def test_blocked_either_way_and_followers_only(client, riya):
    a, b, f = live("u1"), live("u2"), live("u3", audience="followers")
    with SessionLocal() as db:
        db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); db.add(M.Edge(user_id="u2", kind="block", target="usr_riya"))
        db.query(M.Edge).filter_by(user_id="usr_riya", kind="follow", target="u3").delete(); db.commit()
    got = lane(client, riya); assert a not in got and b not in got and f not in got
    with SessionLocal() as db: db.merge(M.Edge(user_id="usr_riya", kind="follow", target="u3")); db.commit()
    assert f in lane(client, riya)
