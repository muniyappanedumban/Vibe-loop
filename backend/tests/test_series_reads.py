"""Somebody's series by its id: only what this reader may see of it, in its order, asked in one go."""
import pytest
from fastapi import HTTPException
from sqlalchemy import event
from app import models as M, routes_creator_tools as T

O, F, X = "sr_owner", "sr_follower", "sr_other"
IDS = ["sr_2", "sr_hidden", "sr_1", "sr_later", "sr_circle", "sr_gone", "sr_foreign"]
def world(S, private=False, **kw):
    with S() as db:
        for i in (O, F, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush(); o = db.get(M.User, O); o.social = {"privacy": {"privateAccount": private}}; o.suspended, o.settings = kw.get("suspended", False), kw.get("settings", {})
        for i, a, how in (("sr_1", O, {}), ("sr_2", O, {}), ("sr_hidden", O, {"hidden": True}), ("sr_later", O, {"publish_at": M.now_ms() + 10 ** 8}), ("sr_circle", O, {"audience": "circle"}), ("sr_foreign", X, {})):
            p = db.get(M.Post, i) or M.Post(id=i, author_id=a, kind="thought", text="words of " + i); db.add(p)
            for k, v in {"hidden": False, "publish_at": None, "audience": "public", **how}.items(): setattr(p, k, v)
        if not db.get(M.Edge, (F, "follow", O)): db.add(M.Edge(user_id=F, kind="follow", target=O))
        if not db.get(M.Friend, (O, F)): db.add(M.Friend(user_id=O, friend_id=F, close=True))
        for a, b in ((O, X), (X, O)):
            if e := db.get(M.Edge, (a, "block", b)): db.delete(e)
        if kw.get("block"): db.add(M.Edge(user_id=kw["block"][0], kind="block", target=kw["block"][1]))
        db.flush(); T._put(db, f"series:{O}", {"items": [{"id": "sr_s", "title": "Trip", "plan": [{"title": "x"}], "posts": kw.get("ids", IDS)}]}); T._put(db, "seriesowner:sr_s", {"owner": O}); db.commit()
def read(S, who):
    keep, T._gate = T._gate, lambda *a: None
    try:
        with S() as db:
            try: return T.public_series("sr_s", db.get(M.User, who), db)
            except HTTPException as e: return e.status_code
    finally: T._gate = keep
eps = lambda S, who: [e["id"] for e in read(S, who)["episodes"]]
def only_what_may_be_seen_in_its_order(S):
    world(S); assert eps(S, X) == eps(S, F) == ["sr_2", "sr_1"] and read(S, X)["planned"] is None
    assert eps(S, O) == ["sr_2", "sr_1", "sr_later", "sr_circle", "sr_foreign"] and read(S, O)["planned"] == 1      # one's own, also what isn't out yet
def a_private_account_shows_it_to_followers_only(S):
    world(S, private=True); assert read(S, X) == 404 and eps(S, F) == ["sr_2", "sr_1"] and "sr_1" in eps(S, O)
def nobody_is_shown_a_series_of_somebody_gone_or_blocked(S):
    for kw in ({"suspended": True}, {"settings": {"deletedAt": 1}}, {"block": (O, X)}, {"block": (X, O)}): world(S, **kw); assert read(S, X) == 404, kw
def an_empty_series(S): world(S, ids=[]); assert eps(S, X) == [] and eps(S, O) == []
def two_hundred_cost_as_much_as_one(S):
    world(S)
    with S() as db:
        for i in range(60):
            if not db.get(M.Post, f"sr_n{i}"): db.add(M.Post(id=f"sr_n{i}", author_id=O, kind="thought", text="t"))
        db.commit()
    def cost(n):
        world(S, ids=[f"sr_n{i}" for i in range(n)]); keep, T._gate = T._gate, lambda *a: None
        try:
            with S() as db:
                u = db.get(M.User, X); asked = []; e = db.get_bind(); f = lambda *a: asked.append(1); event.listen(e, "before_cursor_execute", f)
                try: assert len(T.public_series("sr_s", u, db)["episodes"]) == n
                finally: event.remove(e, "before_cursor_execute", f)
                return len(asked)
        finally: T._gate = keep
    assert cost(60) == cost(1)
CASES = [only_what_may_be_seen_in_its_order, a_private_account_shows_it_to_followers_only, nobody_is_shown_a_series_of_somebody_gone_or_blocked, an_empty_series, two_hundred_cost_as_much_as_one]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
