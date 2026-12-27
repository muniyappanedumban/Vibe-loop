"""A revenue share: what the creator saves and what the collaborator answers never undo each other, and a yes is for the share that was shown."""
import threading
import pytest
from app import models as M, routes_creator_money as C
from app.db import SessionLocal
from tests.conftest import login
from tests.turns import blocked

PID = "prd_split"
@pytest.fixture()
def shop(client, admin, riya):
    assert client.put("/admin/money/settings", json={"money": True}, headers=admin).status_code == 200
    assert client.put("/admin/config/base", headers=admin, json={"features": {"money": True, "creatorSales": True}}).status_code == 200
    with SessionLocal() as db: db.merge(M.Product(id=PID, creator_id="usr_riya", title="Zine", price=5000)); db.commit()
    yield login(client, "u1@demo.vibeloop.app")
def put(client, riya, *parts): return client.put(f"/me/store/products/{PID}/split", json=[{"userId": u, "bps": b} for u, b in parts], headers=riya)
def answer(client, h, a="accept", **j): return client.post(f"/store/products/{PID}/split/{a}", headers=h, **({"json": j} if j else {}))
def parts():
    with SessionLocal() as db: r = db.get(M.KV, (C.NS, f"split:usr_riya:{PID}")); return {x["userId"]: (x["bps"], x["accepted"]) for x in r.value}
def meanwhile(f, g):
    """f runs in a transaction that isn't committed yet; g (a request) must wait for it, and then go on with what it left."""
    out = []
    with SessionLocal() as db:
        f(db); db.flush(); t = threading.Thread(target=lambda: out.append(g())); t.start(); waited = blocked(t); db.commit()
    t.join(20); assert waited and len(out) == 1; return out[0]

def test_an_accept_beside_a_save_is_kept(client, riya, shop):
    put(client, riya, ("u1", 2000))
    def accepts(db): r = db.get(M.KV, (C.NS, f"split:usr_riya:{PID}"), with_for_update=True); r.value = [{**x, "accepted": True} for x in r.value]
    assert meanwhile(accepts, lambda: put(client, riya, ("u1", 2000), ("u2", 1000))).status_code == 200 and parts() == {"u1": (2000, True), "u2": (1000, False)}
def test_an_accept_beside_a_changed_share_is_not_a_yes_to_it(client, riya, shop):
    put(client, riya, ("u1", 4000))
    def changes(db): r = db.get(M.KV, (C.NS, f"split:usr_riya:{PID}"), with_for_update=True); r.value = [{"userId": "u1", "bps": 500, "accepted": False}]
    assert meanwhile(changes, lambda: answer(client, shop, bps=4000)).status_code == 409 and parts() == {"u1": (500, False)}
def test_two_first_saves_take_turns(client, riya, shop):
    r = meanwhile(lambda db: C.lock_split(db, f"split:usr_riya:{PID}"), lambda: put(client, riya, ("u1", 700))); assert r.status_code == 200 and parts() == {"u1": (700, False)}
@pytest.mark.parametrize("bps,code,yes", [(2000, 200, True), (2001, 409, False), (None, 422, False), (0, 422, False)])
def test_a_yes_is_for_the_share_that_was_shown(client, riya, shop, bps, code, yes):
    put(client, riya, ("u1", 2000)); assert answer(client, shop, **({} if bps is None else {"bps": bps})).status_code == code and parts() == {"u1": (2000, yes)}
def test_a_no_is_always_possible(client, riya, shop): put(client, riya, ("u1", 2000)); assert answer(client, shop, "decline").status_code == 200 and parts() == {}
def test_saving_again_keeps_the_yes_only_for_the_same_share(client, riya, shop):
    put(client, riya, ("u1", 2000)); answer(client, shop, bps=2000); put(client, riya, ("u1", 2000)); assert parts() == {"u1": (2000, True)}
    put(client, riya, ("u1", 1500)); assert parts() == {"u1": (1500, False)}
