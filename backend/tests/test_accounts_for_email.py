"""Which accounts an address has is told only to an account that is the address's own."""
from app import models as M, ratelimit, signup_proof as SP
from app.db import SessionLocal
from tests.test_signup_proof import ME, V, PW, code, enter, made, phone_only, post

def see(client, tok): ratelimit.limiter.reset(); r = client.get("/me/accounts-for-email", headers={"Authorization": "Bearer " + tok}); assert r.status_code == 200, r.text; return r.json()
def ids(d): return [a["id"] for a in d["accounts"]]

def test_one_finished_by_phone_alone_sees_itself(client):
    phone_only(client); mine = made(client); t = enter(client, code(client, "9876500077"), "9876500077").json()["token"]; d = see(client, t)
    assert ids(d) == ["usr_byphone"] and d["count"] == 1 and mine["user"]["handle"] not in str(d)
    d = see(client, mine["token"]); assert ids(d) == [mine["user"]["id"]] and d["count"] == 1
def test_one_given_back_sees_itself(client):
    mine = made(client); phone_only(client); t = enter(client, code(client, "9876500077"), "9876500077").json()["token"]
    with SessionLocal() as db: u = db.get(M.User, "usr_byphone"); u.phone, u.phone_verified = None, False; db.merge(M.KV(ns=SP.GIVEN_BACK, key=u.id, value={})); db.commit()
    d = see(client, t); assert ids(d) == ["usr_byphone"] and d["count"] == 1 and ids(see(client, mine["token"])) == [mine["user"]["id"]]
def test_an_unfinished_sign_up_sees_itself(client):
    r = post(client, "/auth/signup", email=V, password=PW, name="S", handle="stranger1").json(); mine = made(client); d = see(client, r["token"])      # the password sign-up first: once the address has a finished account it refuses one
    assert ids(d) == [r["user"]["id"]] and d["count"] == 1 and mine["user"]["handle"] not in str(d)
def test_two_that_proved_it_see_each_other(client):
    a = made(client); b = made(client); assert a["user"]["id"] != b["user"]["id"]
    for t in (a["token"], b["token"]): d = see(client, t); assert set(ids(d)) == {a["user"]["id"], b["user"]["id"]} and d["count"] == 2
