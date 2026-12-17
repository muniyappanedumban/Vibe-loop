"""Warnings, money taken off and blocking: two people, time to answer, "my side"."""
import pytest
from sqlalchemy import delete, select
from app import models as M, models_shop as S, shop_cases as K
from app.db import SessionLocal
from app.kvutil import kv_put
from app.config_resolver import BASE
from tests.conftest import login

R = "checked for the test"
def on(mp):
    from app import config
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); mp.setitem(BASE["features"], "shop", True)

def staff(n):
    """People of the staff."""
    with SessionLocal() as db:
        out = []
        for i in range(n):
            x = db.scalar(select(M.User).where(M.User.handle == f"@shopstaff{i}")) or M.User(handle=f"@shopstaff{i}", name="Staff", role="owner", email=f"shopstaff{i}@test.local", password_hash="x"); db.add(x); db.flush(); out.append(x.id)
        db.commit(); return out

@pytest.fixture
def shop(client, riya, monkeypatch):
    """Riya's open store with one live product."""
    on(monkeypatch); me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        s = S.ShopStore(owner_id=me, name="Test Woodline corner", state="open", kind="home", state_code="TN"); p = M.Product(creator_id=me, title="Study chair", price=340000, kind="goods"); db.add_all([s, p]); db.flush()
        db.add(S.ShopItem(product_id=p.id, store_id=s.id, state="live", reason="")); db.commit(); sid, pid = s.id, p.id
    yield sid, pid, me
    with SessionLocal() as db:
        for q in (delete(S.ShopCase).where(S.ShopCase.person_id == me), delete(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == me), delete(M.KV).where(M.KV.ns == "shop", M.KV.key == "mistakes"), delete(S.ShopItem).where(S.ShopItem.product_id == pid), delete(M.Product).where(M.Product.id == pid), delete(S.ShopStore).where(S.ShopStore.id == sid)): db.execute(q)
        db.commit()

def test_warnings_money_and_two_people(client, riya, shop, monkeypatch):
    sid, pid, me = shop; a, b, c = staff(3)
    with SessionLocal() as db:
        get = lambda i: db.get(M.User, i)      # noqa: E731
        def refused(f):
            with pytest.raises(Exception) as x: f()
            db.rollback(); return x.value.status_code
        w = [K.open_case(db, get(a), "store", sid, "warning", m, "It was not sent") for m in ("not_sent", "wrong_goods")]; db.commit(); wid = [x.id for x in w]
        assert K.warnings(db, me, "store", sid) == [] and refused(lambda: K.open_case(db, get(a), "store", sid, "block", "not_sent", "again and again")) == 409      # not answered yet: they don't count
    assert client.post(f"/shop/cases/{wid[0]}/ok", headers=riya).json()["canAccept"] is False
    with monkeypatch.context() as mp:      # "my side" stays open while the shop is off
        mp.setitem(BASE["features"], "shop", False); r = client.post(f"/shop/cases/{wid[1]}/answer", json={"text": "The label was wrong"}, headers=riya); assert r.status_code == 200 and r.json()["state"] == "answered" and a not in r.text
    with SessionLocal() as db:
        get = lambda i: db.get(M.User, i)      # noqa: E731
        def refused(f):
            with pytest.raises(Exception) as x: f()
            db.rollback(); return x.value.status_code
        assert len(K.warnings(db, me, "store", sid)) == 1 and refused(lambda: K.decide(db, get(a), db.get(S.ShopCase, wid[1]), True, R)) == 403
        K.decide(db, get(b), db.get(S.ShopCase, wid[1]), True, R); db.commit(); assert len(K.warnings(db, me, "store", sid)) == 2
        ask = lambda n: K.open_case(db, get(a), "store", sid, "money", "not_sent", "Third time", order="sop_x", amount=n)      # noqa: E731
        monkeypatch.setattr(K, "proof_of", lambda *a: ["/media/proof.jpg"]); assert refused(lambda: ask(5000)) == 409      # no amount set by the admin
        kv_put(db, "shop", "mistakes", {"most": {"not_sent": 5000}}); db.commit(); assert refused(lambda: ask(5001)) == 409
        m = ask(5000); db.commit(); mid = m.id; assert refused(lambda: K.decide(db, get(b), db.get(S.ShopCase, mid), True, R)) == 409      # seven days to answer
        x = db.get(S.ShopCase, mid); x.answer_by = 5; x.at -= 8 * K.DAY; db.commit(); assert refused(lambda: K.decide(db, get(a), db.get(S.ShopCase, mid), True, R)) == 403
        K.decide(db, get(b), db.get(S.ShopCase, mid), True, R); db.commit(); sums = lambda: [(v.kind, v.amount) for v in db.scalars(select(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == me).order_by(S.ShopWalletLine.at))]; assert sums() == [("penalty", -5000)]      # noqa: E731
    assert client.post(f"/shop/cases/{mid}/answer", json={"text": "I have the post receipt"}, headers=riya).json()["state"] == "answered"
    with SessionLocal() as db:
        with pytest.raises(Exception) as x: K.decide(db, db.get(M.User, b), db.get(S.ShopCase, mid), False, R)
        assert x.value.status_code == 403; db.rollback(); K.decide(db, db.get(M.User, c), db.get(S.ShopCase, mid), False, R); db.commit(); assert sorted(v.amount for v in db.scalars(select(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == me))) == [-5000, 5000]
    assert client.post(f"/shop/cases/{mid}/answer", json={"text": "once more please"}, headers=riya).status_code == 409

def two_warnings(db, K, a, about, rid, *mistakes, order=""):
    """Two warnings the person agreed to."""
    for m in mistakes: K._step(K.open_case(db, db.get(M.User, a), about, rid, "warning", m, "It happened", order=order), "ok", rid)
    db.commit()

def refuses(db, code, f):
    with pytest.raises(Exception) as x: f()
    db.rollback(); assert x.value.status_code == code, x.value

@pytest.fixture
def dev(client):
    """Somebody who buys."""
    with SessionLocal() as db: w = db.scalar(select(M.User).where(M.User.handle == "@shopbuyer1")) or M.User(handle="@shopbuyer1", name="Buyer", email="shopbuyer1@test.local", profile={"birthDate": "1995-01-01"}, password_hash=db.get(M.User, "usr_riya").password_hash); w.profile = {**(w.profile or {}), "birthDate": "1995-01-01"}; db.add(w); db.commit()
    return login(client, "shopbuyer1@test.local")

@pytest.fixture
def order(client, riya, dev, shop, monkeypatch):
    """A delivered order of another person in Riya's store, one photo, one complaint, brought by a delivery person."""
    from app.models_shop_drivers import ShopDriver, ShopJob
    import io; from PIL import Image
    def photo(h, c): b = io.BytesIO(); Image.new("RGB", (60, 60), c).save(b, "JPEG"); r = client.post("/media", files={"file": ("p.jpg", b.getvalue(), "image/jpeg")}, headers=h); assert r.status_code == 200, r.text; return r.json()["url"]
    sid, pid, me = shop; buyer, driver = client.get("/me", headers=dev).json()["id"], staff(4)[3]; went = []
    from app import shop_drivers as SD; real = SD.stop_work; monkeypatch.setattr(SD, "stop_work", lambda db, d: (went.append(d.user_id), real(db, d)))
    pa, pb = photo(riya, "red"), photo(dev, "blue")
    with SessionLocal() as db:
        o = S.ShopOrder(number=f"LV-{M.nid('t')[-8:]}", buyer_id=buyer, key=M.nid("k"), way="loopvib", total=100, pay_way="cash", pay_state="none"); db.add(o); db.flush()
        p = S.ShopOrderPart(order_id=o.id, store_id=sid, seller_id=me, state="delivered", service="quick", total=100, state_at=1); db.add(p); db.flush()
        b = S.ShopProblem(part_id=p.id, buyer_id=buyer, what="damaged", text="It leaks", media=[pb], want="money"); from app import shop_base as B; B.private_files(db, db.get(M.User, me), [pa], 6, p.id); B.private_files(db, db.get(M.User, buyer), [pb], 6, p.id)
        db.add_all([b, S.ShopProof(part_id=p.id, by_id=me, step="packed", media_url=pa), ShopJob(order_ref=p.id, work="stores", store_id=sid, buyer_id=buyer, driver_id=driver, state="delivered"), ShopDriver(user_id=driver, state="open", state_code="TN", works=["stores"], allowed=["stores"])])
        db.commit(); ids = (o.id, p.id, b.id)
    yield {"buyer": buyer, "driver": driver, "part": ids[1], "claim": ids[2], "went": went, "pa": pa, "pb": pb}
    with SessionLocal() as db:
        for q in (delete(S.ShopCase).where(S.ShopCase.person_id.in_((buyer, driver))), delete(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == driver), delete(ShopJob).where(ShopJob.order_ref == ids[1]), delete(S.ShopProblem).where(S.ShopProblem.part_id == ids[1]),
                  delete(S.ShopProof).where(S.ShopProof.part_id == ids[1]), delete(S.ShopOrderPart).where(S.ShopOrderPart.id == ids[1]), delete(S.ShopOrder).where(S.ShopOrder.id == ids[0]), delete(ShopDriver).where(ShopDriver.user_id == driver)): db.execute(q)
        db.commit()

def test_a_store_is_stopped_only_after_two_warnings_and_seven_days(client, riya, admin, shop, order):
    sid, pid, me = shop; a, b, c = staff(3)
    with SessionLocal() as db:
        who = lambda i: db.get(M.User, i)      # noqa: E731
        refuses(db, 409, lambda: K.open_case(db, who(a), "store", sid, "block", "fraud", "False papers", order=order["part"]))      # serious, with proof, and still two warnings come first
        two_warnings(db, K, a, "store", sid, "fraud", "wrong_goods"); refuses(db, 409, lambda: K.open_case(db, who(a), "store", sid, "block", "fraud", "False papers"))      # no proof at all
        x = K.open_case(db, who(a), "store", sid, "block", "fraud", "False papers", order=order["part"]); db.commit(); cid = x.id; assert x.proof == [order["pa"]] and not K.stopped(db, "store", sid)
        refuses(db, 409, lambda: K.decide(db, who(b), db.get(S.ShopCase, cid), True, R)); assert db.get(S.ShopStore, sid).state == "open"      # the person has time to answer
        db.get(S.ShopCase, cid).answer_by = 5; db.commit(); refuses(db, 403, lambda: K.decide(db, who(a), db.get(S.ShopCase, cid), True, R))      # who asked never decides
        K.decide(db, who(b), db.get(S.ShopCase, cid), True, R); db.commit(); assert db.get(S.ShopStore, sid).state == "blocked" and K.stopped(db, "store", sid) and db.get(S.ShopOrderPart, order["part"]).state == "delivered"
    assert client.post(f"/shop/cases/{cid}/answer", json={"text": "The papers are real"}, headers=riya).status_code == 200 and client.get("/shop/cases/" + cid, headers=admin).status_code == 404
    r = client.post(f"/admin/shop/desks/sellers/{sid}", json={"action": "free", "reason": R}, headers=admin); assert r.status_code == 409 and "Two people" in r.text      # one person can't undo it, also not while the objection waits
    pic = client.get(f"/shop/cases/{cid}", headers=riya).json()["proof"][0]; assert client.get(pic).status_code == 200 and client.get(order["pa"]).status_code in (401, 403, 404)      # the proof opens for the person, not for everybody
    assert client.get(client.get(f"/admin/shop/desks/warnings/{cid}", headers=admin).json()["pictures"][0]).status_code == 200
    with SessionLocal() as db:
        refuses(db, 403, lambda: K.decide(db, db.get(M.User, b), db.get(S.ShopCase, cid), False, R))      # somebody who did neither reads the objection
        K.decide(db, db.get(M.User, c), db.get(S.ShopCase, cid), False, R); db.commit(); assert db.get(S.ShopStore, sid).state == "open" and not K.stopped(db, "store", sid)
        h = K.open_case(db, db.get(M.User, a), "product", pid, "hide", "banned", "Not allowed here"); db.commit(); assert db.get(S.ShopItem, pid).state == "blocked" and db.get(M.Product, pid).active is False      # the store can't bring it back itself
        K._step(h, "ok", me); K.decide(db, db.get(M.User, b), h, True, R); db.commit(); assert db.get(S.ShopItem, pid).state == "blocked"

def test_a_delivery_person_with_real_proof(client, shop, order):
    from app.models_shop_drivers import ShopDriver
    d = order["driver"]; a, b, c = staff(3)
    with SessionLocal() as db:
        who = lambda i: db.get(M.User, i)      # noqa: E731
        assert K.proof_of(db, order["part"], d) == [order["pa"]] and K.proof_of(db, order["claim"], d) == [order["pb"], order["pa"]]; refuses(db, 400, lambda: K.proof_of(db, order["part"], a))      # not their order
        two_warnings(db, K, a, "driver", d, "damage", "left_job"); kv_put(db, "shop", "mistakes", {"most": {"damage": 6000}}); db.commit()
        m = K.open_case(db, who(a), "driver", d, "money", "damage", "Bag was wet", order=order["part"], amount=6000); K._step(m, "ok", d); db.commit(); K.decide(db, who(b), m, True, R); db.commit()
        w = list(db.scalars(select(S.ShopWalletLine).where(S.ShopWalletLine.owner_id == d))); assert [(x.side, x.kind, x.amount) for x in w] == [("driver", "penalty", -6000)]
        refuses(db, 409, lambda: K.decide(db, who(c), db.get(S.ShopCase, m.id), True, R))      # never taken twice
        x = K.open_case(db, who(a), "driver", d, "block", "damage", "Again", order=order["part"]); K._step(x, "ok", d); db.commit(); K.decide(db, who(b), x, True, R); db.commit()
        assert db.get(ShopDriver, d).state == "blocked" and order["went"] == [d] and db.scalar(select(S.ShopWalletLine.amount).where(S.ShopWalletLine.owner_id == d)) == -6000      # nothing else is taken

def test_a_buyer_and_a_complaint_that_was_right(client, dev, shop, order):
    a, b, c = staff(3); u, claim = order["buyer"], order["claim"]
    with SessionLocal() as db:
        who = lambda i: db.get(M.User, i)      # noqa: E731
        ask = lambda kind, m="false_claim", ref=claim: K.open_case(db, who(a), "buyer", u, kind, m, "The photo is of another order", order=ref)      # noqa: E731
        refuses(db, 409, lambda: ask("warning")); refuses(db, 400, lambda: ask("warning", ref="")); refuses(db, 400, lambda: ask("money", "other", "")); refuses(db, 400, lambda: ask("warning", "damage", ""))      # not settled; no complaint named; no money off a buyer; a driver's mistake
        db.get(S.ShopProblem, claim).state = "refused"; db.commit(); two_warnings(db, K, a, "buyer", u, "false_claim", "same_photo", order=claim); assert len(K.warnings(db, u, "buyer", u)) == 2 and K.may_buy(db, u)
        x = ask("block"); K._step(x, "ok", u); db.commit(); K.decide(db, who(b), x, True, R); db.commit(); assert not K.may_buy(db, u) and db.get(M.User, u).suspended is not True      # the shop only, never the account
        assert client.post("/shop/checkout", json={"payWay": "cash"}, headers=dev).status_code == 403
        assert client.post(f"/shop/cases/{x.id}/answer", json={"text": "That was my own photo"}, headers=dev).status_code == 200; db.expire_all(); assert not K.may_buy(db, u)      # an objection doesn't open it, the answer does
        db.get(S.ShopProblem, claim).state = "money_back"; db.commit(); assert K.may_buy(db, u) and K.warnings(db, u, "buyer", u) == []      # it was right after all: the buyer can buy again by itself
    assert client.get("/shop/cases", headers=dev).json()["items"][0]["name"].startswith("@")

def test_a_machine_only_points_out(client, dev, admin, shop, order):
    d = "/admin/shop/desks/warnings"; u = order["buyer"]
    with SessionLocal() as db:
        db.get(S.ShopProblem, order["claim"]).state = "refused"; n = [K.point_out(db, "buyer", u, "same_photo", "Two photos look alike", order=order["claim"]) for _ in range(2)]; assert n[0].id == n[1].id and K.point_out(db, "buyer", u, "damage", "x") is None; db.commit(); nid = n[0].id
        assert K.warnings(db, u, "buyer", u) == [] and K.may_buy(db, u) and not db.scalar(select(M.Notice.id).where(M.Notice.user_id == u, M.Notice.route == "ShopCase"))
    assert client.get("/shop/cases", headers=dev).json()["items"] == [] and client.get(f"/shop/cases/{nid}", headers=dev).status_code == 404
    assert [r["id"] for r in client.get(d, params={"tab": "noted"}, headers=admin).json()["rows"]] == [nid] and client.get(d, headers=admin).json()["rows"] == []
    r = client.post(f"{d}/{nid}", json={"action": "warn", "reason": "I looked at both photos"}, headers=admin); assert r.status_code == 200, r.text
    assert client.get("/shop/cases", headers=dev).json()["items"][0]["state"] == "open" and client.post(f"{d}/{nid}", json={"action": "warn", "reason": "once more"}, headers=admin).status_code == 409

def test_the_driver_opens_the_proof_after_the_job(client, shop, order):
    from app import media_scope as MS
    with SessionLocal() as db:
        d, f = db.get(M.User, order["driver"]), db.get(M.MediaFile, MS._mid(order["pa"])); assert not MS.may_view(db, f, d.id)      # the job is over: the order's own photos are closed
        c = K.open_case(db, db.get(M.User, staff(1)[0]), "driver", d.id, "warning", "damage", "Bag was wet", order=order["part"]); db.commit(); assert MS.may_view(db, f, d.id) and not MS.may_view(db, f, "u3")
        assert c.proof == [order["pa"]]

def test_two_staff_at_the_same_moment(shop, order):
    from concurrent.futures import ThreadPoolExecutor
    d = order["driver"]; a, b, c = staff(3)
    with SessionLocal() as db:
        two_warnings(db, K, a, "driver", d, "damage", "left_job"); kv_put(db, "shop", "mistakes", {"most": {"damage": 6000}}); m = K.open_case(db, db.get(M.User, a), "driver", d, "money", "damage", "Wet", order=order["part"], amount=500); K._step(m, "ok", d); db.commit(); cid = m.id
    def go(i):
        with SessionLocal() as db:
            try: K.decide(db, db.get(M.User, i), db.get(S.ShopCase, cid, with_for_update=True, populate_existing=True), True, R); db.commit(); return 200
            except Exception as e: db.rollback(); return getattr(e, "status_code", str(e))
    with ThreadPoolExecutor(2) as x: assert sorted(x.map(go, (b, c))) == [200, 409]
    with SessionLocal() as db: assert list(db.scalars(select(S.ShopWalletLine.amount).where(S.ShopWalletLine.owner_id == d))) == [-500]

def test_a_place_sees_only_its_own(shop, order):
    from app import shop_admin as SA
    with SessionLocal() as db:
        a = db.get(M.User, staff(1)[0]); c = K.open_case(db, a, "store", shop[0], "warning", "not_sent", "It was not sent"); K.point_out(db, "buyer", order["buyer"], "other", "Something"); db.commit()
        seen = lambda tab, **w: [r["id"] for r in K._desk(db, a, SA.Ask(SA.Where(**w), tab=tab))["rows"]]      # noqa: E731
        assert seen("open", states=("TN",)) == [c.id] and seen("open", states=("KA",)) == [] and seen("noted", states=("TN",)) == [] and len(seen("noted")) == 1      # a buyer has no place: staff for all of India

def test_the_desk(client, riya, admin, shop):
    sid, _, _ = shop; d = "/admin/shop/desks/warnings"; assert client.get(d, headers=riya).status_code == 403
    assert f"store:{sid}" in [r["id"] for r in client.get(d, params={"q": "Test Woodline"}, headers=admin).json()["rows"]] and "money" in [x["key"] for x in client.get(f"{d}/store:{sid}", headers=admin).json()["actions"]]
    r = client.post(f"{d}/store:{sid}", json={"action": "warn", "reason": "It was not sent", "values": {"mistake": "not_sent"}}, headers=admin); assert r.status_code == 200, r.text
    one = client.get(f"{d}/{r.json()['id']}", headers=admin).json(); assert one["actions"] == [] and client.post(f"{d}/{r.json()['id']}", json={"action": "yes", "reason": R}, headers=admin).status_code == 409      # who opened it doesn't decide it
    assert [x["id"] for x in client.get(d, params={"tab": "open"}, headers=admin).json()["rows"]] == [r.json()["id"]] and client.get("/shop/cases", headers=riya).json()["items"][0]["number"] == 1
    assert all(s["value"] is None for s in client.get(d, headers=admin).json()["settings"] if s["kind"] == "paise")

def test_whose_photos_the_person_gets(shop, order):
    """A driver doesn't get the buyer's complaint photo, a store doesn't get the photo at the buyer's door; staff get all, only for their own places."""
    from app import media_scope as MS, shop_admin as SA
    sid, _, me = shop; a, b, _ = staff(3); door = "/media/door_test.jpg"
    with SessionLocal() as db:
        d = order["driver"]; who = lambda i: db.get(M.User, i)      # noqa: E731
        c = K.open_case(db, who(a), "driver", d, "warning", "damage", "Bag was wet", order=order["claim"]); db.commit(); o = K._out(db, c, True)
        assert c.proof == [order["pb"], order["pa"]] and len(o["proof"]) == 1 and o["more"] == 1 and K.shown(c) == [order["pa"]]
        f = db.get(M.MediaFile, MS._mid(order["pb"])); assert not MS.may_view(db, f, d) and MS.may_view(db, f, b) and MS.may_view(db, db.get(M.MediaFile, MS._mid(order["pa"])), d)
        db.add(S.ShopProof(part_id=order["part"], by_id=d, step="delivered", media_url=door)); db.flush()
        see = lambda p, about: K.own_view(db, order["claim"], p, about, [order["pb"], order["pa"], door])      # noqa: E731
        assert see(me, "store") == [order["pb"], order["pa"]] and see(d, "driver") == [order["pa"], door] and len(see(order["buyer"], "buyer")) == 3; db.rollback()

def test_staff_of_another_state_open_no_photos(shop, order, monkeypatch):
    from app import shop_admin as SA
    with SessionLocal() as db:
        a, b, _ = staff(3); c = K.open_case(db, db.get(M.User, a), "store", shop[0], "warning", "not_sent", "It was not sent", order=order["part"]); db.commit(); ref = f"staff:{c.id}"; assert len(ref) <= 40
        for w, yes in ((SA.Where(), True), (SA.Where(states=("TN",)), True), (SA.Where(states=("KA",)), False)):
            monkeypatch.setattr(SA, "where_of", lambda *_, w=w: w); assert K.may_see(db, db.get(M.User, b), c.id) is yes and K.may_see(db, db.get(M.User, b), ref) is yes
        assert K.may_see(db, db.get(M.User, shop[2]), c.id) and not K.may_see(db, db.get(M.User, shop[2]), ref)

def test_warnings_count_per_store_and_for_the_days_the_admin_sets(client, admin, shop, order):
    sid, pid, me = shop; a, b, _ = staff(3)
    with SessionLocal() as db:
        two_warnings(db, K, a, "store", sid, "fraud"); two_warnings(db, K, a, "product", pid, "banned")
        assert len(K.warnings(db, me, "store", sid)) == len(K.warnings(db, me, "product", pid)) == 2 and K.warnings(db, me, "store", "another_store") == []      # the owner's other store starts at none
        x = K.open_case(db, db.get(M.User, a), "store", sid, "block", "fraud", "False papers", order=order["part"]); x.answer_by = 5; old = K.warnings(db, me, "store", sid); db.commit()
        for w in old: w.at = M.now_ms() - 31 * K.DAY
        db.commit(); before = (r := db.get(M.KV, ("shop", "mistakes"))) and r.value; cid, first = x.id, old[0].id
    try:
        go = lambda n: client.put("/admin/shop/desks/warnings", json={"values": {"countDays": n}, "reason": R}, headers=admin).status_code      # noqa: E731
        assert go(5) == 400 and go(30) == 200
        with SessionLocal() as db:
            assert K.warnings(db, me, "store", sid) == [] and len(K.behind(db, db.get(S.ShopCase, cid))) == 2      # what only got old while the request waited still holds
            db.get(S.ShopCase, first).state = "dropped"; db.commit(); refuses(db, 409, lambda: K.decide(db, db.get(M.User, b), db.get(S.ShopCase, cid), True, R))      # one was taken back: no stop any more
            assert db.get(S.ShopStore, sid).state == "open"
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "mistakes", before or {}); db.commit()

def test_one_mistake_in_one_order_counts_once(client, shop, order):
    d, part = order["driver"], order["part"]; a, b, c = staff(3)
    with SessionLocal() as db:
        ask = lambda kind, m, ref=part, **f: K.open_case(db, db.get(M.User, a), "driver", d, kind, m, "It happened", order=ref, **f)      # noqa: E731
        kv_put(db, "shop", "mistakes", {"most": {"damage": 6000, "left_job": 6000}}); two_warnings(db, K, a, "driver", d, "damage", order=part); w = K.warnings(db, d, "driver", d); assert len(w) == 1
        w[0].at -= 2 * K.DAY; db.commit(); refuses(db, 409, lambda: ask("warning", "damage"))      # a day later it is still the same mistake
        two_warnings(db, K, a, "driver", d, "damage"); refuses(db, 409, lambda: ask("money", "damage", amount=100))      # warned for it: not paid for as well
        m = ask("money", "left_job", amount=100); K._step(m, "ok", d); db.commit(); K.decide(db, db.get(M.User, b), m, True, R); db.commit(); mid = m.id; refuses(db, 409, lambda: ask("money", "left_job", amount=100))      # and never paid twice
        m = db.get(S.ShopCase, mid); K._step(m, "appeal", d); m.state = "answered"; db.commit(); refuses(db, 409, lambda: ask("money", "left_job", amount=100))      # also while the objection waits
        K.decide(db, db.get(M.User, c), db.get(S.ShopCase, mid), False, R); db.commit(); assert ask("money", "left_job", amount=100).state == "open"; db.rollback()      # taken back: it can be looked at again
