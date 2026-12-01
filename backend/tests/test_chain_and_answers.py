"""A chain nobody may know of answers like one that doesn't exist; the answers to a sticker leave out whom a block has parted since."""
import pytest
from fastapi import HTTPException
from app import models as M, routes_signature as G, routes_blink_stickers as B

A, F, X = "ca_author", "ca_follower", "ca_stranger"
def world(S, private=False, open_=True, block=None, **kw):
    with S() as db:
        for i in (A, F, X):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush(); a = db.get(M.User, A); a.social, a.suspended, a.settings = {"privacy": {"privateAccount": private}}, kw.get("suspended", False), kw.get("settings", {})
        if not db.get(M.Edge, (F, "follow", A)): db.add(M.Edge(user_id=F, kind="follow", target=A))
        for x in (F, X):
            for p in ((A, x), (x, A)):
                if e := db.get(M.Edge, (p[0], "block", p[1])): db.delete(e)
        s = db.get(M.Spark, "ca_root") or M.Spark(id="ca_root", author_id=A, text="t", hue=1); db.add(s); s.chain_open, s.close, s.expires_at = open_, False, M.now_ms() + 10 ** 7
        db.flush()
        if block: db.add(M.Edge(user_id=block[0], kind="block", target=block[1]))
        db.commit()
def join(S, who, sid="ca_root"):
    keep, G.need = G.need, lambda *a: None
    try:
        with S() as db:
            try: return G.check_chain_join(db, db.get(M.User, who), sid).id
            except HTTPException as e: return e.status_code, e.detail
    finally: G.need = keep
NONE = (404, "That Blink has ended")
def an_unknown_one_and_a_hidden_one_answer_the_same(S):
    world(S); assert join(S, X, "nope") == NONE
    for open_ in (True, False):
        world(S, private=True, open_=open_); assert join(S, X) == NONE, open_
        for kw in ({"block": (A, X)}, {"block": (X, A)}, {"suspended": True}, {"settings": {"deletedAt": 1}}): world(S, open_=open_, **kw); assert join(S, X) == NONE, (open_, kw)
def who_may_know_gets_the_reason(S):
    world(S); assert join(S, X)[0] == 403 and "friends and followers" in join(S, X)[1] and join(S, F) == "ca_root"
    world(S, private=True); assert join(S, F) == "ca_root"
    world(S, open_=False); assert join(S, F)[0] == join(S, X)[0] == 403 and join(S, A)[0] == 403
def answers_of_the_blocked_are_not_listed(S):
    for block, want in ((None, {F, X}), ((A, X), {F}), ((X, A), {F})):
        world(S, block=block)
        with S() as db:
            if not db.get(B.BlinkSticker, "ca_st"): db.add(B.BlinkSticker(id="ca_st", spark_id="ca_root", kind="question", config={"prompt": "?"})); db.flush()
            for w in (F, X):
                if not db.get(B.StickerAnswer, ("ca_st", w)): db.add(B.StickerAnswer(sticker_id="ca_st", user_id=w, value={"text": w}))
            db.commit()
        with S() as db: u = db.get(M.User, A); got = B.responses("ca_st", u, db); assert {r["userId"] for r in got} == want and B.sticker_json(db, db.get(B.BlinkSticker, "ca_st"), u, True)["responses"] == 2, block
CASES = [an_unknown_one_and_a_hidden_one_answer_the_same, who_may_know_gets_the_reason, answers_of_the_blocked_are_not_listed]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
