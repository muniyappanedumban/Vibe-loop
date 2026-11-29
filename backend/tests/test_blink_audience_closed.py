"""A Blink is never shown to more people than its author chose. A choice the server can't carry out is refused, and nothing is posted.
The first part calls the route's own function on any session; the second goes through the app."""
import itertools
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import models as M, routes_media as R

ME = "usr_riya"
BASE = {"text": "for two friends only"}
# what the app sends today (Studio.tsx): audience, include, hideFrom, close
CHOICES = [{"audience": "custom", "include": ["u1", "u2"]}, {"audience": "custom", "include": []}, {"audience": "custom"}, {"include": ["u1"]}, {"audience": "everyone", "include": ["u1"]},
           {"audience": "close", "include": ["u1"]}, {"audience": "custom", "include": ["u1"], "close": True}, {"hideFrom": ["u3"]}, {"audience": "everyone", "hideFrom": ["u3"]}, {"audience": "close", "hideFrom": ["u3"], "close": True}]
ODD = [{"audience": a} for a in ("", "Everyone", "friends", "public", "selected", "circle", "only", 5, True, False, [], {}, ["close"])] + \
      [{k: v} for k in ("include", "hideFrom") for v in ("u1", "", 0, False, {}, {"u1": 1}, 5, [None], [""], [[]])] + [{k: ["u1"]} for k in R.BLINK_CHOICES if k not in ("include", "hideFrom")] + [{"visibility": "circle"}]
ALLOWED = [({}, False), ({"close": False}, False), ({"close": True}, True), ({"audience": "everyone"}, False), ({"audience": "everyone", "close": False}, False), ({"audience": "close", "close": True}, True),
           ({"audience": None, "include": None, "hideFrom": None}, False), ({"audience": "everyone", "include": [], "hideFrom": [], "close": False}, False), ({"audience": "close", "include": [], "close": True}, True),
           ({"audience": "close"}, True), ({"audience": "close", "close": False}, True), ({"audience": "everyone", "close": True}, True)]      # the last three: the narrower one


def post(db, body, uid=ME): return R.create_spark(R.SparkIn(**{**BASE, **body}), db.get(M.User, uid), db)
def n(db): return len(list(db.scalars(select(M.Spark.id))))
def refused(db, body, code=422, words=R.BLINK_NOT_YET):
    before = n(db)
    with pytest.raises(HTTPException) as e: post(db, body)
    assert e.value.status_code == code and e.value.detail == words, (body, e.value.status_code, e.value.detail)
    db.rollback(); assert n(db) == before, body

def choice_is_refused(S):
    with S() as db:
        for c in CHOICES: refused(db, c)
def odd_is_refused(S):
    with S() as db:
        for c in ODD: refused(db, c)
def allowed_is_posted_as_chosen(S):
    with S() as db:
        for c, close in ALLOWED: out = post(db, c); assert out["close"] is close and db.get(M.Spark, out["id"]).close is close, c
def a_queued_one_with_an_id_and_a_photo_is_refused_before_anything_is_made_public(S):
    with S() as db:
        if not db.get(M.MediaFile, "mf_blink"): db.add(M.MediaFile(id="mf_blink", owner_id=ME, mime="image/jpeg", size=1, public=False)); db.commit()
        refused(db, {"id": "s_queued", "mediaUrl": "/media/mf_blink.jpg", "audience": "custom", "include": ["u1"]})
        assert db.get(M.MediaFile, "mf_blink").public is False and not db.get(M.Spark, "s_queued")
        assert post(db, {"id": "s_queued", "mediaUrl": "/media/mf_blink.jpg", "close": True})["id"] == "s_queued"      # the same id without a choice
def one_that_is_out_already_is_not_called_unposted(S):
    """Sent by an old app to the old server, the answer got lost: it IS posted, to everyone. "Nothing was posted" would be a lie."""
    with S() as db:
        post(db, {"id": "s_out"}); refused(db, {"id": "s_out", "audience": "custom", "include": ["u1"]}, 409, R.BLINK_OUT)
        assert post(db, {"id": "s_out"})["id"] == "s_out" and n(db) == n(db)
def someone_elses_id_tells_nothing(S):
    with S() as db: post(db, {"id": "s_theirs"}, "u1"); refused(db, {"id": "s_theirs", "audience": "custom", "include": ["u1"]})
def a_close_frame_never_joins_an_open_chain(S):
    with S() as db:
        root = post(db, {"chainOpen": True})["id"]; refused(db, {"chainOf": root, "close": True}, words=R.BLINK_CHAIN); refused(db, {"chainOf": root, "audience": "close"}, words=R.BLINK_CHAIN)
        assert post(db, {"chainOf": root})["close"] is False and post(db, {"chainOf": root, "audience": "everyone", "close": False})["close"] is False
        inner = post(db, {"chainOpen": True, "close": True})["id"]
        assert post(db, {"chainOf": inner})["close"] is True and post(db, {"chainOf": inner, "close": True})["close"] is True and post(db, {"chainOf": inner, "audience": "everyone"})["close"] is True

CASES = [choice_is_refused, odd_is_refused, allowed_is_posted_as_chosen, a_queued_one_with_an_id_and_a_photo_is_refused_before_anything_is_made_public, one_that_is_out_already_is_not_called_unposted,
         someone_elses_id_tells_nothing, a_close_frame_never_joins_an_open_chain]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)


# ---- through the app, seen by someone else ----
def tray(c, h): return {s["text"] for s in c.get("/bootstrap", headers=h).json()["social"]["sparks"]}
@pytest.fixture()
def other(client):
    from tests.conftest import login
    from app.db import SessionLocal
    with SessionLocal() as db: db.merge(M.Friend(user_id=ME, friend_id="u1")); db.merge(M.Friend(user_id="u1", friend_id=ME)); db.commit()
    return login(client, "u1@demo.vibeloop.app")

@pytest.mark.parametrize("i,body", list(enumerate(CHOICES)))
def test_nobody_sees_a_blink_with_a_choice(client, riya, other, i, body):
    r = client.post("/sparks", headers=riya, json={"text": f"choice {i}", **body})
    assert f"choice {i}" not in tray(client, other) | tray(client, riya) and r.status_code == 422 and r.json()["detail"] == R.BLINK_NOT_YET      # one sentence, not a list: the app and its outbox show it as it is

@pytest.mark.parametrize("i,body,seen", [(0, {}, True), (1, {"audience": "everyone", "close": False}, True), (2, {"close": True}, False), (3, {"audience": "close"}, False), (4, {"audience": "everyone", "close": True}, False)])
def test_without_a_choice_it_is_as_before(client, riya, other, i, body, seen):
    r = client.post("/sparks", headers=riya, json={"text": f"plain {i}", **body}); assert r.status_code == 200, r.text
    assert (f"plain {i}" in tray(client, other)) is seen and f"plain {i}" in tray(client, riya)

def test_voice_blink_body(client, riya): assert client.post("/sparks", headers=riya, json={"text": "v", "hue": 1, "hours": 24, "close": True}).json()["close"] is True
