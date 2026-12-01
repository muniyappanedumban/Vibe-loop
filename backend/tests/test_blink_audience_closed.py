"""A Blink is never shown to more people than its author chose. A choice the server can't carry out is refused, and nothing is posted.
Since EM-13-072 (#365) audience everyone/close/custom, include and hideFrom ARE carried out (test_blink_audience.py); what is still
refused here: the fields this server doesn't know, and a choice that isn't clear.
The first part calls the route's own function on any session; the second goes through the app."""
import itertools
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import models as M, routes_media as R

NOT_YET = "Choosing who sees a Blink isn't available yet. Nothing was posted."
BAD = "Who sees this Blink isn't clear. Nothing was posted."
OUT = "This Blink was posted before, and the choice of who sees it did not count: everyone who can see your Blinks can see it. Delete it if you don't want that."
CHAIN = "Frames of this chain are seen by everyone who can see the chain. Nothing was posted."
FIELDS = ("include", "hideFrom", "audienceIds", "visibility", "exclude")      # written out: the file collects, and fails, on code that doesn't have them
ME = "usr_riya"
BASE = {"text": "for two friends only"}
# fields this server doesn't carry out (what the app sends today, Studio.tsx: audience, include, hideFrom, close - those are carried out)
CHOICES = [{k: ["u1"]} for k in FIELDS if k not in ("include", "hideFrom")] + [{"visibility": "circle"}, {"audience": "custom", "include": ["u1"], "audienceIds": ["u1"]}, {"hideFrom": ["u3"], "exclude": ["u3"]}]
# not clear: people to include without a custom audience, custom together with close
UNCLEAR = [{"include": ["u1"]}, {"audience": "everyone", "include": ["u1"]}, {"audience": "close", "include": ["u1"]}, {"audience": "custom", "include": ["u1"], "close": True}]
ODD = [{"audience": a} for a in ("", "Everyone", "friends", "public", "selected", "circle", "only", 5, True, False, [], {}, ["close"])] + \
      [{k: v} for k in ("include", "hideFrom") for v in ("u1", "", 0, False, {}, {"u1": 1}, 5, [None], [""], [[]])] + UNCLEAR
ALLOWED = [({}, False), ({"close": False}, False), ({"close": True}, True), ({"audience": "everyone"}, False), ({"audience": "everyone", "close": False}, False), ({"audience": "close", "close": True}, True),
           ({"audience": None, "include": None, "hideFrom": None}, False), ({"audience": "everyone", "include": [], "hideFrom": [], "close": False}, False), ({"audience": "close", "include": [], "close": True}, True),
           ({"audience": "close"}, True), ({"audience": "close", "close": False}, True), ({"audience": "everyone", "close": True}, True)]      # the last three: the narrower one


def post(db, body, uid=ME): return R.create_spark(R.SparkIn(**{**BASE, **body}), db.get(M.User, uid), db)
def n(db): return len(list(db.scalars(select(M.Spark.id))))
def refused(db, body, code=422, words=NOT_YET):
    before = n(db)
    with pytest.raises(HTTPException) as e: post(db, body)
    assert e.value.status_code == code and e.value.detail == words, (body, e.value.status_code, e.value.detail)
    db.rollback(); assert n(db) == before, body

def choice_is_refused(S):
    with S() as db:
        for c in CHOICES: refused(db, c)
def odd_is_refused(S):
    with S() as db:
        for c in ODD: refused(db, c, words=BAD)
def allowed_is_posted_as_chosen(S):
    with S() as db:
        for c, close in ALLOWED: out = post(db, c); assert out["close"] is close and db.get(M.Spark, out["id"]).close is close, c
def a_queued_one_with_an_id_and_a_photo_is_refused_before_anything_is_made_public(S):
    with S() as db:
        if not db.get(M.MediaFile, "mf_blink"): db.add(M.MediaFile(id="mf_blink", owner_id=ME, mime="image/jpeg", size=1, public=False)); db.commit()
        refused(db, {"id": "s_queued", "mediaUrl": "/media/mf_blink.jpg", "audienceIds": ["u1"]})
        assert db.get(M.MediaFile, "mf_blink").public is False and not db.get(M.Spark, "s_queued")
        assert post(db, {"id": "s_queued", "mediaUrl": "/media/mf_blink.jpg", "close": True})["id"] == "s_queued"      # the same id without a choice
def one_that_is_out_already_is_not_called_unposted(S):
    """Sent by an old app to the old server, the answer got lost: it IS posted, to everyone. "Nothing was posted" would be a lie."""
    with S() as db:
        post(db, {"id": "s_out"}); refused(db, {"id": "s_out", "audienceIds": ["u1"]}, 409, OUT)
        assert post(db, {"id": "s_out"})["id"] == "s_out" and n(db) == n(db)
def someone_elses_id_tells_nothing(S):
    with S() as db: post(db, {"id": "s_theirs"}, "u1"); refused(db, {"id": "s_theirs", "audienceIds": ["u1"]})
def a_close_frame_never_joins_an_open_chain(S):
    with S() as db:
        root = post(db, {"chainOpen": True})["id"]; refused(db, {"chainOf": root, "close": True}, words=CHAIN); refused(db, {"chainOf": root, "audience": "close"}, words=CHAIN)
        assert post(db, {"chainOf": root})["close"] is False and post(db, {"chainOf": root, "audience": "everyone", "close": False})["close"] is False
        inner = post(db, {"chainOpen": True, "close": True})["id"]
        assert post(db, {"chainOf": inner})["close"] is True and post(db, {"chainOf": inner, "close": True})["close"] is True and post(db, {"chainOf": inner, "audience": "everyone"})["close"] is True
        refused(db, {"chainOf": root, "audience": "custom", "include": ["u1"]}, words=CHAIN); refused(db, {"chainOf": root, "hideFrom": ["u1"]}, words=CHAIN)

CASES = [choice_is_refused, odd_is_refused, allowed_is_posted_as_chosen, a_queued_one_with_an_id_and_a_photo_is_refused_before_anything_is_made_public, one_that_is_out_already_is_not_called_unposted,
         someone_elses_id_tells_nothing, a_close_frame_never_joins_an_open_chain]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)


# ---- through the app, seen by others: people of this file's own, so no friendship of the seed's decides what is proved ----
PEOPLE = {"bk_author": None, "bk_stranger": None, "bk_friend": False, "bk_close": True}      # what the author calls them: nobody, a friend, a close friend
def people(S):
    from app import seed
    from app.security import hash_password
    pw = hash_password(seed.DEMO_PASSWORD)
    with S() as db:
        for i, close in PEOPLE.items():
            db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True))
        db.flush()
        for i, close in PEOPLE.items():
            if close is not None: db.add(M.Friend(user_id="bk_author", friend_id=i, close=close)); db.add(M.Friend(user_id=i, friend_id="bk_author", close=False))
        db.commit()
        for i, close in PEOPLE.items():      # the setup is what it says, read back
            f = db.get(M.Friend, ("bk_author", i), populate_existing=True); assert (f and f.close) is close, i

@pytest.fixture()
def who(client):
    from app.db import SessionLocal
    from tests.conftest import login
    people(SessionLocal); return {i: login(client, f"{i}@example.com") for i in PEOPLE}
def tray(c, h): return {s["text"] for s in c.get("/bootstrap", headers=h).json()["social"]["sparks"]}
def readers(client, who, text): return {i for i in PEOPLE if text in tray(client, who[i])}

@pytest.mark.parametrize("i,body", list(enumerate(CHOICES)))
def test_nobody_sees_a_blink_with_a_choice(client, who, i, body):
    r = client.post("/sparks", headers=who["bk_author"], json={"text": f"choice {i}", **body})
    assert readers(client, who, f"choice {i}") == set() and r.status_code == 422 and r.json()["detail"] == NOT_YET      # one sentence, not a list: the app and its outbox show it as it is

@pytest.mark.parametrize("i,body", list(enumerate(UNCLEAR)))
def test_nobody_sees_an_unclear_blink(client, who, i, body):
    r = client.post("/sparks", headers=who["bk_author"], json={"text": f"unclear {i}", **body})
    assert readers(client, who, f"unclear {i}") == set() and r.status_code == 422 and r.json()["detail"] == BAD

@pytest.mark.parametrize("i,body,seen", [(0, {"audience": "custom", "include": ["bk_friend"]}, {"bk_author", "bk_friend"}), (1, {"hideFrom": ["bk_stranger"]}, {"bk_author", "bk_friend", "bk_close"}),
                                        (2, {"audience": "close", "hideFrom": ["bk_close"]}, {"bk_author"})])
def test_a_choice_is_carried_out(client, who, i, body, seen):      # EM-13-072 (#365)
    r = client.post("/sparks", headers=who["bk_author"], json={"text": f"chosen {i}", **body}); assert r.status_code == 200, r.text
    assert readers(client, who, f"chosen {i}") == seen

ALL, CLOSE = set(PEOPLE), {"bk_author", "bk_close"}
@pytest.mark.parametrize("i,body,seen", [(0, {}, ALL), (1, {"audience": "everyone", "close": False}, ALL), (2, {"close": True}, CLOSE), (3, {"audience": "close"}, CLOSE), (4, {"audience": "everyone", "close": True}, CLOSE),
                                        (5, {"audience": "close", "close": False}, CLOSE), (6, {"audience": "everyone", "include": [], "hideFrom": []}, ALL)])
def test_without_a_choice_it_is_as_before(client, who, i, body, seen):
    r = client.post("/sparks", headers=who["bk_author"], json={"text": f"plain {i}", **body}); assert r.status_code == 200, r.text
    assert readers(client, who, f"plain {i}") == seen

def test_voice_blink_body(client, who): assert client.post("/sparks", headers=who["bk_author"], json={"text": "v", "hue": 1, "hours": 24, "close": True}).json()["close"] is True
