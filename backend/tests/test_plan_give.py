"""A paid plan goes to another person: both say yes, no money moves (planTransfer, OFF)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_subs_lifecycle import buy, fake_provider, get, setup, shift      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
@pytest.fixture()
def arjun(client): return login(client, "u4@demo.vibeloop.app")
G = "/me/subscription/give"

def sub(c, h): return c.get("/me/subscription", headers=h).json()["subscription"]

def test_off_and_what_cannot_go(client, admin, riya, arjun):
    setup(client, admin); sid = buy()
    assert client.get(G, headers=riya).json()["on"] is False and client.post(G, json={"userId": "u4"}, headers=riya).status_code == 404
    set_features(client, admin, planTransfer=True)
    assert client.get(G, headers=riya).json() == {"on": True, "canGive": True, "why": None, "offered": None, "got": None}
    assert client.post(G, json={"userId": "usr_riya"}, headers=riya).status_code == 400 and client.post(G, json={"userId": "usr_nobody"}, headers=riya).status_code == 404
    client.post("/me/subscription/cancel", headers=riya); assert client.post(G, json={"userId": "u4"}, headers=riya).status_code == 409
    client.post("/me/subscription/resume", headers=riya); shift(sid, order_id="trial:plan_backstage"); assert "paid plan" in client.post(G, json={"userId": "u4"}, headers=riya).json()["detail"]
    db = SessionLocal(); a = db.get(M.User, "u4"); a.profile = {**(a.profile or {}), "birthDate": None}; o = db.query(M.Order).filter_by(user_id="usr_riya", kind="subscription").first().id; db.commit(); db.close(); shift(sid, order_id=o)
    assert client.post(G, json={"userId": "u4"}, headers=riya).json()["detail"] == "This person can't take over a plan"      # why is not said

def test_offer_no_yes_and_after(client, admin, riya, arjun):
    setup(client, admin); set_features(client, admin, planTransfer=True); sid = buy(); until = get(sid)[1]; db = SessionLocal(); orders = db.query(M.Order).count()
    db.merge(M.KV(ns="autorenew", key=sid, value={"owner": "usr_riya", "payId": "x", "most": 1})); db.commit(); db.close()
    assert client.post(G, json={"userId": "u4"}, headers=riya).json()["offered"]["handle"] and client.post(G, json={"userId": "u4"}, headers=riya).status_code == 409
    got = client.get(G, headers=arjun).json()["got"]; assert got["id"] == sid and got["until"] == until
    assert client.post(G + "/answer", json={"id": sid, "yes": True}, headers=riya).status_code == 404      # only the person asked
    assert client.post(G + "/answer", json={"id": sid, "yes": False}, headers=arjun).json()["got"] is None and sub(client, riya)["id"] == sid
    client.post(G, json={"userId": "u4"}, headers=riya); assert client.delete(G, headers=riya).json()["offered"] is None and client.post(G + "/answer", json={"id": sid, "yes": True}, headers=arjun).status_code == 404
    client.post(G, json={"userId": "u4"}, headers=riya); mine = buy(user="u4"); assert "a plan already" in client.post(G + "/answer", json={"id": sid, "yes": True}, headers=arjun).json()["detail"]
    shift(mine, status="expired"); assert client.post(G + "/answer", json={"id": sid, "yes": True}, headers=arjun).status_code == 200
    assert sub(client, riya) is None and sub(client, arjun)["id"] == sid and get(sid)[1] == until      # the same paid days
    assert [h["kind"] for h in client.get("/me/subscription", headers=arjun).json()["history"]] == ["given"]
    db = SessionLocal(); assert db.query(M.Order).count() == orders + 1 and not db.get(M.KV, ("autorenew", sid)); db.close()      # +1: the plan of their own above
    assert "once" in client.get(G, headers=arjun).json()["why"]      # not passed on again in the same paid time

def test_offer_ends_by_itself_and_with_the_account(client, admin, riya, arjun):
    from app.plan_give import NS, erase
    setup(client, admin); set_features(client, admin, planTransfer=True); sid = buy(); client.post(G, json={"userId": "u4"}, headers=riya)
    db = SessionLocal(); r = db.get(M.KV, (NS, sid)); r.value = {**r.value, "until": M.now_ms() - 1}; db.commit()
    assert client.get(G, headers=arjun).json()["got"] is None and client.post(G + "/answer", json={"id": sid, "yes": True}, headers=arjun).status_code == 404
    erase(db, "u4"); db.commit(); assert not db.query(M.KV).filter_by(ns=NS).count(); db.close()

def test_money_back_ends_a_plan_that_was_handed_over(client, admin, riya, arjun):
    from app.plan_now import money_back
    setup(client, admin); set_features(client, admin, planTransfer=True); sid = buy(); client.post(G, json={"userId": "u4"}, headers=riya); assert client.post(G + "/answer", json={"id": sid, "yes": True}, headers=arjun).status_code == 200
    db = SessionLocal(); s = db.get(M.Subscription, sid); first = s.order_id
    o = M.Order(id=M.nid("ord"), user_id="usr_riya", kind="subscription", ref_id=s.plan_id, amount=100, provider="razorpay", test_mode=True, status="paid", note=f"change:{sid}:{s.plan_id}:{first}:100"); db.add(o); db.flush(); s.order_id = o.id; db.commit()
    money_back(db, db.get(M.Order, first), "system"); db.commit(); db.close(); assert get(sid)[0] == "cancelled"
