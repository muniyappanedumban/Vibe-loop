"""The owner's own apps when things go wrong, against the stand-in server of test_own_apps: two taps at the same moment, an answer lost half way, switched off in the middle, and every admin line by place, plan, store and person."""
import threading, time
import httpx, pytest
from app import own_apps as OA, shop_own_apps as DESK
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_lock
from tests.test_onetap_partner import partner      # noqa: F401
from tests.test_own_apps import APP, job, join, own, say, store_jobs      # noqa: F401
from tests.test_shop_orders import ok, shop, x_add      # noqa: F401

REAL_MAY = OA.may      # the fixture says yes to everything; here the admin's own lines decide

def lines(**at):
    """The admin's lines: {place: {line: on}}. Saved as the desk saves them."""
    with SessionLocal() as db: kv_lock(db, DESK.NS, DESK.KEY).value = {APP: {"at": at}}; db.commit()

@pytest.fixture
def joined(own):      # noqa: F811
    ok(join(own, own.seller, **{"as": "store", "storeId": own.sid})); return own

def at_once(*calls):
    out, gate = [None] * len(calls), threading.Barrier(len(calls))
    def run(i, f): gate.wait(); out[i] = f()
    ts = [threading.Thread(target=run, args=(i, f)) for i, f in enumerate(calls)]; [t.start() for t in ts]; [t.join(60) for t in ts]; return out

def go(x, j, step, h=None): return x.c.post(f"/own-jobs/{j['id']}/{step}", headers=h or x.seller, json={})
def one(x, ref): return next(j for j in store_jobs(x) if j["number"] == ref)
def left(x, pid): return next(i for i in ok(x.c.get(f"/shop/stores/{x.sid}/stock", headers=x.seller))["items"] if i["productId"] == pid)["free"]

def test_many_taps_at_the_same_moment_accept_once(joined):
    x = joined; p = x_add(x, "Vada", 1000, stock=5, sku="V1"); ok(say(x, **job("T1", lines=[{"name": "Vada", "qty": 2, "sku": "V1"}]))); j = one(x, "T1")
    r = at_once(*[lambda: go(x, j, "accept")] * 5); assert {a.status_code for a in r} == {200}, [a.text for a in r]
    assert left(x, p) == 3 and x.d.jobs["T1"]["version"] == 2 and one(x, "T1")["state"] == "accepted"      # one yes there, the shelf counted once

def test_accepted_there_and_here_at_the_same_moment(joined):
    """The other app gives it away while our question is on its way: exactly one place has it, whichever message is first."""
    x = joined; p = x_add(x, "Vada", 1000, stock=5, sku="V1"); ln = [{"name": "Vada", "qty": 2, "sku": "V1"}]
    for n in range(6):
        ref = f"R{n}"; ok(say(x, **job(ref, lines=ln))); j = one(x, ref); x.d.jobs[ref] = {"by": APP, "version": 2}
        a, b = at_once(lambda: go(x, j, "accept"), lambda: say(x, **job(ref, "elsewhere", 2, lines=ln))); assert b.status_code == 200 and a.status_code == 409, (a.text, b.text)  # noqa: B023
        assert ref not in [i["number"] for i in store_jobs(x)] and ref in [i["number"] for i in store_jobs(x, over=True)]
    assert left(x, p) == 5

def test_the_answer_is_lost_half_way(joined, monkeypatch):
    """It said yes, but the line broke before we heard it. Nothing is told as done, and the same tap or its own message puts it right."""
    x = joined; p = x_add(x, "Vada", 1000, stock=5, sku="V1"); ln = [{"name": "Vada", "qty": 2, "sku": "V1"}]
    real, lost = OA.K._transport.handler, []
    def cut(r):
        a = real(r)
        if "/jobs/" in r.url.path and lost: raise httpx.ReadTimeout("gone", request=r)
        return a
    monkeypatch.setattr(OA.K, "_transport", httpx.MockTransport(cut)); OA.K._CLIENTS.clear()
    for ref, by_message in (("L1", False), ("L2", True)):
        ok(say(x, **job(ref, lines=ln))); j = one(x, ref); n = left(x, p); lost.append(1); assert go(x, j, "accept").status_code == 502 and one(x, ref)["state"] == "asking" and left(x, p) == n
        assert go(x, j, "refuse").status_code == 409; lost.clear()      # no second, different answer while one is open
        ok(say(x, **job(ref, "accepted", 2, lines=ln)) if by_message else go(x, j, "accept")); assert one(x, ref)["state"] == "accepted" and left(x, p) == n - 2 and x.d.jobs[ref]["version"] == 2

def test_switched_off_in_the_middle(joined, monkeypatch):
    """OFF stops what is new. What the store said yes to can be finished, and the person can always leave."""
    x = joined; ok(say(x, **job("M1"))); ok(say(x, **job("M2"))); a, b = one(x, "M1"), one(x, "M2"); ok(go(x, a, "accept"))
    monkeypatch.setitem(BASE["features"], OA.SWITCH, False)
    assert [j["number"] for j in store_jobs(x)] == ["M1"] and go(x, b, "accept").status_code == 404 and x.c.get("/own-apps", headers=x.seller).status_code == 404
    ok(say(x, **job("M3"))); assert "M3" not in [j["number"] for j in store_jobs(x)]; ok(go(x, a, "ready")); ok(go(x, a, "done")); ok(x.c.delete(f"/own-apps/{APP}/join", headers=x.seller)); assert store_jobs(x, over=True) == []
    monkeypatch.setitem(BASE["features"], OA.SWITCH, True); assert ok(x.c.get("/own-apps", headers=x.seller))["items"][0]["joined"] == "no"

def test_admin_lines_by_place_store_and_person(joined, monkeypatch):
    x = joined; monkeypatch.setattr(OA, "may", REAL_MAY); sid, n = f"store:{x.sid}", iter(range(99))
    with SessionLocal() as db:
        from app import models as M, models_shop as S
        s = db.get(S.ShopStore, x.sid); state, owner = s.state_code or "TN", s.owner_id; s.state_code = state; db.commit(); assert db.get(M.User, owner)
    on, off = {"shown": True, "opens": True, "stores": True}, {"stores": False}
    def new() -> bool: ref = f"P{next(n)}"; ok(say(x, **job(ref))); return ref in [j["number"] for j in store_jobs(x)]
    for at, want in (({}, False), ({"IN": on}, True), ({"IN": {**on, "shown": False}}, False), ({"IN": on, state: off}, False), ({state: on}, True), ({"ZZ": on}, False), ({"IN": on, state: off, sid: {"stores": True}}, True),
                     ({"IN": on, sid: off}, False), ({"IN": on, f"user:{owner}": off}, False), ({"IN": on, "user:somebody": off}, True)):
        lines(**at); assert new() is want, at
    lines(IN=on); ok(say(x, **job("Q"))); j = one(x, "Q"); lines(IN=on, **{state: off}); assert go(x, j, "accept").status_code == 404 and "Q" not in [i["number"] for i in store_jobs(x)]
    lines(IN=on); ok(go(x, j, "accept")); lines(IN={"shown": False}); ok(go(x, j, "ready"))      # begun before: can be finished
    lines(IN=on); parcel = job("PP", kind="parcel"); ok(say(x, **parcel)); assert "PP" not in [i["number"] for i in store_jobs(x)]      # parcels have a line of their own
    lines(); assert APP not in [a["id"] for a in ok(x.c.get("/own-apps", headers=x.buyer))["items"]]
    lines(IN={"shown": True}); a = next(a for a in ok(x.c.get("/own-apps", headers=x.buyer))["items"] if a["id"] == APP); assert a["link"] is None and not a["canJoin"] and x.c.post(f"/own-apps/{APP}/join", headers=x.buyer, json={}).status_code == 404

def test_two_people_join_one_account_at_the_same_moment(own, monkeypatch):      # noqa: F811
    x = own; st = []
    for h in (x.buyer, x.other): ok(x.c.post(f"/own-apps/{APP}/join", headers=h, json={})); st.append(x.d.state)
    real = OA.K._transport.handler
    def slow(r):
        if r.url.path.endswith("/join/token"): time.sleep(.3); return httpx.Response(200, json={"token": "tok-" + "x" * 20, "person": "person-77"})
        return real(r)
    monkeypatch.setattr(OA.K, "_transport", httpx.MockTransport(slow)); OA.K._CLIENTS.clear()
    r = at_once(*[lambda h=h, s=s: x.c.post(f"/own-apps/{APP}/joined", headers=h, json={"state": s, "code": "code-12345"}) for h, s in zip((x.buyer, x.other), st)])
    assert sorted(a.status_code for a in r) == [200, 409], [a.text for a in r]
    assert sorted(ok(x.c.get("/own-apps", headers=h))["items"][0]["joined"] for h in (x.buyer, x.other)) == ["no", "yes"]      # nobody is left hanging on "waiting"

def test_a_message_twice_at_the_same_moment_counts_once(joined):
    x = joined; ok(say(x, **job("D0"))); r = at_once(*[lambda: say(x, 777, **job("D1"))] * 4); assert {a.status_code for a in r} == {200} and sum(1 for a in r if a.json().get("again")) == 3
    r = at_once(*[lambda i=i: say(x, **job("D2", "new", 1)) for i in range(4)]); assert {a.status_code for a in r} == {200}, [a.text for a in r]
    assert sorted(j["number"] for j in store_jobs(x)) == ["D0", "D1", "D2"]
