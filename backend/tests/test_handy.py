"""Handy answers (handy.py): everything starts off, each rule of an answer, the person's own choice, the second person, undo, and "why does she not see it"."""
import pytest
from sqlalchemy import select
from app import config_resolver, handy as H, handy_keys as K, models as M, realtime
from app.db import SessionLocal
from app.feature_registry import META
from tests.conftest import login

RIYA = "usr_riya"
A = "shop-which-pack-is-cheaper"      # a tool
B = "feed-topic-mixer"      # works by itself
S = "admin-shift-notes"      # for staff


@pytest.fixture()
def on(monkeypatch):
    """The two switches above an answer; the answers themselves stay as an admin leaves them."""
    old = realtime.feature; keys = set(K.NEW_KEYS)
    monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: k in keys if k in K.NEW_KEYS else old(db, u, k))
    from app import feature_center as FC
    may = FC.may; monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: k in keys if k in K.NEW_KEYS else may(db, u, k, *a, **kw))
    res = config_resolver.resolve      # and for rules of a place, where nobody in particular asks (H.everywhere)
    def place(db, u, *a, **kw): out = res(db, u, *a, **kw); return out if u is not None else {**out, "features": {**out["features"], **{k: k in keys for k in K.NEW_KEYS}}}
    monkeypatch.setattr(config_resolver, "resolve", place)
    fo = config_resolver.features_of; monkeypatch.setattr(config_resolver, "features_of", lambda db, u=None, client=None: {**fo(db, u, client=client), **{k: k in keys for k in K.NEW_KEYS}})      # as a phone or a browser gets them (why_person)
    return keys


@pytest.fixture(autouse=True)
def clean(client):
    yield
    from app.cache import cache
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where((M.KV.ns == H.ME) | ((M.KV.ns == "appcfg") & M.KV.key.in_(["handy", "handyLog"])))): db.delete(r)
        db.commit()
    cache.delete("handy:rules")


def put(client, who, i, **kw):
    r = client.put(f"/admin/handy/{i}", headers=who, json={"on": True, "reason": "a test of the rules", **kw}); return r

def seen(client, who): return client.get("/handy", headers=who).json()


def test_every_switch_is_off_and_known():
    assert len(K.NEW_KEYS) == 25 == len(set(K.NEW_KEYS))
    for k in K.NEW_KEYS: assert config_resolver.BASE["features"][k] is False and META[k][1] == "vibeloop4" and k in K.LINES
    assert {x["id"] for x in H.BOOK["sections"]} == set(K.KEY) and len(H.ITEMS) == 240 and {x["sec"] for x in H.ITEMS.values()} == set(K.KEY)
    assert set(K.WAITS) <= set(H.ITEMS) and set(H.SHARED) <= set(H.ITEMS) and all(len(w) > 20 for w in K.WAITS.values())

def test_off_means_there_is_nothing(client, riya, admin):
    assert client.get("/handy", headers=riya).status_code == 404 and client.put(f"/handy/{A}/mine", headers=riya, json={"fav": True}).status_code == 404
    assert client.post(f"/handy/{A}/use", headers=riya).status_code == 404 and client.get("/admin/handy", headers=riya).status_code == 403
    d = client.get("/admin/handy", headers=admin).json(); assert d["rules"] == {} and d["log"] == [] and d["undo"] is False and len(d["states"]) >= 36

def test_an_admin_opens_one_answer_and_only_that_one(client, riya, admin, on):
    assert seen(client, riya) == {"items": {}, "off": [], "fav": [], "ok": [], "quiet": [], "lim": {}}
    assert put(client, admin, A).status_code == 200 and seen(client, riya)["items"] == {A: {"own": True}}
    assert put(client, admin, A).status_code == 409      # nothing is different
    on.discard(K.KEY["shop"]); assert seen(client, riya)["items"] == {}      # the switch of the part is above it
    on.add(K.KEY["shop"]); on.discard(K.MAIN); assert client.get("/handy", headers=riya).status_code == 404
    on.add(K.MAIN); assert put(client, admin, A, on=False).status_code == 200 and seen(client, riya)["items"] == {}
    assert put(client, admin, "nothing-like-this").status_code == 404 and put(client, riya, A).status_code == 403
    assert client.put(f"/admin/handy/{A}", headers=admin, json={"on": True, "reason": "no"}).status_code == 422      # a real reason is needed

def test_staff_answers_never_reach_people(client, riya, admin, on):
    assert put(client, admin, S).status_code == 200 and S not in seen(client, riya)["items"] and client.post(f"/handy/{S}/use", headers=riya).status_code == 404 and client.put(f"/handy/{S}/mine", headers=riya, json={"off": True}).status_code == 404

def test_each_rule_says_no_for_its_own_reason():
    s = {**H.NEW, "on": True, "since": 1000}; p = {"id": RIYA, "state": "TN", "kind": "general", "paid": False, "place": "app"}; m = {"off": [], "used": {}}
    say = lambda now=2000, me=None, **kw: H.reason(A, {**s, **kw}, p, me or m, now)
    assert say() == "" and say(on=False) == "off" and say(two=True) == "" and say(on=False, next={**s, "two": True}) == "two" and say(states=["TS"]) == "state" and say(states=["KL"]) == "state" and say(states=["KL", "TN"]) == ""
    assert say(kinds=["professional"]) == "kind" and say(kinds=["general"]) == "" and say(paid=True) == "plan" and say(places=["web"]) == "place" and say(share=0) == "share"
    assert say(days=1, now=1000 + 86_400_000) == "" and say(days=1, now=1001 + 86_400_000) == "ended"
    assert say(me={"off": [A], "used": {}}) == "mine" and say(own=False, me={"off": [A], "used": {}}) == "" and say(limit=2, me={"off": [], "used": {A: 2}}) == "limit" and say(limit=2, me={"off": [], "used": {A: 1}}) == ""

def test_a_share_grows_and_nobody_falls_out():
    ids = [f"u{i}" for i in range(2000)]; ten = {u for u in ids if H.share(A, u) < 10}; half = {u for u in ids if H.share(A, u) < 50}
    assert ten < half and 140 < len(ten) < 260 and 900 < len(half) < 1100 and ten != {u for u in ids if H.share(B, u) < 10}      # another answer opens for other people

def test_state_kind_and_plan_are_the_persons_own(client, riya, admin, on):
    with SessionLocal() as db: u = db.get(M.User, RIYA); was = u.state; u.state = "TN"; db.commit()
    try:
        put(client, admin, A, states=["KL"]); assert seen(client, riya)["items"] == {}
        put(client, admin, A, states=["KL", "TN"]); assert A in seen(client, riya)["items"]
        put(client, admin, A, kinds=["organisation"]); assert seen(client, riya)["items"] == {}
        put(client, admin, A, places=["web"]); assert seen(client, riya)["items"] == {}
        assert put(client, admin, A, states=["XX"]).status_code == 422 and put(client, admin, A, kinds=["king"]).status_code == 422 and put(client, admin, A, share=101).status_code == 422
    finally:
        with SessionLocal() as db: db.get(M.User, RIYA).state = was; db.commit()

def test_people_hide_mark_and_share_their_own(client, riya, admin, on):
    put(client, admin, A); put(client, admin, B, own=False)
    v = client.put(f"/handy/{A}/mine", headers=riya, json={"off": True, "fav": True}).json(); assert A not in v["items"] and v["off"] == [A] and v["fav"] == [A]
    assert client.put(f"/handy/{B}/mine", headers=riya, json={"off": True}).status_code == 409      # the same for everybody
    v = client.put(f"/handy/{A}/mine", headers=riya, json={"off": False, "fav": False}).json(); assert A in v["items"] and v["off"] == [] and v["fav"] == []
    assert client.put(f"/handy/{A}/mine", headers=riya, json={"ok": True}).status_code == 422 and client.put(f"/handy/{H.SHARED[0]}/mine", headers=riya, json={"ok": True}).json()["ok"] == [H.SHARED[0]]

def test_uses_are_counted_only_with_a_number_a_day(client, riya, admin, on, monkeypatch):
    put(client, admin, A); assert client.post(f"/handy/{A}/use", headers=riya).json() == {"left": None}
    with SessionLocal() as db: assert db.get(M.KV, (H.ME, RIYA)) is None      # nothing is written about the person
    put(client, admin, A, limit=2); assert seen(client, riya)["items"][A] == {"own": True, "left": 2}
    assert [client.post(f"/handy/{A}/use", headers=riya).json()["left"] for _ in range(2)] == [1, 0]
    r = client.post(f"/handy/{A}/use", headers=riya); assert r.status_code == 429 and seen(client, riya)["items"][A]["left"] == 0
    monkeypatch.setattr(H.N, "today", lambda: "2027-01-01"); assert seen(client, riya)["items"][A]["left"] == 2 and client.post(f"/handy/{A}/use", headers=riya).json()["left"] == 1

def test_the_second_person_is_somebody_else(client, riya, admin, on):
    yes = lambda **kw: client.post(f"/admin/handy/{A}/second", headers=admin, json={"reason": "I say yes too", **kw})      # noqa: E731
    def asked_by_somebody_else():
        with SessionLocal() as db: r = db.get(M.KV, H.CFG); r.value = {**r.value, A: {**r.value[A], "by": "somebody_else"}}; db.commit()
        from app.cache import cache
        cache.delete("handy:rules")
    s = put(client, admin, A, two=True).json()["rules"][A]; assert s["on"] is False and s["next"]["on"] and A not in seen(client, riya)["items"] and yes().status_code == 403
    asked_by_somebody_else(); assert yes(was={**s, "next": {**s["next"], "share": 1}}).status_code == 409      # not what the page showed
    s = yes().json()["rules"][A]; assert s["second"] and s["on"] and s["next"] is None and A in seen(client, riya)["items"] and yes().status_code == 409
    s = put(client, admin, A, two=False, limit=4).json()["rules"][A]; assert s["two"] and s["limit"] == 0 and s["next"]["limit"] == 4 and seen(client, riya)["items"][A] == {"own": True}      # neither the rule nor what is in force changes without the yes
    assert yes(yes=False).json()["rules"][A]["next"] is None
    s = put(client, admin, A, two=True, on=False).json()["rules"][A]; assert s["on"] is False and s["next"] is None and A not in seen(client, riya)["items"]      # off never waits
    d = client.post("/admin/handy/all", headers=admin, json={"sec": "shop", "on": True, "reason": "open the shop part"}).json(); assert d["rules"][A]["on"] is False and d["rules"][A]["next"]["on"] and "1 of them wait" in d["log"][0]["what"]

def test_two_admins_do_not_write_over_each_other(client, riya, admin, on):
    page = put(client, admin, A).json(); old = page["rules"][A]; body = {k: old[k] for k in H.PLAIN}; newer = put(client, admin, A, share=10).json()
    assert client.put(f"/admin/handy/{A}", headers=admin, json={**body, "on": False, "reason": "from the old page", "was": old}).status_code == 409
    r = client.put(f"/admin/handy/{A}", headers=admin, json={**newer["rules"][A], "limit": 2, "reason": "from the new page", "was": newer["rules"][A]}); assert r.status_code == 200 and r.json()["rules"][A]["share"] == 10
    back = lambda i: client.post("/admin/handy/undo", headers=admin, json={"reason": "that was wrong", "id": i}).status_code      # noqa: E731
    assert back(page["log"][0]["id"]) == 409 and back(r.json()["log"][0]["id"]) == 200
    put(client, admin, "ads-paid-by-attention", share=10, states=["TN"], paid=True); assert "ads-paid-by-attention" in seen(client, riya)["items"]      # a rule of the ad place has no rule about people
    assert client.put(f"/admin/handy/{B}", headers=admin, json={"on": True, "reason": "never touched", "was": {}}).status_code == 200

def test_the_days_start_again(client, riya, admin, on, monkeypatch):
    now = M.now_ms(); clock = [now]; monkeypatch.setattr(H.M, "now_ms", lambda: clock[0]); day = 86_400_000
    put(client, admin, A); clock[0] = now + 30 * day; s = put(client, admin, A, days=7).json()["rules"][A]; assert s["since"] == clock[0] and A in seen(client, riya)["items"]
    clock[0] += 8 * day; assert A not in seen(client, riya)["items"]
    assert put(client, admin, A, days=7).json()["rules"][A]["since"] == clock[0] and A in seen(client, riya)["items"]      # pressed on again
    clock[0] += 8 * day; client.post("/admin/handy/all", headers=admin, json={"sec": "shop", "on": True, "reason": "open the shop part"}); assert A in seen(client, riya)["items"]

def test_a_whole_part_and_undo(client, riya, admin, on):
    d = client.post("/admin/handy/all", headers=admin, json={"sec": "shop", "on": True, "reason": "open the shop part"}).json()
    now = [i for i, s in d["rules"].items() if s["on"]]; assert len(now) == 10 - sum(1 for i in K.WAITS if i.startswith("shop-")) and d["undo"] and "Shop and stores" in d["log"][0]["what"]
    assert client.post("/admin/handy/all", headers=admin, json={"sec": "shop", "on": True, "reason": "open the shop part"}).status_code == 409
    put(client, admin, A, limit=3); d = client.post("/admin/handy/undo", headers=admin, json={"reason": "that was wrong"}).json(); assert d["rules"][A]["limit"] == 0 and d["rules"][A]["on"]
    d = client.post("/admin/handy/undo", headers=admin, json={"reason": "that was wrong"}).json(); assert d["rules"] == {} and d["undo"] is False and seen(client, riya)["items"] == {}
    assert client.post("/admin/handy/undo", headers=admin, json={"reason": "that was wrong"}).status_code == 409 and client.post("/admin/handy/all", headers=admin, json={"sec": "nowhere", "on": True, "reason": "a wrong part"}).status_code == 404
    with SessionLocal() as db: acts = [a.action for a in db.scalars(select(M.Audit).where(M.Audit.action.like("handy.%")))]
    assert acts.count("handy.undo") >= 2 and acts.count("handy.change") >= 2

def test_all_parts_at_once_leave_the_waiting_ones(client, admin, on, monkeypatch):
    monkeypatch.setitem(H.WAITS, B, "It needs a part of the app that is not there yet.")
    d = client.post("/admin/handy/all", headers=admin, json={"on": True, "reason": "open every part"}).json(); assert sum(s["on"] for s in d["rules"].values()) == 240 - len(H.WAITS) and B not in d["rules"]
    assert put(client, admin, B).status_code == 409 and B in d["waits"]

def test_why_somebody_sees_it_or_not(client, riya, admin, on):
    put(client, admin, A); put(client, admin, B, share=0); w = client.get("/admin/handy/person", headers=admin, params={"q": RIYA}).json()
    assert w["person"]["id"] == RIYA and w["why"]["android"][A] == "" and w["why"]["ios"][B] == "share" and w["why"]["android"][S] == "staff" and w["why"]["web"]["shop-honest-discount"] == "off" and "shop" in w["parts"]["web"]
    on.discard(K.KEY["feed"]); assert client.get("/admin/handy/person", headers=admin, params={"q": w["person"]["handle"]}).json()["why"]["web"][B] == "part"
    assert client.get("/admin/handy/person", headers=admin, params={"q": "nobody_here"}).status_code == 404 and client.get("/admin/handy/person", headers=riya, params={"q": RIYA}).status_code == 403

def test_the_server_asks_for_its_own_parts(client, admin, on):
    with SessionLocal() as db: assert not H.shown(db, db.get(M.User, RIYA), B) and not H.shown(db, None, B)
    put(client, admin, B)
    with SessionLocal() as db: assert H.shown(db, db.get(M.User, RIYA), B)
    on.discard(K.KEY["feed"])
    with SessionLocal() as db: assert not H.shown(db, db.get(M.User, RIYA), B)

def test_erased_with_the_person(client, riya, on):
    from app import erase_extra as E
    client.put(f"/handy/{A}/mine", headers=riya, json={"fav": True})
    with SessionLocal() as db: assert db.get(M.KV, (H.ME, RIYA)); E.run(db, RIYA); db.commit()
    with SessionLocal() as db: assert db.get(M.KV, (H.ME, RIYA)) is None


def test_an_answer_inside_a_part_names_the_switch_it_needs(client, admin, monkeypatch):
    from app.cache import cache
    assert set(K.ALSO) <= set(H.ITEMS) and all(H.ITEMS[i]["how"] == "auto" for i in K.ALSO); F = config_resolver.BASE["features"]; assert not [k for q in K.ALSO.values() for k in q if k not in F]
    see = lambda v: (monkeypatch.setitem(F, "chatGames", v), cache.clear(), client.get("/admin/handy", headers=admin).json()["also"].get("play-kind-rematch"))[2]      # noqa: E731
    assert len(see(False)) == 1 and see(True) is None
