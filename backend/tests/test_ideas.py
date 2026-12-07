"""The idea board: one vote each, nobody sees whose idea it is, staff say what happens. Off by default."""
import pytest
from app import config_resolver as R, ideas as I, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "ideas", True); cache.clear(); yield; cache.clear()

def add(client, h, title="Dark mode for maps"): return client.post("/ideas", headers=h, json={"title": title})
def board(client, h, q=""): return client.get("/ideas" + q, headers=h).json()["items"]
def vote(client, h, i): return client.post(f"/ideas/{i}/vote", headers=h)

def test_off_by_default(client, riya): assert client.get("/ideas", headers=riya).status_code == 404 and add(client, riya).status_code == 404

def test_one_vote_each_and_no_author(client, riya, on):
    i = add(client, riya).json()["id"]; j = add(client, riya, "Bigger buttons").json()["id"]; other = login(client, "u4@demo.vibeloop.app")
    assert vote(client, other, j).json()["votes"] == 1 and vote(client, riya, j).json()["votes"] == 2 and [x["id"] for x in board(client, other)] == [j, i]
    assert vote(client, other, j).json()["votes"] == 1 and "riya" not in str(board(client, other)).lower() and board(client, other)[0]["mine"] is False

def test_five_a_day(client, riya, on): assert [add(client, riya, f"Idea number {n}").status_code for n in range(6)] == [200] * 5 + [429]

def test_staff_say_what_happens(client, riya, admin, on):
    i = add(client, riya).json()["id"]; say = lambda h, s: client.post(f"/admin/ideas/{i}/status", headers=h, json={"status": s})      # noqa: E731
    assert say(riya, "done").status_code == 403 and client.get("/admin/ideas", headers=riya).status_code == 403
    assert say(admin, "done").json()["status"] == "done" and vote(client, riya, i).status_code == 409 and client.get("/admin/ideas", headers=admin).json()["items"][0]["author"]
    say(admin, "hidden"); other = login(client, "u4@demo.vibeloop.app"); assert board(client, other) == [] and [x["id"] for x in board(client, riya, "?mine=true")] == [i]
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.title.like("Your idea %")).count() == 2

def test_two_that_are_the_same(client, riya, admin, on):
    i, j = add(client, riya).json()["id"], add(client, riya, "Dark maps please").json()["id"]; other = login(client, "u4@demo.vibeloop.app")
    vote(client, riya, i); vote(client, other, i); vote(client, riya, j)
    assert client.post(f"/admin/ideas/{i}/merge", headers=admin, json={"into": j}).json()["votes"] == 2 and [x["id"] for x in board(client, riya)] == [j]
    with SessionLocal() as db: assert {k.key for k in db.query(M.KV).filter(M.KV.ns == I.VOTE)} == {f"{j}:usr_riya", f"{j}:u4"}

def test_an_idea_can_be_reported(client, riya, on):
    from app.report_target import state
    i = add(client, riya).json()["id"]; other = login(client, "u4@demo.vibeloop.app")
    r = client.post("/reports", headers=other, json={"target": f"idea:{i}", "reason": "harassment"}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert (state(db, f"idea:{i}"), state(db, "idea:idea_none")) == ("here", "gone")
