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
        for n in ("ann", "bob", "cat"): db.add(M.User(id=f"lb_{n}", email=f"{n}@lb.test", handle=f"@lb.{n}", name=n, role="creator", hue=1, password_hash=pw, verified=True, profile={"birthDate": "1990-01-01"}))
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


def test_somebody_without_a_date_of_birth_is_asked_for_it_and_isnt_asked_to_battle(client, w):
    def born(who, v):
        with SessionLocal() as db: u = db.get(M.User, f"lb_{who}"); u.profile = {**(u.profile or {}), "birthDate": v}; db.commit()
    born("ann", None); r = ask(client, w); assert r.status_code == 403 and "date of birth" in r.text; born("ann", "1990-01-01")
    born("bob", None); assert ask(client, w).status_code == 404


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
    assert client.delete(f"/loop-battles/{i}", headers=w["cat"]).status_code == 404 and client.delete(f"/loop-battles/{i}", headers=w["bob"]).status_code == 200 and count(LoopBattleVote) == 0
    assert client.get("/loop-battles", headers=w["bob"]).json()["mine"] == [] and client.delete(f"/loop-battles/{i}", headers=w["bob"]).status_code == 404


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


def test_under_18s_cannot_ask_vote_or_be_asked(client, w):
    def teen(who, v):
        with SessionLocal() as db: u = db.get(M.User, f"lb_{who}"); u.profile = {**(u.profile or {}), "teen": v}; db.commit()
    teen("ann", True); assert ask(client, w).status_code == 403; teen("ann", False)
    teen("bob", True); r = ask(client, w); assert r.status_code == 404 and r.json()["detail"] == client.post("/loop-battles", headers=w["ann"], json={"postId": "po_ann", "theirPostId": "nope"}).json()["detail"]; teen("bob", False)
    i = start(client, w); vote = lambda: client.post(f"/loop-battles/{i}/vote", headers=w["cat"], json={"choice": "a"}).status_code  # noqa: E731
    teen("cat", True); assert vote() == 403 and client.get("/loop-battles", headers=w["cat"]).status_code == 403; teen("cat", False)
    teen("bob", True); assert vote() == 404 and client.get("/loop-battles", headers=w["cat"]).json()["live"] == []      # a creator found to be under 18 ends it


@pytest.mark.parametrize("who,how", [("bob", "no"), ("ann", "delete"), ("bob", "delete")])
def test_no_asking_again_for_30_days(client, w, who, how):
    i = ask(client, w).json()["id"]
    r = client.post(f"/loop-battles/{i}/answer", headers=w[who], json={"accept": False}) if how == "no" else client.delete(f"/loop-battles/{i}", headers=w[who])
    assert r.status_code == 200 and ask(client, w).status_code == 409 and client.post(f"/loop-battles/{i}/answer", headers=w["bob"], json={"accept": True}).status_code == 404
    with SessionLocal() as db: db.get(LoopBattle, i).at -= 31 * 86_400_000; db.commit()
    assert ask(client, w).status_code == 200


def test_an_unanswered_ask_ends_after_7_days_and_frees_its_place(client, w, monkeypatch):
    from app import loop_battles as L
    monkeypatch.setattr(L, "MAX_OPEN", 1); i = ask(client, w).json()["id"]
    with SessionLocal() as db:
        db.add(M.Loop(id="lo_cat", owner_id="lb_cat", title="c", template="t", status="released")); db.add(M.Post(id="po_cat", author_id="lb_cat", kind="photo", text="c")); db.add(M.KV(ns="loopPost", key="po_cat", value="lo_cat")); db.commit()
    assert ask(client, w, b="po_cat").status_code == 409
    with SessionLocal() as db: db.add(M.Edge(user_id="lb_bob", kind="block", target="lb_ann")); db.commit()
    r = ask(client, w, b="po_cat"); assert r.status_code == 200, r.text      # one that can't be opened any more doesn't hold a place
    with SessionLocal() as db: db.delete(db.get(M.Edge, ("lb_bob", "block", "lb_ann"))); db.get(LoopBattle, i).at -= 8 * 86_400_000; db.commit()
    assert client.post(f"/loop-battles/{i}/answer", headers=w["bob"], json={"accept": True}).status_code == 409 and client.get("/loop-battles", headers=w["bob"]).json()["mine"] == []


def test_restrict_and_notification_choices_silence_the_ask(client, w):
    with SessionLocal() as db: db.add(M.Edge(user_id="lb_bob", kind="restrict", target="lb_ann")); db.commit()
    assert ask(client, w).status_code == 200
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == "lb_bob", M.Notice.route == "LoopBattles")) == 0


def test_the_list_costs_the_same_for_one_battle_as_for_many(client, w):
    from sqlalchemy import event
    from app.db import engine
    def cost():
        client.get("/loop-battles", headers=w["cat"])      # warm the config cache first, so a refresh can't land inside the count (vibeloop8)
        n = [0]; hook = lambda *a: n.__setitem__(0, n[0] + 1)  # noqa: E731
        event.listen(engine, "before_cursor_execute", hook)
        try: r = client.get("/loop-battles", headers=w["cat"]).json()
        finally: event.remove(engine, "before_cursor_execute", hook)
        return n[0], len(r["live"])
    start(client, w); cost(); a = min(cost(), cost())   # the cheaper of two: a once-a-minute write (last seen) can land in either, never in both
    with SessionLocal() as db:
        for k in range(8): db.add(LoopBattle(a_user="lb_ann", b_user="lb_bob", a_post="po_ann", b_post="po_bob", a_loop="lo_ann", b_loop="lo_bob", status="live", ends_at=M.now_ms() + 9_000_000))
        db.commit()
    b = min(cost(), cost()); assert a[1] == 1 and b[1] == 9 and b[0] <= a[0], (a, b)
