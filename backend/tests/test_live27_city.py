"""Walk me home, and the small server parts of the street stage, the fan river and one window (live27/city.py; all OFF)."""
import time
import pytest
from sqlalchemy import delete, select
from app import location_gate as G, models as M, push, realtime as RT, safe_arrival as SA, walk_home as W
from app.config_resolver import BASE
from app.db import SessionLocal
from app.deadletter import DeadLetter
from app.feature_registry import META
from tests.conftest import login
KEYS = {"walkHome", "liveLocation", "onMyWay", "streetStage", "fanRiver", "callWindow", "calls", "live"}
AT, ON = {"lat": 13.0827, "lng": 80.2707}, {"hold": True}


@pytest.fixture()
def on(monkeypatch):
    from app import feature_center as FC
    keys, old, may = set(KEYS), RT.feature, FC.may
    monkeypatch.setattr(RT, "feature", lambda db, u, k, side=None: k in keys if k in KEYS else old(db, u, k))
    monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: k in keys if k in KEYS else may(db, u, k, *a, **kw))
    monkeypatch.setattr(G, "allowed", lambda db, u: "gate" not in keys); monkeypatch.setattr("app.adult.is_known_adult", lambda u, *a: u.id not in keys); return keys

class Way:
    """u1 walks, u2 and u3 are friends, u5 is nobody. go(s) moves the server's clock and lets it look."""
    def __init__(self, client, mp):
        self.c, self.h = client, {i: login(client, f"{i}@demo.vibeloop.app") for i in ("u1", "u2", "u3", "u5")}; self.skip, self.n, real = 0, 0, M.now_ms
        mp.setattr(M, "now_ms", lambda: real() + self.skip); W._clock.update(at=time.monotonic(), since=0)
    def __call__(self, m, p, who="u1", code=200, **b): r = self.c.request(m, p, headers=self.h[who], json=b or None); assert r.status_code == code, (p, r.status_code, r.text); return r.json()
    def start(self, *to, minutes=30, **b): return self("post", "/me/walk-home", to=list(to or ("u2", "u3")), minutes=minutes, **AT, **b)
    def beat(self, hold=True, **b): self.n += 1; return self("put", "/me/walk-home", hold=hold, n=self.n, **b)["walk"]
    def go(self, s):
        self.skip += int(s * 1000); W._clock["at"] = time.monotonic()
        with SessionLocal() as db: return W.sweep(db)
    def mine(self): return self("get", "/me/walk-home")["walk"]
    def row(self, wid):
        with SessionLocal() as db: r = db.get(M.KV, (W.NS, wid)); return dict(r.value) if r else None
    def told(self, who, title=None):
        with SessionLocal() as db: t = [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == who, M.Notice.route == "HelpNow").order_by(M.Notice.at, M.Notice.id))]
        return t if title is None else sum(title in x for x in t)
    def letters(self):
        with SessionLocal() as db: return [(d.payload["uid"], d.payload["data"], d.payload["title"]) for d in db.scalars(select(DeadLetter).where(DeadLetter.ref.like("help:walk:%")).order_by(DeadLetter.id))]

@pytest.fixture()
def w(client, on, monkeypatch):
    def clean(db):
        db.execute(delete(M.KV).where(M.KV.ns.in_((W.NS, "fanname")))); db.execute(delete(M.Notice).where(M.Notice.route == "HelpNow")); db.execute(delete(DeadLetter).where(DeadLetter.ref.like("help:walk:%")))
        db.execute(delete(M.Edge).where(M.Edge.kind == "block", M.Edge.user_id.in_(("u1", "u2", "u3")), M.Edge.target.in_(("u1", "u2", "u3")))); db.commit()
    monkeypatch.setattr(push, "_submit", lambda f, *a: None)
    with SessionLocal() as db:
        clean(db); had = {p: db.get(M.Friend, p) is not None for p in (("u1", "u2"), ("u2", "u1"), ("u1", "u3"), ("u3", "u1"), ("u1", "u5"), ("u5", "u1"))}
        for a, b in had:
            f = db.get(M.Friend, (a, b))
            if "u5" in (a, b) and f: db.delete(f)
            elif "u5" not in (a, b) and not f: db.add(M.Friend(user_id=a, friend_id=b))
        db.commit()
    monkeypatch.setattr("app.ratelimit.enforce_write", lambda *a, **k: None)
    yield Way(client, monkeypatch)
    with SessionLocal() as db:
        clean(db)
        for (a, b), was in had.items():
            f = db.get(M.Friend, (a, b))
            if was and not f: db.add(M.Friend(user_id=a, friend_id=b))
            elif not was and f: db.delete(f)
        db.commit()


def test_off_and_every_lock(client, w, on):
    assert BASE["features"]["walkHome"] is False and META["walkHome"][2] == "safety" and META["walkHome"][3] == ["liveLocation", "onMyWay"]
    a = w("get", "/me/walk-home"); assert a["available"] and {"u2", "u3"} <= {p["id"] for p in a["people"]} and "u5" not in {p["id"] for p in a["people"]} and (a["most"], a["askSecs"], a["lostSecs"], a["restSecs"]) == (4, 15, 90, 120)
    for k in ("walkHome", "liveLocation", "onMyWay"):
        on.discard(k); assert w("get", "/me/walk-home")["available"] is False and w("get", "/me/walk-home")["people"] == []; w("post", "/me/walk-home", code=404, to=["u2"], minutes=30); on.add(k)
    for k in ("u1", "gate"): on.add(k); w("post", "/me/walk-home", code=404, to=["u2"], minutes=30); on.discard(k)      # not a known adult; the place gate is closed
    on.add("u2"); assert "u2" not in {p["id"] for p in w("get", "/me/walk-home")["people"]}; w("post", "/me/walk-home", code=404, to=["u2"], minutes=30); on.discard("u2")

def test_bad_input(w):
    for b in ({"to": [], "minutes": 30}, {"to": ["u2"], "minutes": 5}, {"to": ["u2"], "minutes": 30, "lat": 200, "lng": 1}, {"to": ["u2"] * 6, "minutes": 30}): w("post", "/me/walk-home", code=422, **b)
    for to in (["u5"], ["u1"], ["nobody"], ["u2", "u5"]): w("post", "/me/walk-home", code=404, to=to, minutes=30)
    w("post", "/me/walk-home", code=400, to=["u2", "u3", "x1", "x2", "x3"], minutes=30); assert w("put", "/me/walk-home", hold=True, n=1) == {"walk": None}; w("post", "/me/walk-home/more", code=409); assert w("post", "/me/walk-home/stop", home=True) == {"walk": None} and not w.told("u2")

def test_place_only_after_a_yes_and_never_after_the_end(w):
    r = w.start(goal={"name": "Home", "lat": 13.09, "lng": 80.27}); wid, p = r["id"], f"/walk-home/{r['id']}"; w("post", "/me/walk-home", code=409, to=["u2"], minutes=30)
    assert [a["id"] for a in w("get", "/me/walk-home", "u2")["asks"]] == [wid] and w.told("u2", "stay with me") == 1 and w.told("u5") == []
    c = w("get", p, "u2"); assert c["live"] and c["yes"] is None and "13.08" not in str(c) and "place" not in c and "goal" not in c
    w("get", p, "u5", 404); w("get", p, "u1", 404); w("post", p + "/answer", "u5", 404, yes=True); assert w("post", p + "/answer", "u3", yes=False)["yes"] is False
    c = w("post", p + "/answer", "u2", yes=True); assert c["place"] == AT and c["goal"] == "Home" and c["metres"] > 700 and "13.09" not in str(c) and w.told("u1", "is with you") == 1 and w.told("u1", "can not be with you") == 1
    w.beat(lat=13.0899, lng=80.27); c = w("get", p, "u2"); assert c["there"] and c["live"] and w.mine()["there"]      # near the goal: said to nobody as "home", and it runs on
    assert w.told("u2", "home") == 0 and "place" not in w("get", p, "u3")
    assert w("post", p + "/answer", "u2", yes=False)["yes"] is False and "place" not in w("get", p, "u2"); w("post", p + "/answer", "u2", yes=True)      # a friend can leave at any time
    w("post", "/me/walk-home/stop", home=True); v = w.row(wid); assert not {"lat", "lng", "at", "goal", "beat"} & set(v) and v["how"] == "home"
    c = w("get", p, "u2"); assert c["live"] is False and c["how"] == "home" and "place" not in c and w.told("u2", "says: I am home") == 1 and w.told("u3", "I am home") == 0; w("post", p + "/answer", "u2", 409, yes=True)
    w.go(25 * 3600); assert w.row(wid) is None and w("get", "/me/walk-home", "u2")["asks"] == []

def test_finger_let_go(w):
    r = w.start(); w.beat(); w.go(10); assert w.mine()["askMs"] is None
    v = w.beat(False); assert 13_000 < v["askMs"] <= 15_000 and v["told"] is None and w.told("u1", "Are you all right?") == 1 and w.told("u2", "let go") == 0      # asked first
    w.go(10); assert w.told("u2", "let go") == 0
    assert w("put", "/me/walk-home", hold=True, n=1)["walk"]["askMs"]      # an old message that comes late does not take it back
    w.go(6); assert w.told("u2", "let go") == 1 and w.told("u3", "let go") == 1; v = w.mine(); assert v["told"] == "letgo" and v["heard"] == 2 and v["leftMs"] > 59 * 60_000      # and the place is seen for an hour more
    assert [x[0] for x in w.letters()] == ["u2", "u3"]; to, data, _ = w.letters()[0]
    with SessionLocal() as db: assert SA.still_true(db, to, data) and not SA.still_true(db, "u5", data)
    w.go(20); w.beat(False); assert w.told("u2", "let go") == 1      # once
    assert w.beat()["told"] is None and w.told("u2", "holds the button again") == 1
    with SessionLocal() as db: assert not SA.still_true(db, to, data)      # a letter that has not gone yet is not sent any more
    w.beat(False); assert w.beat()["askMs"] is None; w.go(20); assert w.told("u2", "let go") == 1      # answered in time: nobody is told

def test_i_am_fine_instead_of_holding(w):
    """For whoever can't hold a button: we ask, they answer, again and again."""
    w.start(); w.beat(False); w.go(121 - 60); w.beat(False); w.go(60); assert w.mine()["askMs"] and not w.told("u2", "let go")
    v = w("post", "/me/walk-home/fine")["walk"]; assert v["askMs"] is None and v["restMs"] > 118_000 and not w.told("u2", "fine")
    for _ in range(3): w.go(38); w.beat(False)
    assert w.told("u2", "let go") == 0; w.go(10); assert w.mine()["askMs"]; w.go(16); assert w.told("u2", "let go") == 1
    assert w("post", "/me/walk-home/fine")["walk"]["told"] is None and w.told("u2", "says: I am fine") == 1

def test_lost_net_is_told_as_it_is(w):
    r = w.start(); w("post", f"/walk-home/{r['id']}/answer", "u2", yes=True); w.beat(); w.go(80); assert not w.told("u2", "lost touch")
    w.go(11); assert w.told("u2", "lost touch") == 1 and w.told("u3", "lost touch") == 1; c = w("get", f"/walk-home/{r['id']}", "u2"); assert c["told"] == "lost" and c["beatAgo"] >= 90_000 and c["place"] == AT
    with SessionLocal() as db: body = db.scalar(select(M.Notice).where(M.Notice.user_id == "u2", M.Notice.title.contains("lost touch"))).body; assert "no net or no battery" in body and "do not know" in body and "112" in body
    w.go(300); assert w.told("u2", "lost touch") == 1
    assert w.beat()["told"] is None and w.told("u2", "holds the button again") == 1
    w.go(91); assert w.told("u2", "lost touch") == 2; v = w.beat(False); assert v["told"] is None and v["askMs"] and w.told("u2", "phone is back") == 1

def test_our_own_break_is_not_their_silence(w):
    w.start(); w.beat(); w.skip += 600_000; W._clock["at"] = time.monotonic() - 100
    with SessionLocal() as db: W.sweep(db)
    assert not w.told("u2", "lost touch"); w.go(91); assert w.told("u2", "lost touch") == 1

def test_a_dead_phone_after_letting_go(w):
    """The clock is ours: the phone says "let go" and then nothing."""
    w.start(); w.beat(); w.beat(False); w.go(16); assert w.told("u2", "let go") == 1; w.go(200); assert w.told("u2", "lost touch") == 0

def test_blocked_friend(w):
    r = w.start(); p = f"/walk-home/{r['id']}"; w("post", p + "/answer", "u2", yes=True); w("post", p + "/answer", "u3", yes=True); w.beat()
    with SessionLocal() as db: db.add(M.Edge(user_id="u2", target="u1", kind="block")); db.commit()
    w("get", p, "u2", 404); w("post", p + "/answer", "u2", 404, yes=True); assert w("get", "/me/walk-home", "u2")["asks"] == [] and [f["id"] for f in w.mine()["friends"]] == ["u3"]
    w.beat(False); w.go(16); assert w.told("u2", "let go") == 0 and w.told("u3", "let go") == 1 and w.mine()["heard"] == 1
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="u3", kind="block")); db.commit()
    to, data, _ = w.letters()[0]
    with SessionLocal() as db: assert to == "u3" and not SA.still_true(db, to, data)
    assert w.mine()["friends"] == []      # nobody is watching any more, and the page says so
    with SessionLocal() as db: db.execute(delete(M.Friend).where(M.Friend.user_id == "u2", M.Friend.friend_id == "u1")); db.commit()

def test_time_is_over(w):
    r = w.start(minutes=15); wid = r["id"]
    for _ in range(11): w.go(60); w.beat()
    assert w.told("u1", "Five minutes") == 1 and w("post", "/me/walk-home/more")["walk"]["leftMs"] > 18 * 60_000
    for _ in range(18): w.go(60); w.beat()
    w.go(65); assert w.told("u2", "the time is over") == 1; v = w.row(wid); assert v["how"] == "time" and "lat" not in v and w("put", "/me/walk-home", hold=True, n=999) == {"walk": None}
    to, data, _ = w.letters()[-1]
    with SessionLocal() as db: assert SA.still_true(db, to, data)
    c = w("get", f"/walk-home/{wid}", "u2"); assert not c["live"] and c["how"] == "time" and w("get", "/me/walk-home")["last"] == "time" and w.told("u1", "The walk has ended") == 1; w("post", "/me/walk-home", to=["u2"], minutes=15, code=200)

def test_switched_off_on_the_way(w, on):
    r = w.start(); w("post", f"/walk-home/{r['id']}/answer", "u2", yes=True); on.discard("onMyWay")
    assert w("get", f"/walk-home/{r['id']}", "u2")["live"] is False; w.go(10); v = w.row(r["id"]); assert v["how"] == "closed" and "lat" not in v and w.told("u2", "the walk has ended") == 1
    on.add("onMyWay"); r = w.start(); on.discard("walkHome"); assert w("post", "/me/walk-home/stop") == {"walk": None} and w.row(r["id"])["how"] == "stop" and w.told("u2", "ended the walk") == 1

def test_who_said_no_is_left_alone(w):
    r = w.start(); w("post", f"/walk-home/{r['id']}/answer", "u3", yes=False); n = len(w.told("u3")); w.beat(); w.beat(False); w.go(16); assert len(w.told("u3")) == n and w.told("u2", "let go") == 1

def test_never_the_word_safe(w):
    import inspect, re
    said = [s for s in re.findall(r'"([^"\n]*)"', inspect.getsource(W).split('"""', 2)[2])]; assert not [s for s in said if re.search(r"\bsafe(ly)?\b", s, re.I)]


# ---------------------------------------------------------------- one window, street stage, fan river
def test_glass(w, on, monkeypatch):
    out = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, e: out.append((uids, e)))
    with SessionLocal() as db: db.merge(M.Call(id="call_glass", caller_id="u1", callee_id="u2", media="audio", status="answered", started_at=M.now_ms(), answered_at=M.now_ms())); db.commit()
    f = lambda uid="u1", **k: RT.handle(uid, {"type": "call.glass", "callId": "call_glass", "w": "line", "p": [[.1, .2], [.3, .4]], "id": "a", **k})
    assert f() is None and out[-1][0] == ["u2"] and out[-1][1]["p"] == [[.1, .2], [.3, .4]] and RT.ephemeral(out[-1][1]); out.clear()
    for bad in ({"uid": "u5"}, {"callId": "x"}, {"p": []}, {"p": [[2, 0]]}, {"p": [[.1]]}, {"p": [[.1, .1]] * 41}, {"p": "no"}, {"p": [[True, .1]]}, {"w": "photo"}): assert f(**bad)["type"] == "error", bad
    assert f(w="open") is None and "p" not in out[-1][1]; out.clear()
    on.discard("callWindow"); assert f()["type"] == "error"; on.add("callWindow")
    with SessionLocal() as db: db.get(M.Call, "call_glass").status = "ended"; db.commit()
    assert f()["type"] == "error" and not out

def test_street_stage(w, on, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["screens"], "Live", True); cache.clear()
    with SessionLocal() as db:
        db.merge(M.Town(id="tw_street", name="Mylapore", owner_id="u1", invite_code="street1")); db.flush()
        for i in ("u1", "u2"): db.merge(M.TownMember(town_id="tw_street", user_id=i))
        db.execute(delete(M.LiveEvent).where(M.LiveEvent.author_id == "u1")); db.merge(M.LiveEvent(id="lv_street", author_id="u1", title="Evening songs", at=M.now_ms(), hue=1, room="live_street", status="live", audience="everyone", started_at=M.now_ms())); db.merge(M.KV(ns="live_react", key="lv_street", value={"heart": 3, "clap": 4})); db.commit()
    try:
        assert w("get", "/live/street", "u2")["shows"] == []; me = w("get", "/live/street"); assert me["mine"] == {"id": "lv_street", "townId": None} and "tw_street" in {h["id"] for h in me["hoods"]}
        w("post", "/live/lv_street/street", "u2", 403, townId="tw_street"); w("post", "/live/lv_street/street", code=404, townId="nope"); w("post", "/live/lv_street/street", townId="tw_street")
        s = w("get", "/live/street", "u2")["shows"]; assert s == [{"id": "lv_street", "title": "Evening songs", "host": s[0]["host"], "hood": "Mylapore", "lights": 7, "mine": False}] and w("get", "/live/street", "u5")["shows"] == []
        with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="u2", kind="block")); db.commit()
        assert w("get", "/live/street", "u2")["shows"] == []
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == "u1", M.Edge.target == "u2", M.Edge.kind == "block")); db.get(M.LiveEvent, "lv_street").audience = "followers"; db.commit()
        assert w("get", "/live/street", "u2")["shows"] == []; w("post", "/live/lv_street/street", code=409, townId="tw_street")
        on.discard("streetStage"); w("get", "/live/street", "u2", 404); w("post", "/live/lv_street/street", townId=None)      # taking it back works
        with SessionLocal() as db: assert "street" not in db.get(M.KV, ("live_mod", "lv_street")).value
    finally:
        with SessionLocal() as db:
            for ns in ("live_mod", "live_react"): db.execute(delete(M.KV).where(M.KV.ns == ns, M.KV.key == "lv_street"))
            db.execute(delete(M.LiveEvent).where(M.LiveEvent.id == "lv_street")); db.execute(delete(M.TownMember).where(M.TownMember.town_id == "tw_street")); db.execute(delete(M.Town).where(M.Town.id == "tw_street")); db.commit()

def test_fan_river(w, on):
    with SessionLocal() as db:
        was = {(e.user_id, e.target) for e in db.scalars(select(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "u1"))}; db.execute(delete(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "u1")); db.commit()
    try:
        assert w("get", "/me/fans-river") == {"fans": 0, "names": []}; w("put", "/fans/u1/name", "u2", 404, yes=True)      # not a follower
        with SessionLocal() as db: db.add_all([M.Edge(user_id=i, target="u1", kind="follow") for i in ("u2", "u3")]); db.commit(); name = db.get(M.User, "u2").name
        assert w("get", "/me/fans-river") == {"fans": 2, "names": []} and w("get", "/fans/u1/name", "u2") == {"available": True, "yes": False}
        w("put", "/fans/u1/name", "u2", yes=True); assert w("get", "/me/fans-river")["names"] == [name] and w("get", "/fans/u1/name", "u2")["yes"] and w("get", "/me/fans-river", "u3")["names"] == []
        with SessionLocal() as db: db.add(M.Edge(user_id="u2", target="u1", kind="block")); db.commit()
        assert w("get", "/me/fans-river") == {"fans": 1, "names": []}
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == "u2", M.Edge.target == "u1", M.Edge.kind == "block")); db.commit()
        on.discard("fanRiver"); w("get", "/me/fans-river", code=404); w("put", "/fans/u1/name", "u3", 404, yes=True); assert w("put", "/fans/u1/name", "u2", yes=False) == {"yes": False}; on.add("fanRiver"); assert w("get", "/me/fans-river")["names"] == []
    finally:
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "u1")); db.add_all([M.Edge(user_id=a, target=b, kind="follow") for a, b in was]); db.commit()
