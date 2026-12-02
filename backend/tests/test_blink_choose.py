"""Choosing who sees a Blink: only those picked, never those hidden from, on every surface, through the one rule (blink_rule)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from app import main, models as M, routes_media as R

import importlib.util, pathlib
_s = importlib.util.spec_from_file_location("one_rule", pathlib.Path(R.__file__).parent.parent / "tests" / "test_blink_one_rule.py"); O = importlib.util.module_from_spec(_s); _s.loader.exec_module(O)
A, STRANGER, FOLLOWER, FRIEND, CLOSE = O.A, O.STRANGER, O.FOLLOWER, O.FRIEND, O.CLOSE; ALL = O.ALL; LIVE = O.LIVE[:-1] if False else O.LIVE
class on:
    def __init__(self, yes=True): self.yes = yes
    def __enter__(self):
        from app import realtime
        self.keep = realtime.feature; realtime.feature = lambda db, u, f: self.yes if f == "blinkChoose" else self.keep(db, u, f)
    def __exit__(self, *a):
        from app import realtime
        realtime.feature = self.keep
def ask_db(S, f):
    with S() as db: return f(db)
def post(S, who=A, **b):
    with S() as db:
        try: return R.create_spark(R.SparkIn(text="t", **b), db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
def stick(S, sid):
    from app.routes_blink_stickers import BlinkSticker
    with S() as db: db.add(BlinkSticker(id="st_" + sid, spark_id=sid, kind="question", config={"prompt": "?"})); db.get(M.Spark, sid).poll = {"q": "q", "a": "a", "b": "b", "va": 0, "vb": 0}; db.commit()
def who(S, r, how=O.LIVE):
    stick(S, r["id"]); return O.seen(S, r["id"], how)
def n(S):
    with S() as db: return len(db.scalars(select(M.Spark)).all())

def off_it_is_refused(S):
    O.people(S)
    for yes in (False,):
        with on(yes):
            c = n(S)
            for b in ({"audience": "custom", "include": [FRIEND]}, {"hideFrom": [FRIEND]}, {"audience": "custom"}, {"include": [FRIEND]}): assert post(S, **b) == 422, b
            assert n(S) == c and isinstance(post(S), dict) and isinstance(post(S, audience="close"), dict)
    from app.config_resolver import BASE
    assert BASE["features"]["blinkChoose"] is False
def only_those_picked(S):
    O.people(S)
    with on():
        r = post(S, audience="custom", include=[FRIEND, STRANGER]); assert r["audience"] == "custom" and r["includeCount"] == 2
        assert who(S, r) == {A, FRIEND, STRANGER}
        assert who(S, post(S, audience="custom", include=[A, FRIEND])) == {A, FRIEND}      # oneself in the list is nothing special
def never_those_hidden_from(S):
    O.people(S)
    with on():
        assert who(S, post(S, hideFrom=[FRIEND, STRANGER])) == ALL - {FRIEND, STRANGER}
        assert who(S, post(S, audience="custom", include=[FRIEND, STRANGER], hideFrom=[FRIEND])) == {A, STRANGER}      # both lists: the narrower
        assert who(S, post(S, audience="close", hideFrom=[CLOSE])) == {A} and who(S, post(S, close=True, hideFrom=[FRIEND])) == {A, CLOSE}
        assert who(S, post(S, audience="custom", include=[CLOSE, FRIEND], close=True)) == {A, CLOSE}      # close as well: both must hold
        assert who(S, post(S, hideFrom=[])) == ALL and who(S, post(S, hideFrom=[A])) == ALL
def the_other_rules_still_hold(S):
    O.people(S)
    with on(): r = post(S, audience="custom", include=[STRANGER, FRIEND, FOLLOWER])
    stick(S, r["id"]); see = lambda: O.seen(S, r["id"])
    O.edit(S, profile={"social_private": True}); assert see() == {A, FOLLOWER}
    O.edit(S, profile={}); O.block(S, FRIEND, A); assert see() == {A, STRANGER, FOLLOWER}; O.block(S, FRIEND, A, False)
    O.edit(S, suspended=True); assert see() <= {A}; O.edit(S, suspended=False); O.edit(S, r["id"], expires_at=1); assert see() == set()
def switched_off_later_it_still_holds(S):
    O.people(S)
    with on(): r = post(S, audience="custom", include=[FRIEND])
    with on(False): assert who(S, r) == {A, FRIEND}
def what_is_not_a_choice_is_refused(S):
    O.people(S)
    with on():
        c = n(S)
        for b in ({"audience": "custom"}, {"audience": "custom", "include": []}, {"audience": "custom", "include": [A]}, {"audience": "custom", "include": ["nobody"]}, {"audience": "custom", "include": [FRIEND, "nobody"]}, {"audience": "custom", "include": "br_friend"}, {"audience": "custom", "include": [5]}, {"audience": "custom", "include": [None]}, {"audience": "custom", "include": [""]},
                  {"audience": "custom", "include": {"br_friend": 1}}, {"audience": "custom", "include": [FRIEND] * 1 + [f"u{i}" for i in range(201)]}, {"include": [FRIEND]}, {"audience": "everyone", "include": [FRIEND]}, {"audience": "close", "include": [FRIEND]}, {"hideFrom": ["nobody"]}, {"hideFrom": "x"}, {"hideFrom": [1]},
                  {"audience": "friends"}, {"audience": 5}, {"audienceIds": [FRIEND]}, {"visibility": "circle"}, {"exclude": [FRIEND]}): assert post(S, **b) == 422, b
        assert n(S) == c
def a_list_has_an_end(S):
    O.people(S)
    with S() as db: db.add_all([M.User(id=f"bl{i}", email=f"bl{i}@e.com", handle=f"@bl{i}", name="n", role="creator", hue=1, password_hash="x") for i in range(201)]); db.commit()
    many = [f"bl{i}" for i in range(201)]
    with on(): assert post(S, audience="custom", include=many) == 422 and post(S, hideFrom=many) == 422 and isinstance(post(S, audience="custom", include=many[:200]), dict)
def the_same_id_again(S):
    O.people(S)
    with on():
        r = post(S, id="bc1", audience="custom", include=[FRIEND]); assert post(S, id="bc1", audience="custom", include=[FRIEND])["id"] == "bc1"
        for b in ({}, {"audience": "custom", "include": [STRANGER]}, {"audience": "custom", "include": [FRIEND], "hideFrom": [STRANGER]}): assert post(S, id="bc1", **b) == 409, b
        assert isinstance(post(S, id="bc2"), dict) and post(S, id="bc2", audience="custom", include=[FRIEND]) == 409 and post(S, id="bc2", close=True) == 409 and isinstance(post(S, id="bc2"), dict)
        assert post(S, who=FRIEND, id="bc1") == 409
def a_chain_of_the_chosen(S):
    O.people(S)
    with on():
        r = post(S, audience="custom", include=[FRIEND, FOLLOWER], chainOpen=True); sid = r["id"]
        assert post(S, who=FRIEND, chainOf=sid, include=[CLOSE], audience="custom") == 422 and post(S, who=FRIEND, chainOf=sid, hideFrom=[CLOSE]) == 422
        assert post(S, who=CLOSE, chainOf=sid) == 404      # follows and is close, but wasn't chosen
        f = post(S, who=FRIEND, chainOf=sid); assert O.seen(S, f["id"], ("tray", "view", "reply")) == {A, FRIEND, FOLLOWER}      # the frame goes by its first Blink
        assert {i: O.frames(S, sid, i) is not None for i in O.PEOPLE} == {A: True, STRANGER: False, FOLLOWER: True, FRIEND: True, CLOSE: False}
def a_highlight_shows_only_what_is_for_everybody(S):
    from app.routes_highlights import Highlight, user_highlights
    O.people(S)
    with on(): ids = [post(S, audience="custom", include=[FRIEND])["id"], post(S, hideFrom=[STRANGER])["id"], post(S)["id"]]
    with S() as db: db.add(Highlight(id="h2", owner_id=A, title="t", spark_ids=ids)); db.commit()
    got = lambda i: [x["id"] for h in ask_db(S, lambda db: user_highlights(A, db.get(M.User, i), db)) if h["id"] == "h2" for x in h["items"]]
    assert got(FRIEND) == ids[2:] and got(A) == ids
def a_boost_is_refused(S):
    from app import spark_boost as B
    O.people(S)
    with on(): rs = [post(S, audience="custom", include=[FRIEND]), post(S, hideFrom=[FRIEND]), post(S, close=True)]; free = post(S)
    with S() as db:
        for r in rs:
            with pytest.raises(HTTPException): B._target(db, "blink", r["id"], A)
        assert B._target(db, "blink", free["id"], A).id == free["id"]
def what_cannot_be_read_lets_nobody_in(S):
    O.people(S)
    for col in ("include_ids", "hide_from"):
        for raw in ('"br_friend"', '{"br_friend": 1}', "5", "true"):
            with S() as db: db.execute(text(f"update sparks set include_ids = null, hide_from = null where id = :i"), {"i": O.B}); db.execute(text(f"update sparks set {col} = :v where id = :i"), {"v": raw, "i": O.B}); db.commit()
            assert O.seen(S, O.B) == {A}, (col, raw)
    with S() as db: db.execute(text("update sparks set include_ids = null, hide_from = null where id = :i"), {"i": O.B}); db.commit()
    assert O.seen(S, O.B) == ALL
def the_photo_is_not_for_everybody(S):
    """Only the decision here; the file itself: test_close_blinks."""
    P = R.private_blink; assert P(True, None, None) and P(False, ["x"], None) and P(False, [], None) and P(False, None, ["x"]) and not P(False, None, None) and not P(None, None, None)
    keep = (R.close_media, R.mark_public, R.signed_attachment); seen = []; R.close_media = lambda db, u, me: seen.append("private"); R.mark_public = lambda db, u, me: seen.append("public"); R.signed_attachment = lambda a: {"url": a["url"] + "?signed"}
    O.people(S)
    try:
        with on():
            for b, want in (({"audience": "custom", "include": [FRIEND]}, "private"), ({"hideFrom": [FRIEND]}, "private"), ({"close": True}, "private"), ({}, "public"), ({"hideFrom": [A]}, "public")):
                seen.clear(); r = post(S, mediaUrl="/media/abc.jpg", **b); assert seen == [want] and r["mediaUrl"].endswith("?signed") is (want == "private"), (b, seen, r)
    finally: R.close_media, R.mark_public, R.signed_attachment = keep
CASES = [a_list_has_an_end, off_it_is_refused, only_those_picked, never_those_hidden_from, the_other_rules_still_hold, switched_off_later_it_still_holds, what_is_not_a_choice_is_refused, the_same_id_again, a_chain_of_the_chosen, a_highlight_shows_only_what_is_for_everybody, a_boost_is_refused, what_cannot_be_read_lets_nobody_in, the_photo_is_not_for_everybody]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
