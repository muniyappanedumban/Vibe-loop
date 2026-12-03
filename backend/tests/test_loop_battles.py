"""Loop Battles: both creators agree, one vote each, nobody votes in their own, blocks and hidden Drops end it, deletions take it along."""
import pytest
from conftest import login
from app import models as M
from app.db import SessionLocal
from app.loop_battles import LoopBattle, LoopBattleVote
from sqlalchemy import func, select


@pytest.fixture()
def w(client, riya, admin):
    """Two creators (ann, bob) with a released Loop and its public Drop each, and a voter (cat)."""
    from app import config_resolver as R
    with SessionLocal() as db:
        pw = db.get(M.User, "usr_riya").password_hash
        for n in ("ann", "bob", "cat"): db.add(M.User(id=f"lb_{n}", email=f"{n}@lb.test", handle=f"@lb.{n}", name=n, role="creator", hue=1, password_hash=pw, verified=True))
        db.flush()
        for n in ("ann", "bob"):
            db.add(M.Loop(id=f"lo_{n}", owner_id=f"lb_{n}", title=n, template="t", status="released")); db.add(M.Post(id=f"po_{n}", author_id=f"lb_{n}", kind="photo", text=n)); db.add(M.KV(ns="loopPost", key=f"po_{n}", value=f"lo_{n}"))
        db.commit()
    c = client; assert c.put("/admin/config/base", headers=admin, json={"features": {"loopBattles": True}}).status_code == 200
    return {n: login(c, f"{n}@lb.test") for n in ("ann", "bob", "cat")}


def ask(c, w, who="ann", a="po_ann", b="po_bob"): return c.post("/loop-battles", headers=w[who], json={"postId": a, "theirPostId": b})
def start(c, w):
    r = ask(c, w); assert r.status_code == 200, r.text; i = r.json()["id"]
    assert c.post(f"/loop-battles/{i}/answer", headers=w["bob"], json={"accept": True}).json()["status"] == "live"; return i
def count(t):
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(t))


def test_off_by_default_and_no_vote_before_both_agree(client, riya):
    assert client.get("/loop-battles", headers=riya).status_code == 403


def test_both_agree_then_one_vote_each_and_totals_only(client, w):
    assert client.get("/loop-battles", headers=w["ann"]).json()["myDrops"] == [{"postId": "po_ann", "title": "ann"}] and client.get("/loop-battles", headers=w["cat"]).json()["myDrops"] == []
    i = ask(client, w).json()["id"]; v = lambda who, ch="a": client.post(f"/loop-battles/{i}/vote", headers=w[who], json={"choice": ch})  # noqa: E731
    assert v("cat").status_code == 404                                                        # not started
    assert client.post(f"/loop-battles/{i}/answer", headers=w["ann"], json={"accept": True}).status_code == 403   # the asker can't say yes for them
    assert client.post(f"/loop-battles/{i}/answer", headers=w["bob"], json={"accept": True}).status_code == 200
    assert v("ann").status_code == v("bob").status_code == 403
    r = v("cat"); assert r.status_code == 200 and r.json()["a"]["votes"] == 1 and r.json()["myVote"] == "a"
    assert v("cat", "b").status_code == 409 and count(LoopBattleVote) == 1
    seen = client.get("/loop-battles", headers=w["bob"]).json()["mine"][0]; assert seen["a"]["votes"] == 1 and "lb_cat" not in str(seen)   # totals, never who


def test_the_database_itself_refuses_a_second_vote(client, w):
    from sqlalchemy.exc import IntegrityError
    i = start(client, w)
    with SessionLocal() as db:
        db.add(LoopBattleVote(battle_id=i, user_id="lb_cat", choice="a")); db.commit(); db.expunge_all()
        db.add(LoopBattleVote(battle_id=i, user_id="lb_cat", choice="b"))
        with pytest.raises(IntegrityError): db.commit()


def test_only_released_loops_of_the_right_people(client, w):
    assert ask(client, w, a="po_bob", b="po_ann").status_code == 400 and ask(client, w, b="po_ann").status_code == 400
    with SessionLocal() as db: db.get(M.Loop, "lo_bob").status = "testing"; db.commit()
    assert ask(client, w).status_code == 409


def test_a_block_a_withdrawn_loop_or_a_private_account_hides_it_at_once(client, w):
    i = start(client, w); sees = lambda: any(x["id"] == i for x in client.get("/loop-battles", headers=w["cat"]).json()["live"])  # noqa: E731
    vote = lambda: client.post(f"/loop-battles/{i}/vote", headers=w["cat"], json={"choice": "a"}).status_code  # noqa: E731
    assert sees()
    with SessionLocal() as db: db.add(M.Edge(user_id="lb_bob", kind="block", target="lb_cat")); db.commit()
    assert not sees() and vote() == 404
    with SessionLocal() as db: db.delete(db.get(M.Edge, ("lb_bob", "block", "lb_cat"))); db.get(M.Loop, "lo_ann").status = "locked"; db.commit()
    assert not sees() and vote() == 404
    with SessionLocal() as db: db.get(M.Loop, "lo_ann").status = "released"; u = db.get(M.User, "lb_ann"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    assert not sees() and vote() == 404


def test_no_after_the_end_and_either_creator_can_stop_it(client, w):
    i = start(client, w)
    with SessionLocal() as db: db.get(LoopBattle, i).ends_at = 1; db.commit()
    assert client.post(f"/loop-battles/{i}/vote", headers=w["cat"], json={"choice": "a"}).status_code == 409
    assert client.delete(f"/loop-battles/{i}", headers=w["cat"]).status_code == 404 and client.delete(f"/loop-battles/{i}", headers=w["bob"]).status_code == 200 and count(LoopBattle) == 0


def test_deleting_the_drop_the_loop_or_the_account_takes_battles_and_votes_along(client, w):
    from app.routes_trust import erase_steps
    def ready():
        i = start(client, w); assert client.post(f"/loop-battles/{i}/vote", headers=w["cat"], json={"choice": "b"}).status_code == 200
    ready(); assert client.delete("/posts/po_ann", headers=w["ann"]).status_code == 200; assert count(LoopBattle) == count(LoopBattleVote) == 0
    with SessionLocal() as db: db.get(M.Post, "po_ann").hidden = False; db.commit()
    ready()
    with SessionLocal() as db: db.delete(db.get(M.Loop, "lo_ann")); db.commit()
    assert count(LoopBattle) == count(LoopBattleVote) == 0
    with SessionLocal() as db: db.add(M.Loop(id="lo_ann", owner_id="lb_ann", title="x", template="t", status="released")); db.commit()
    ready()
    with SessionLocal() as db: erase_steps(db, "lb_cat"); db.commit()
    assert count(LoopBattle) == 1 and count(LoopBattleVote) == 0      # the voter leaves: only their vote goes
    with SessionLocal() as db: erase_steps(db, "lb_bob"); db.commit()
    assert count(LoopBattle) == 0
