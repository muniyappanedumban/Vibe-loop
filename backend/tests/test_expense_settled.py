"""R72 (vibeloop1, 5 Dec): a hand-made "Settled" mark on a payee card shared in a chat. OFF by default; both people see who and when;
it can be taken back; it goes with the share, the card and the person who made it. No money and no balance."""
from app import models as M
from app.addons import routes_addons_b15 as B
from app.db import SessionLocal
from tests.test_trust_safety import cfg

def setup(client, admin, riya, on=True):
    cfg(client, admin, {"features": {"expenseSettled": on}, "addons": {"hush": {"expenseCards": True}}})
    with SessionLocal() as db: c = M.Conv(members=["usr_riya", "u1"]); db.add(c); db.commit(); cid = c.id
    card = client.post("/addons/b15/cards", headers=riya, json={"name": "Riya K", "upi": "riya@okbank", "note": ""}).json()
    assert client.post(f"/addons/b15/convs/{cid}/cards", headers=riya, json={"cardId": card["id"]}).status_code == 200
    return cid, card["id"]

def test_off_by_default_nothing_shows(client, admin, riya):
    cid, card = setup(client, admin, riya, on=False)
    assert client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=riya, json={"settled": True}).status_code == 404
    assert "settled" not in client.get(f"/addons/b15/convs/{cid}/cards", headers=riya).json()[0]

def test_both_see_who_and_when_and_it_can_be_undone(client, admin, riya):
    from tests.conftest import login
    cid, card = setup(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    r = client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=u1, json={"settled": True}); assert r.status_code == 200
    seen = client.get(f"/addons/b15/convs/{cid}/cards", headers=riya).json()[0]["settled"]; assert seen["by"]["id"] == "u1" and seen["at"]
    assert client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=riya, json={"settled": False}).status_code == 200
    assert "settled" not in client.get(f"/addons/b15/convs/{cid}/cards", headers=u1).json()[0]

def test_the_mark_goes_with_the_share_and_the_person(client, admin, riya):
    cid, card = setup(client, admin, riya)
    client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=riya, json={"settled": True})
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=B.NS_SETTLED).count() == 1; B.erase_settled(db, "usr_riya"); db.commit(); assert db.query(M.KV).filter_by(ns=B.NS_SETTLED).count() == 0
    client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=riya, json={"settled": True})
    assert client.delete(f"/addons/b15/convs/{cid}/cards/{card}", headers=riya).status_code == 200
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=B.NS_SETTLED).count() == 0

def test_someone_outside_the_chat_cannot_mark(client, admin, riya):
    from tests.conftest import login
    cid, card = setup(client, admin, riya); u2 = login(client, "u2@demo.vibeloop.app")
    assert client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=u2, json={"settled": True}).status_code in (403, 404)

def test_no_name_across_a_block(client, admin, riya):
    from tests.conftest import login
    cid, card = setup(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    client.post(f"/addons/b15/convs/{cid}/cards/{card}/settled", headers=u1, json={"settled": True})
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); db.commit()
    seen = client.get(f"/addons/b15/convs/{cid}/cards", headers=riya).json()[0]["settled"]; assert seen["by"] is None and seen["at"]
