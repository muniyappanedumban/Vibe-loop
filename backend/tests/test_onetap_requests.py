"""One Tap requests: one flow for flights, hotels, grocery, gifts, parcel and deals. A request only: nothing is booked, paid or made up."""
import datetime as dt, json, time
import pytest
from app import erase_extra as E, export_kv as X, models as M, models_ads as A, onetap_requests as Q
from app.config_resolver import BASE
from app.crypto_store import decrypt
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
pytestmark = pytest.mark.usefixtures("dated")
SHOP, CK = "usr_riya", "k" * 20
DATE = lambda n: (dt.datetime.now(Q.IST).date() + dt.timedelta(days=n)).isoformat()      # noqa: E731
ASKS = {"flights": {"from": "Salem", "to": "Delhi", "date": DATE(5), "people": 2}, "hotels": {"town": "Ooty", "from": DATE(3), "to": DATE(5), "people": 2}, "grocery": {"items": "2 kg rice\n1 litre milk"},
        "gifts": {"occasion": "Birthday", "what": "A blue clay pot", "by": DATE(7)}, "parcel": {"from": "Fairlands", "to": "Hosur", "size": "small"}}


def turn(monkeypatch, *kinds, on=True):
    from app.cache import cache
    for k in ("oneTap", *(Q.KINDS[x] for x in kinds), *(["businessBuzz"] if "deals" in kinds else [])):
        for name in (k, f"glow.{k}"):
            if name in BASE["features"]: monkeypatch.setitem(BASE["features"], name, on)
    cache.clear()

@pytest.fixture()
def world(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); turn(monkeypatch, *Q.KINDS); u1 = login(client, "u1@demo.vibeloop.app")
    r = client.put("/me/onetap-shop", headers=riya, json={"kinds": list(Q.KINDS), "town": " Salem "}); assert r.status_code == 200, r.text
    return client, riya, u1

def ask(c, h, kind="grocery", key=CK, shop=SHOP, **f): return c.post("/onetap/requests", headers=h, json={"key": key, "kind": kind, "shop": shop, "fields": {**ASKS.get(kind, {}), **f}})
def answer(c, h, rid, state, **k): return c.post(f"/onetap/requests/{rid}/answer", headers=h, json={"state": state, **k})
def listed(c, h, side="mine"): return c.get(f"/onetap/requests?side={side}", headers=h).json()["items"]
def notices(uid, params=False):
    if params:
        with SessionLocal() as db: return [n.params for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == Q.NOTICE)]
    with SessionLocal() as db: return [(n.title, n.body, n.route) for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == Q.NOTICE).order_by(M.Notice.at)]


def test_off_by_default_and_everything_refuses(client, admin, riya):
    ads_on(client, admin); business(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    assert not any(BASE["features"][k] for k in Q.KINDS.values())
    assert client.get("/onetap/kinds", headers=u1).json()["kinds"] == []
    for r in (ask(client, u1), client.get("/onetap/shops?kind=grocery&town=Salem", headers=u1), client.get("/onetap/requests", headers=u1), client.get("/me/onetap-shop", headers=riya),
              client.put("/me/onetap-shop", headers=riya, json={"kinds": ["grocery"], "town": "Salem"}), answer(client, riya, f"u1:{SHOP}:{CK}", "seen")): assert r.status_code == 404
    with SessionLocal() as db: assert db.query(M.KV).filter(M.KV.ns.in_((Q.NS, Q.SHOP))).count() == 0


def test_one_kind_on_opens_that_kind_only(world, monkeypatch):
    c, shop, u1 = world; assert ask(c, u1).status_code == 200; turn(monkeypatch, "grocery", on=False); turn(monkeypatch, "hotels")
    assert "grocery" not in c.get("/onetap/kinds", headers=u1).json()["kinds"] and ask(c, u1, key="n" * 20).status_code == 404 and ask(c, u1, "hotels", key="h" * 20).status_code == 200
    assert [x["kind"] for x in listed(c, u1)] == ["hotels"] == [x["kind"] for x in listed(c, shop, "shop")] and answer(c, shop, f"u1:{SHOP}:{CK}", "seen").status_code == 404
    assert "grocery" not in c.get("/me/onetap-shop", headers=shop).json()["kinds"]
    c.put("/me/onetap-shop", headers=shop, json={"kinds": ["hotels"], "town": "Salem"}); turn(monkeypatch, "grocery")
    assert c.get("/me/onetap-shop", headers=shop).json()["kinds"] == ["hotels", "grocery"]      # staff's switch didn't undo the shop's own yes


def test_known_adults_only(world):
    c, shop, u1 = world
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "birthDate"}; db.commit()
    assert c.get("/onetap/kinds", headers=u1).json()["kinds"] == [] and ask(c, u1).status_code == 404


def test_search_shows_only_shops_that_chose_kind_and_town(world, admin):
    c, shop, u1 = world; find = lambda kind="grocery", town="salem.", h=u1: c.get("/onetap/shops", params={"kind": kind, "town": town}, headers=h).json()["items"]      # noqa: E731
    assert find() == [{"shop": SHOP, "name": "Chai Corner", "category": "food", "town": "Salem"}] and find(town="Erode") == [] and find(h=shop) == []
    c.put("/me/onetap-shop", headers=shop, json={"kinds": ["gifts"], "town": "Salem"}); assert find() == [] and len(find("gifts")) == 1 and ask(c, u1).status_code == 404
    hide = lambda on, why="Asked for money first": c.post(f"/admin/onetap/shops/{SHOP}/hide", headers=admin, json={"kind": "gifts", "hidden": on, "reason": why})      # noqa: E731
    assert hide(True, "no").status_code == 422 and c.post(f"/admin/onetap/shops/{SHOP}/hide", headers=u1, json={"kind": "gifts", "hidden": True, "reason": "because"}).status_code == 403
    assert hide(True).json()["hidden"] == ["gifts"] and find("gifts") == [] and ask(c, u1, "gifts").status_code == 404 and c.get("/me/onetap-shop", headers=shop).json()["hidden"] == ["gifts"]
    c.put("/me/onetap-shop", headers=shop, json={"kinds": ["gifts"], "town": "Salem"}); assert find("gifts") == []      # the shop can't undo it by saving again
    assert hide(False).status_code == 200 and len(find("gifts")) == 1
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target=SHOP)); db.commit()
    assert find("gifts") == [] and ask(c, u1, "gifts").status_code == 404


def test_a_business_that_is_not_verified_is_not_found_and_takes_nothing(client, admin, riya, monkeypatch):
    turn(monkeypatch, "grocery"); client.post("/business/account", json={"businessName": "New", "email": "a@b.example", "category": "food"}, headers=riya); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.put("/me/onetap-shop", headers=riya, json={"kinds": ["grocery"], "town": "Salem"}).status_code == 403 and client.put("/me/onetap-shop", headers=u1, json={"kinds": ["grocery"], "town": "Salem"}).status_code == 403
    with SessionLocal() as db: db.add(M.KV(ns=Q.SHOP, key=SHOP, value={"kinds": ["grocery"], "town": "Salem", "t": "salem"})); db.commit()
    assert client.get("/onetap/shops?kind=grocery&town=Salem", headers=u1).json()["items"] == [] and ask(client, u1).status_code == 404


def test_a_business_checked_as_an_organisation_counts_until_staff_say_no(world, admin):
    c, shop, u1 = world; find = lambda: len(c.get("/onetap/shops?kind=grocery&town=Salem", headers=u1).json()["items"])      # noqa: E731
    takes = lambda: next(k["shops"] for k in c.get("/admin/onetap/requests", headers=admin).json()["kinds"] if k["kind"] == "grocery")      # noqa: E731
    def state(status, org):
        with SessionLocal() as db:
            a = db.query(A.Advertiser).filter(A.Advertiser.owner_id == SHOP).one(); a.status = status
            db.merge(M.KV(ns="org", key=a.id, value={"members": {}, "departments": [], "seats": 5, "legal": {}, "verification": {"status": org}})); db.commit()
    for n, (status, org, ok) in enumerate([("pending", "verified", True), ("pending", "pending", False), ("pending", "none", False), ("rejected", "verified", False), ("suspended", "verified", False), ("verified", "none", True)]):
        state(status, org); assert (find(), takes()) == (int(ok), int(ok)), (status, org)
        assert (c.get("/admin/onetap/requests", headers=admin).json()["shops"][0]["status"] == "verified") is ok      # the desk says the same
        assert c.get("/me/onetap-shop", headers=shop).status_code == (200 if ok else 403) and ask(c, u1, key=f"{n}" * 20).status_code == (200 if ok else 404)


@pytest.mark.parametrize("kind", list(ASKS))
def test_each_kind_is_sent_seen_and_answered(world, kind):
    c, shop, u1 = world; r = ask(c, u1, kind); assert r.status_code == 200, r.text
    d = r.json(); rid = d["id"]; assert d["state"] == "new" and d["fields"] == ASKS[kind] and d["price"] is None and d["with"] == "Chai Corner" and d["moves"] == ["cancelled"]
    got = listed(c, shop, "shop")[0]; assert got["fields"] == ASKS[kind] and got["moves"] == ["seen", "accepted", "declined"] and got["with"]
    assert not any(notices(SHOP, True))      # nothing that names the person stays in the shop's notices after they leave
    assert notices(SHOP) == [("New One Tap request", "Open it to see what they need.", "OneTapShop")]
    assert answer(c, shop, rid, "seen").status_code == 200 and listed(c, u1)[0]["state"] == "seen" and notices("u1") == []
    assert answer(c, shop, rid, "accepted").status_code == 400 and answer(c, shop, rid, "done").status_code == 409      # its own words, and one step after the other
    assert answer(c, shop, rid, "accepted", words="Yes, ready by evening", price=25000).status_code == 200
    m = listed(c, u1)[0]; assert (m["state"], m["words"], m["price"]) == ("accepted", "Yes, ready by evening", 25000)
    assert answer(c, shop, rid, "done").json()["price"] == 25000 and listed(c, u1)[0]["moves"] == [] and [n[0] for n in notices("u1")] == ["Chai Corner answered your request", "Chai Corner marked your request as done"]


def test_a_price_is_only_what_the_shop_typed(world):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]; assert answer(c, shop, rid, "declined", words="Closed this week", price=100).status_code == 400 and answer(c, shop, rid, "accepted", words="Yes", price=0).status_code == 422
    assert answer(c, shop, rid, "accepted", words="Yes, we have it").json()["price"] is None and answer(c, shop, rid, "declined", words="Sorry, sold out now").json()["state"] == "declined"
    two = ask(c, u1, key="p" * 20).json()["id"]; answer(c, shop, two, "accepted", words="Yes", price=500); assert answer(c, shop, two, "declined").json()["price"] is None      # a no leaves no price standing


def test_what_is_refused(world):
    c, shop, u1 = world; bad = lambda kind, **f: ask(c, u1, kind, **f).status_code      # noqa: E731
    assert bad("flights", people=0) == 400 and bad("flights", people="2") == 400 and bad("flights", date=DATE(-1)) == 400 and bad("flights", date="soon") == 400 and bad("flights", to="salem") == 400
    assert bad("hotels", to=DATE(3)) == 400 and bad("parcel", size="huge") == 400 and bad("grocery", items="  ") == 400 and bad("parcel", **{"from": "x" * 61}) == 400
    assert bad("grocery", address="12 Main Road") == 422 and ask(c, u1, "deals").status_code == 422 and bad("grocery", items="Call me on 98765 43210") == 422      # nothing nobody asked for, no phone number
    assert ask(c, shop).status_code == 400 and ask(c, u1, shop="u2").status_code == 404 and ask(c, u1, key="short").status_code == 422
    assert listed(c, u1) == []


def test_a_double_tap_is_one_request(world):
    c, shop, u1 = world; a, b = ask(c, u1), ask(c, u1); assert a.json() == b.json() and len(listed(c, u1)) == 1 and len(notices(SHOP)) == 1
    assert ask(c, u1, items="Something else").status_code == 409 and len(listed(c, u1)) == 1
    rid = a.json()["id"]; assert answer(c, shop, rid, "seen").status_code == answer(c, shop, rid, "seen").status_code == 200


def test_two_at_the_same_moment_are_one_request(world):
    from concurrent.futures import ThreadPoolExecutor
    c, shop, u1 = world
    with ThreadPoolExecutor(4) as p: got = list(p.map(lambda _: ask(c, u1), range(4)))
    assert {r.status_code for r in got} == {200} and len({r.json()["id"] for r in got}) == 1 and len(listed(c, u1)) == 1 and len(notices(SHOP)) == 1


def test_limits(world):
    c, shop, u1 = world; assert [ask(c, u1, key=f"key-number-{i:08d}").status_code for i in range(4)] == [200, 200, 200, 409]


def test_cancel(world):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]; go = lambda h: c.post(f"/onetap/requests/{rid}/cancel", headers=h).status_code      # noqa: E731
    assert go(shop) == 404 and go(u1) == 200 and go(u1) == 200 and listed(c, shop, "shop")[0]["state"] == "cancelled" and len(notices(SHOP)) == 2
    assert answer(c, shop, rid, "accepted", words="Yes").status_code == 409
    two = ask(c, u1, key="m" * 20).json()["id"]; answer(c, shop, two, "accepted", words="Yes"); answer(c, shop, two, "done"); assert c.post(f"/onetap/requests/{two}/cancel", headers=u1).status_code == 409


def test_cancel_works_after_a_switch_off(world, monkeypatch):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]; turn(monkeypatch, *Q.KINDS, on=False); assert c.post(f"/onetap/requests/{rid}/cancel", headers=u1).status_code == 200


def test_nobody_else_reads_answers_or_cancels(world, admin):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]; u2 = login(c, "u2@demo.vibeloop.app")
    for h in (u2, login(c, "u3@demo.vibeloop.app"), admin):
        assert (h is admin or listed(c, h) == []) and c.get("/onetap/requests?side=shop", headers=h).status_code in (403, 404)
        for r in (answer(c, h, rid, "seen"), c.post(f"/onetap/requests/{rid}/cancel", headers=h), c.post(f"/onetap/requests/{rid}/chat", headers=h)): assert r.status_code == 404
    assert answer(c, u1, rid, "accepted", words="Me").status_code in (403, 404) and c.post("/onetap/requests/a:b/cancel", headers=u1).status_code == 404
    with SessionLocal() as db: v = db.get(M.KV, (Q.NS, rid)).value
    assert "2 kg" not in str(v) and "2 kg" in decrypt(v["text"])
    view = c.get("/admin/onetap/requests", headers=admin); assert view.status_code == 200 and "2 kg" not in view.text and '"u1' not in view.text
    g = next(k for k in view.json()["kinds"] if k["kind"] == "grocery"); assert g == {"kind": "grocery", "switch": "oneTapGrocery", "on": True, "own": False, "counts": {"new": 1}, "shops": 1}


def team(uid, role):
    with SessionLocal() as db:
        from app.models_ads import Advertiser
        from app.kvutil import kv_lock
        a = db.query(Advertiser).filter_by(owner_id=SHOP).one(); r = kv_lock(db, "org", a.id); r.value = {**(r.value or {}), "members": {uid: {"role": role}}}; db.merge(M.KV(ns="org_seat", key=uid, value={"orgId": a.id})); db.commit()

def test_the_shops_staff_answer_by_their_role(world):
    c, shop, u1 = world; u2 = login(c, "u2@demo.vibeloop.app"); team("u2", "customer_support"); rid = ask(c, u1).json()["id"]
    assert listed(c, u2, "shop")[0]["id"] == rid and not listed(c, u2, "shop")[0]["chat"] and len(notices("u2")) == 1 and answer(c, u2, rid, "seen").status_code == 200
    assert c.put("/me/onetap-shop", headers=u2, json={"kinds": [], "town": ""}).status_code == 403 and c.post(f"/onetap/requests/{rid}/chat", headers=u2).status_code == 403 and ask(c, u2).status_code == 400
    team("u2", "analyst"); assert c.get("/onetap/requests?side=shop", headers=u2).status_code == 403 and answer(c, u2, rid, "declined").status_code == 404


def test_a_block_ends_what_the_shop_sees(world):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target=SHOP)); db.commit()
    assert listed(c, shop, "shop") == [] and answer(c, shop, rid, "seen").status_code == 404 and listed(c, u1)[0]["with"] is None and c.post(f"/onetap/requests/{rid}/chat", headers=u1).status_code == 404


def test_both_open_the_same_chat(world):
    c, shop, u1 = world; u5 = login(c, "u5@demo.vibeloop.app"); rid = ask(c, u5).json()["id"]; a = c.post(f"/onetap/requests/{rid}/chat", headers=shop); b = c.post(f"/onetap/requests/{rid}/chat", headers=u5)
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    for h in (u5, shop): assert c.post(f"/conv/{a.json()['convId']}/messages", headers=h, json={"text": "Which brand of rice?"}).status_code == 200


def test_deals_are_the_shops_own_live_offers(world):
    c, shop, u1 = world; find = lambda: c.get("/onetap/shops?kind=deals&town=Salem", headers=u1).json()["items"]; assert find() == []      # noqa: E731  no offer published: no shop is shown
    with SessionLocal() as db:
        from app.models_ads import Advertiser
        a = db.query(Advertiser).filter_by(owner_id=SHOP).one().id; now = M.now_ms()
        for i, kind, until in (("bu_live", "offer", now + Q.DAY), ("bu_old", "offer", now - 1), ("bu_news", "news", None)): db.add(M.KV(ns="biz_update", key=f"{a}:{i}", value={"id": i, "orgId": a, "by": SHOP, "kind": kind, "text": f"Text {i}", "validUntil": until, "at": now}))
        db.commit()
    assert [[o["id"] for o in s["offers"]] for s in find()] == [["bu_live"]] and ask(c, u1, "deals", offer="bu_old", question="Still on?").status_code == 409
    d = ask(c, u1, "deals", offer="bu_live", question="Is it also on Sunday?").json(); assert d["fields"] == {"offer": "bu_live", "offerText": "Text bu_live", "question": "Is it also on Sunday?"}


def test_export_gives_my_words_and_erasing_either_side_removes_the_row(world):
    c, shop, u1 = world; rid = ask(c, u1).json()["id"]; answer(c, shop, rid, "accepted", words="Words of the shop")
    with SessionLocal() as db:
        got, missing = X.export(db, "u1"); assert not missing and got[Q.NS][0]["asked"] == ASKS["grocery"] and "Words of the shop" not in json.dumps(got)
        got, _ = X.export(db, SHOP); assert Q.NS not in got and got[Q.SHOP][0]["kinds"] == list(Q.KINDS)
        E._kv_by_part(db, (Q.NS, Q.SHOP), {"u1"}); db.flush(); assert not db.get(M.KV, (Q.NS, rid)) and db.get(M.KV, (Q.SHOP, SHOP)); db.rollback()
        assert Q.NS in E.BY_PERSON and Q.SHOP in E.BY_PERSON
        E._kv_by_part(db, (Q.NS, Q.SHOP), {SHOP}); db.flush(); assert db.query(M.KV).filter(M.KV.ns.in_((Q.NS, Q.SHOP))).count() == 0


def test_erasing_the_account_itself_removes_the_request(world):
    from app.routes_trust import purge_user
    c, shop, u1 = world; ask(c, u1)
    with SessionLocal() as db: purge_user(db, db.get(M.User, "u1"), "test"); db.commit(); assert db.query(M.KV).filter(M.KV.ns == Q.NS).count() == 0


def test_purge(world):
    c, shop, u1 = world; old, trip, new = (ask(c, u1, k, key=x * 20).json()["id"] for k, x in (("grocery", "a"), ("flights", "b"), ("grocery", "c"))); long = M.now_ms() - 91 * Q.DAY
    with SessionLocal() as db:
        for rid, until in ((old, long), (trip, M.now_ms() - Q.DAY)): r = db.get(M.KV, (Q.NS, rid)); r.value = {**r.value, "at": long, "updatedAt": long, "until": until}
        db.commit(); assert Q.purge(db) == 1
    assert {x["id"] for x in listed(c, u1)} == {trip, new}      # a trip still close by stays


def test_the_hourly_job_purges_requests(monkeypatch):
    from app import routes_onetap_orders as R
    done = []; monkeypatch.setattr(R, "purge", lambda db: 0); monkeypatch.setattr(Q, "purge", lambda db: done.append(1)); t = iter([False, True]); R.onetap_loop(type("S", (), {"wait": lambda self, s: next(t)})()); assert done == [1]


def test_the_business_home_shows_it_only_with_a_kind(world, monkeypatch):
    c, shop, u1 = world; monkeypatch.setitem(BASE["features"], "loopvibBusiness", True); from app.cache import cache; cache.clear()
    part = lambda: next(p for p in c.get("/business/home", headers=shop).json()["parts"] if p["id"] == "requests")      # noqa: E731
    assert part()["on"] and part()["open"] == "OneTapShop"
    for k in Q.KINDS: turn(monkeypatch, k, on=False)
    turn(monkeypatch); assert not part()["on"]
