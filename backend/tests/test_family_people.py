"""A family of people: off means gone, a yes first, nothing is seen that wasn't shared, anyone leaves at any time, and staff see counts only."""
import pytest
from sqlalchemy import select
from app import family_people as F, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import login


def _clear():
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == F.NS)): db.delete(r)
        if r := db.get(M.KV, ("appcfg", "familyPeople")): db.delete(r)
        db.commit()


@pytest.fixture
def u1(client): return login(client, "u1@demo.vibeloop.app")


@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "familyPeople", True); monkeypatch.setattr("app.adult.is_known_adult", lambda u, *a: True)
    monkeypatch.setitem(F.SHOWS, "plan", lambda db, p: {"name": f"Plan of {p.id}", "until": None})
    with SessionLocal() as db:
        for other in ("u1", "u3"):
            for a, b in (("usr_riya", other), (other, "usr_riya")):
                if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.commit(); h = {x: db.get(M.User, x).handle for x in ("usr_riya", "u1", "u3")}
    _clear(); yield h; _clear()


def who(client, h, uid): return next((m for m in (client.get("/family", headers=h).json()["family"] or {"members": []})["members"] if m["id"] == uid), None)


def test_off(client, riya):
    shut = client.get("/family", headers=riya); gone = client.delete("/family/u1", headers=riya)
    assert BASE["features"]["familyPeople"] is False and shut.status_code == 404 and gone.status_code == 200


def test_a_yes_first_then_only_what_is_shared(client, riya, u1, on):
    assert client.put("/family/asks", headers=riya, json={"handle": "nobody.like.this"}).status_code == 404
    assert client.put("/family/asks", headers=riya, json={"handle": on["u1"], "rel": "partner"}).status_code == 200 and who(client, riya, "u1")["state"] == "asked"
    assert client.get("/family", headers=u1).json()["family"] is None and client.put("/family/share", headers=u1, json={"share": ["plan"]}).status_code == 404      # asked is not in
    assert client.post("/family/usr_riya/answer", headers=u1, json={"yes": True}).json()["family"]["main"] == "usr_riya"
    assert who(client, riya, "u1")["shows"] == {} and who(client, u1, "usr_riya")["shows"] == {}      # the yes shares nothing
    client.put("/family/share", headers=u1, json={"share": ["plan"]}); m = who(client, riya, "u1"); assert m["shows"]["plan"]["name"] == "Plan of u1" and m["share"] == []
    assert client.put("/family/share", headers=u1, json={"share": ["messages"]}).status_code == 404
    client.put("/family/share", headers=u1, json={"share": []}); assert who(client, riya, "u1")["shows"] == {}
    put = lambda **b: client.put("/family/share", headers=u1, json=b); mine = lambda: who(client, u1, "u1")["share"]      # noqa: E731      one thing at a time: what another phone changed meanwhile stays
    put(item="photo", on=True); put(item="plan", on=True); assert mine() == ["photo", "plan"]; put(item="photo", on=False); assert mine() == ["plan"]; put(item="photo", on=False); put(item="plan", on=True); assert mine() == ["plan"]
    assert put(item="messages", on=True).status_code == 404 and put(item="plan").status_code == put().status_code == put(item="plan", on=True, share=[]).status_code == 422; put(item="plan", on=False); assert mine() == []
    assert client.put("/family/usr_riya/rel", headers=u1, json={"rel": "child"}).status_code == 404 and client.put("/family/u1/rel", headers=riya, json={"rel": "other"}).status_code == 200


def test_one_family_and_members_do_not_ask_or_remove(client, riya, u1, on):
    client.put("/family/asks", headers=riya, json={"handle": on["u1"]}); client.post("/family/usr_riya/answer", headers=u1, json={"yes": True}); client.put("/family/asks", headers=riya, json={"handle": on["u3"]})
    assert who(client, u1, "u3") is None      # whom the main person asked isn't told to the others
    assert client.put("/family/asks", headers=u1, json={"handle": on["usr_riya"]}).status_code == 409
    client.delete("/family/u3", headers=u1); assert who(client, riya, "u3")      # a member takes nobody off
    client.delete("/family/usr_riya", headers=u1); assert client.get("/family", headers=u1).json()["family"] is None and who(client, riya, "u1") is None


def test_staff_hold_and_limits_without_names(client, riya, u1, admin, on, monkeypatch):
    client.put("/family/asks", headers=riya, json={"handle": on["u1"]}); client.post("/family/usr_riya/answer", headers=u1, json={"yes": True}); client.put("/family/share", headers=u1, json={"share": ["plan"]})
    assert client.get("/admin/family", headers=riya).status_code in (401, 403); r = client.get("/admin/family", headers=admin).json(); assert (r["families"], r["members"]) == (1, 1)
    one = client.get("/admin/users/u1/family", headers=admin); assert one.json() == {"inFamily": True, "main": False, "people": 2, "hold": False, "why": ""}
    assert client.put("/admin/users/u1/family", headers=admin, json={"hold": True, "reason": "two people disagree"}).json()["hold"] and who(client, riya, "u1")["shows"] == {}
    assert client.put("/family/asks", headers=riya, json={"handle": on["u3"]}).status_code == 409; client.put("/admin/users/u1/family", headers=admin, json={"hold": False, "reason": "settled between them"}); assert who(client, riya, "u1")["shows"]
    assert client.put("/admin/family", headers=admin, json={"shares": [], "reason": "nothing for now"}).json()["shares"] == [] and who(client, riya, "u1")["shows"] == {}
    no = client.delete("/admin/users/usr_riya/family?reason=not+a+member", headers=admin); yes = client.delete("/admin/users/u1/family?reason=asked+by+phone", headers=admin)
    assert no.status_code == 409 and yes.status_code == 200


def test_nobody_is_in_two_families_through_old_questions(client, riya, u1, on):
    client.put("/family/asks", headers=riya, json={"handle": on["u1"]})
    with SessionLocal() as db: db.add(M.KV(ns=F.NS, key="u3:u1", value={"state": "asked", "rel": "other", "share": [], "at": 1})); db.commit()
    assert client.post("/family/usr_riya/answer", headers=u1, json={"yes": True}).status_code == 200 and client.post("/family/u3/answer", headers=u1, json={"yes": True}).status_code == 409
