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
AT = {"lat": 13.0827, "lng": 80.2707}; REAL_SUBMIT, REAL_ALARM = push._submit, push._submit_alarm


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
    def __call__(self, m, p, who="u1", code=200, dev=None, **b): r = self.c.request(m, p, headers={**self.h[who], **({"x-device-id": dev} if dev else {})}, json=b or None); assert r.status_code == code, (p, r.status_code, r.text); return r.json()
    def start(self, *to, minutes=30, **b): self.go(0); return self("post", "/me/walk-home", to=list(to or ("u2", "u3")), minutes=minutes, **AT, **b)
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
    monkeypatch.setattr(push, "_submit", lambda f, *a: None); monkeypatch.setattr(push, "_submit_alarm", lambda f, *a: None)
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

def yes(w, r, *who):
    for i in who or ("u2", "u3"): w("post", f"/walk-home/{r['id']}/answer", i, yes=True)
def test_finger_let_go(w):
    r = w.start(); yes(w, r); w.beat(); w.go(10); assert w.mine()["askMs"] is None
    v = w.beat(False); assert 13_000 < v["askMs"] <= 15_000 and v["told"] is None and w.told("u1", "Are you all right?") == 1 and w.told("u2", "let go") == 0      # asked first
    w.go(10); assert w.told("u2", "let go") == 0
    assert w("put", "/me/walk-home", hold=True, n=1)["walk"]["askMs"]      # an old message that comes late does not take it back
    w.go(6); assert w.told("u2", "let go") == 1 and w.told("u3", "let go") == 1; v = w.mine(); assert v["told"] == "letgo" and v["heard"] == {"asked": 2, "sent": 0, "opened": 0} and v["leftMs"] > 59 * 60_000      # and the place is seen for an hour more
    assert [x[0] for x in w.letters()] == ["u2", "u3"]; to, data, _ = w.letters()[0]
    with SessionLocal() as db: assert SA.still_true(db, to, data) and not SA.still_true(db, "u5", data)
    w.go(20); w.beat(False); assert w.told("u2", "let go") == 1      # once
    assert w.beat()["told"] is None and w.told("u2", "holds the button again") == 1
    with SessionLocal() as db: assert SA.still_true(db, to, data)      # an alarm that was raised is told, whatever was pressed since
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
    w.beat(False); w.go(16); assert w.told("u2", "let go") == 0 and w.told("u3", "let go") == 1 and w.mine()["heard"]["asked"] == 1
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="u3", kind="block")); db.commit()
    to, data, _ = w.letters()[0]
    with SessionLocal() as db: assert to == "u3" and not SA.still_true(db, to, data)
    assert w.mine()["friends"] == []      # nobody is watching any more, and the page says so
    with SessionLocal() as db: db.execute(delete(M.Friend).where(M.Friend.user_id == "u2", M.Friend.friend_id == "u1")); db.commit()

def test_time_is_over(w):
    r = w.start(minutes=15); wid = r["id"]; yes(w, r)
    for _ in range(11): w.go(60); w.beat()
    assert w.told("u1", "Five minutes") == 1 and w("post", "/me/walk-home/more")["walk"]["leftMs"] > 18 * 60_000
    for _ in range(18): w.go(60); w.beat()
    w.go(65); assert w.told("u2", "the time is over") == 1; v = w.beat(); assert v["told"] == "time" and v["leftMs"] > 59 * 60_000      # an alarm; the finger on the button does not answer it
    c = w("get", f"/walk-home/{wid}", "u2"); assert c["told"] == "time" and c["place"] == AT and c["atAgo"] > 60_000; w.go(1800); assert w("get", f"/walk-home/{wid}", "u2")["place"] == AT      # the last place stays for an hour, with its age
    w.go(1801); assert w.told("u2", "the walk has ended") == 1; v = w.row(wid); assert v["how"] == "time" and "lat" not in v and w("put", "/me/walk-home", hold=True, n=999) == {"walk": None}
    to, data, _ = w.letters()[-1]
    with SessionLocal() as db: assert SA.still_true(db, to, data)
    c = w("get", f"/walk-home/{wid}", "u2"); assert not c["live"] and c["how"] == "time" and w("get", "/me/walk-home")["last"] == "time" and w.told("u1", "The walk has ended") == 1 and "place" not in c; w("post", "/me/walk-home", to=["u2"], minutes=15, code=200)

def test_switched_off_on_the_way(w, on):
    """A walk that runs is finished: the clock, the friends and a late yes go on. Only the place goes when places are closed."""
    r = w.start(); p = f"/walk-home/{r['id']}"; yes(w, r, "u2")
    for k in ("walkHome", "onMyWay", "liveLocation"): on.discard(k)
    w.go(10); assert w.row(r["id"]).get("end") is None and w.mine() and w("get", p, "u2")["place"] == AT; w("post", p + "/answer", "u3", yes=True); w("post", "/me/walk-home/more", code=409); w("post", "/me/walk-home", code=404, to=["u2"], minutes=30)
    on.add("gate"); w.go(5); assert "lat" not in w.row(r["id"]) and w("get", p, "u2")["place"] is None; w.beat(**AT); assert "lat" not in w.row(r["id"])
    w.beat(False); w.go(16); assert w.told("u2", "let go") == 1; assert w("post", "/me/walk-home/stop") == {"walk": None} and w.row(r["id"])["how"] == "stop"

def test_a_stopped_account_ends_it_and_the_friends_hear_it(w):
    r = w.start(); yes(w, r)
    try:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = True; db.commit()
        w.go(5); assert w.row(r["id"])["how"] == "closed" and w.told("u2", "the walk has ended") == 1 and w.told("u1", "The walk has ended") == 1 and [x[0] for x in w.letters()] == ["u2", "u3"]
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = False; db.commit()

def test_who_said_no_is_left_alone(w):
    r = w.start(); w("post", f"/walk-home/{r['id']}/answer", "u3", yes=False); n = len(w.told("u3")); w.beat(); w.beat(False); w.go(16); assert len(w.told("u3")) == n and w.told("u2", "let go") == 1

def test_never_the_word_safe(w):
    import inspect, re
    said = [s for s in re.findall(r'"([^"\n]*)"', inspect.getsource(W).split('"""', 2)[2])]; assert not [s for s in said if re.search(r"\bsafe(ly)?\b", s, re.I)]



# ---------------------------------------------------------------- through the real filter and the real queue, to the edge of the push service
class Phones:
    def __init__(self): self.got, self.fail = [], False
    def post(self, url, json=None, **k):
        class R: status_code = 200
        msgs = json if isinstance(json, list) else []; r = R(); r.json = lambda: {"data": [{"status": "error", "message": "busy"} if self.fail else {"status": "ok"} for _ in msgs]}
        if not self.fail: self.got += [{**m, "who": m["to"][-3:-1]} for m in msgs]
        return r
    def to(self, who, word=""): return [m for m in self.got if m["who"] == who and word in m["title"] + " " + m["body"]]
@pytest.fixture()
def ph(w, monkeypatch):
    f = Phones(); monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push, "_submit", REAL_SUBMIT); monkeypatch.setattr(push, "_submit_alarm", REAL_ALARM); monkeypatch.setattr(push.httpx, "post", f.post)
    toks = {i: f"ExponentPushToken[walk{i}]" for i in ("u1", "u2", "u3")}
    with SessionLocal() as db:
        old = {t.token: t.user_id for t in db.scalars(select(M.PushToken).where(M.PushToken.user_id.in_(toks)))}; db.execute(delete(M.PushToken).where(M.PushToken.user_id.in_(toks))); was = {i: db.get(M.User, i).settings for i in toks}
        for i, t in toks.items(): db.add(M.PushToken(token=t, user_id=i, platform="android", provider="expo"))
        db.commit()
    yield f
    with SessionLocal() as db:
        db.execute(delete(M.PushToken).where(M.PushToken.user_id.in_(toks)))
        for t, i in old.items(): db.add(M.PushToken(token=t, user_id=i, platform="android", provider="expo"))
        for i, s in was.items(): db.get(M.User, i).settings = s
        db.commit()
def night(who):
    """Quiet hours round the hour it is now: 0 to 23 was not quiet when the test ran after 23:00, and 0 to 24 counts as none."""
    from datetime import datetime, timedelta, timezone
    h = (datetime.now(timezone.utc) + timedelta(minutes=330)).hour; w = {"from": (h - 2) % 24, "to": (h + 3) % 24}
    with SessionLocal() as db: u = db.get(M.User, who); u.settings = {**(u.settings or {}), "quietHours": {"on": True, **w, "days": {str(i): w for i in range(7)}}}; db.commit()
def again():
    """A minute later: the loop that tries letters again (it has the real clock)."""
    from app.deadletter import run_once
    with SessionLocal() as db:
        for d in db.scalars(select(DeadLetter).where(DeadLetter.ref.like("help:walk:%"), DeadLetter.status == "open")): d.next_at = 0
        db.commit(); run_once(db)
LOUD = lambda m: m["priority"] == "high"

def test_1_every_push_opens_the_walk(w, ph):
    r = w.start(); yes(w, r); w.beat(); w.beat(False); w.go(16); w("post", "/me/walk-home/stop", home=True)
    assert len(ph.got) >= 9 and all(m["data"]["route"] == "HelpNow" and m["data"]["params"] == {"id": r["id"], "walk": True} for m in ph.got)
def test_6_who_has_not_answered_gets_ordinary_pushes_and_not_too_many_requests(w, ph):
    r = w.start(); yes(w, r, "u2"); w.beat(); w.beat(False); w.go(16); assert LOUD(ph.to("u2", "let go")[0]) and [LOUD(m) for m in ph.to("u3")] == [False, False] and [x[0] for x in w.letters()] == ["u2"]
    w("post", "/me/walk-home/stop"); night("u3"); n = len(ph.to("u3")); r = w.start(); w.beat(); w.beat(False); w.go(16); assert len(ph.to("u3")) == n; w("post", "/me/walk-home/stop")      # quiet hours hold for them
    w.start("u3"); w("post", "/me/walk-home/stop"); assert "without a yes" in w("post", "/me/walk-home", code=429, to=["u3"], minutes=30)["detail"]; w.start("u2")
def test_8_the_request_says_what_and_the_end_comes_as_the_alarm_came(w, ph):
    r = w.start(); assert ph.to("u2")[0]["body"] == "A friend asks you to stay with them on their way" and "u1" not in str(ph.to("u2")[0]["title"])
    yes(w, r); night("u2"); w.beat(); w.beat(False); w.go(16); assert LOUD(ph.to("u2", "let go")[0]); w("post", "/me/walk-home/fine"); m = ph.to("u2", "I am fine"); assert len(m) == 1 and LOUD(m[0]) and "alarm was sent and was then ended" in m[0]["body"] and "Call them to be sure" in m[0]["body"]
    w("post", "/me/walk-home/stop", home=True); m = ph.to("u2", "I am home"); assert LOUD(m[0]) and "alarm was sent" in m[0]["body"]
def test_8_without_an_alarm_the_end_is_quiet(w, ph): r = w.start(); yes(w, r); w("post", "/me/walk-home/stop", home=True); assert [LOUD(m) for m in ph.to("u2")] == [False, False] and w.letters() == []
def test_8_with_previews_it_says_who(w, ph, monkeypatch):
    from app import user_app as UA
    old = UA.setting; monkeypatch.setattr(UA, "setting", lambda db, k, *a, **kw: True if k == "privacy.pushPreview" else old(db, k, *a, **kw)); w.start(); assert "stay with me on my way?" in ph.to("u2")[0]["title"]
def test_3_asked_sent_opened(w, ph):
    r = w.start(); yes(w, r, "u2"); ph.fail = True; w.beat(); w.beat(False); w.go(16); assert w.mine()["heard"] == {"asked": 2, "sent": 0, "opened": 0}      # nobody reached yet
    ph.fail = False; again()
    assert w.mine()["heard"] == {"asked": 2, "sent": 1, "opened": 0} and len(ph.to("u2", "let go")) == 1; w("get", f"/walk-home/{r['id']}", "u3"); assert w.mine()["heard"] == {"asked": 2, "sent": 2, "opened": 1}
def test_2_letters_of_an_alarm_are_never_stopped(w, ph):
    r = w.start(); yes(w, r, "u2"); ph.fail = True; w.beat(); w.beat(False); w.go(16); w("post", "/me/walk-home/fine"); w("post", "/me/walk-home/stop", home=True); ph.fail = False; again()
    assert len(ph.to("u2", "let go")) == 1 and len(ph.to("u2", "I am home")) == 1 and not ph.to("u2", "I am fine")      # the alarm still goes; of what followed only the newest
def test_2_the_lock_after_an_alarm(w, ph):
    r = w.start(lock=True); yes(w, r); w.beat(); w.beat(False); w("post", "/me/walk-home/fine", code=403); assert w("post", "/me/walk-home/fine", by="own")["walk"]["askMs"] is None and w("post", "/me/walk-home/fine")["walk"]["needs"] is False      # a question needs the lock, a word between does not
    w.beat(); w.beat(False); w.go(31); v = w.beat(); assert v["told"] == "letgo" and v["needs"] and not ph.to("u2", "holds the button")      # holding again changes nothing
    w("post", "/me/walk-home/fine", code=403); w("post", "/me/walk-home/stop", code=403, home=True); assert w.mine()["told"] == "letgo"
    assert w("post", "/me/walk-home/fine", by="own")["walk"]["told"] is None and len(ph.to("u2", "I am fine")) == 1; w("post", "/me/walk-home/stop", code=403); assert w("post", "/me/walk-home/stop", by="own") == {"walk": None} and w.row(r["id"])["how"] == "stop"
def test_2_the_second_pin_looks_the_same_and_asks_for_help(w, ph):
    r = w.start(lock=True); p = f"/walk-home/{r['id']}"; yes(w, r, "u2"); w.beat(); w.beat(False); w.go(16)
    a = w("post", "/me/walk-home/fine", by="second")["walk"]; assert a["told"] is None and a["heard"] is None and "quiet" not in str(a) and "help" not in str(a); m = ph.to("u2", "needs help"); assert len(m) == 1 and LOUD(m[0]) and "112" in m[0]["body"] and not ph.to("u2", "I am fine") and w("get", p, "u2")["told"] == "help"
    n = len(ph.to("u1")); assert w("post", "/me/walk-home/stop", by="second", home=True) == {"walk": None} and w("get", "/me/walk-home")["walk"] is None and w("get", "/me/walk-home")["last"] is None and not ph.to("u2", "I am home")
    c = w("get", p, "u2"); assert c["live"] and c["told"] == "help" and c["place"] == AT and len(ph.to("u2", "needs help")) == 1      # once; the last place stays for the friends
    yes(w, r, "u3"); w.go(61 * 60); assert len(ph.to("u1")) == n and w.row(r["id"])["how"] == "time" and w("get", "/me/walk-home")["last"] is None      # nothing of it ever comes to the walker's phone
def test_2_an_app_opened_with_the_second_pin_on_the_way(w, ph, monkeypatch):
    r = w.start(); yes(w, r, "u2"); monkeypatch.setattr(W, "_decoy", lambda db: True); assert w("post", "/me/walk-home/stop", home=True) == {"walk": None}; assert ph.to("u2", "needs help") and not ph.to("u2", "I am home") and w.row(r["id"])["hidden"]
def test_2_the_phone_is_back_but_only_the_lock_answers(w, ph):
    r = w.start(lock=True); yes(w, r); w.beat(); w.go(91); assert len(ph.to("u2", "lost touch")) == 1; v = w.beat(); assert v["told"] is None and v["proof"] and v["askMs"] > 55_000 and len(ph.to("u2", "phone is back")) == 1
    w.go(30); assert w.beat()["askMs"]; w.go(31); assert len(ph.to("u2", "let go")) == 1
def test_4_one_phone_owns_it(w):
    w.go(0); r = w("post", "/me/walk-home", to=["u2"], minutes=30, dev="A", **AT); yes(w, r, "u2"); assert r["mine"] and w("get", "/me/walk-home", dev="B")["walk"]["mine"] is False
    w("put", "/me/walk-home", dev="A", hold=True, n=1); w.go(60); assert w("put", "/me/walk-home", dev="B", hold=True, n=9)["walk"]["mine"] is False; w.go(31); assert w.told("u2", "lost touch") == 1      # the other phone keeps nobody quiet
    for q in ("fine", "more", "stop"): w("post", f"/me/walk-home/{q}", dev="B", code=409)
    assert w("post", "/me/walk-home/take", dev="B", lock=False)["walk"]["mine"]; w("post", "/me/walk-home/fine", dev="A", code=409); assert w("post", "/me/walk-home/stop", dev="B") == {"walk": None}
def test_5_slow_rounds_still_notice_a_silent_phone(w):
    w.start(); w.beat()
    for _ in range(3):      # every round comes more than a minute late
        w.skip += 70_000; W._clock["at"] = time.monotonic() - 70
        with SessionLocal() as db: W.sweep(db)
    assert w.told("u2", "lost touch") == 1
def test_5_a_job_of_its_own():
    import inspect
    from app import chat_due, main
    assert "walk_home" not in inspect.getsource(chat_due) and 'jobs.start("walkhome"' in inspect.getsource(main) and push.ALARMS is not push.POOL
def test_7_after_five_loud_alarms_they_are_joined(w, ph):
    r = w.start(minutes=120); yes(w, r, "u2")
    for _ in range(5): w.beat(); w.beat(False); w.go(16)
    n = len(ph.to("u2", "let go")); assert n == 5; w.beat(); w.beat(False); w.go(16); assert len(ph.to("u2", "let go")) == 5 and w.told("u2", "let go") == 6      # in the app at once
    for _ in range(6): w.go(50); w.beat(False)
    m = ph.to("u2", "let go"); assert len(m) == 6 and LOUD(m[-1])      # and on the phone within five minutes
    w("post", "/me/walk-home/stop", home=True); w.go(301); assert LOUD(ph.to("u2", "I am home")[0])      # also the end, although the walk is over
def test_11_the_clock_is_down(w):
    r = w.start(); yes(w, r); w.go(5); assert w.mine()["clock"] is True; w.beat(); w.skip += 95_000; assert w("get", f"/walk-home/{r['id']}", "u2")["told"] == "lost" and w.told("u3", "lost touch") == 1      # who looks makes us look
    assert w("put", "/me/walk-home", hold=True, n=99)["walk"]["clock"] is False
def test_16_the_age_of_the_place(w): r = w.start(); yes(w, r); w.go(40); w.beat(); assert 39_000 <= w("get", f"/walk-home/{r['id']}", "u2")["atAgo"] <= 45_000
def test_17_one_friend_is_taken_off_without_a_word(w, ph):
    r = w.start(); yes(w, r); n = len(ph.to("u3")), len(w.told("u3")); assert [f["id"] for f in w("post", "/me/walk-home/off", id="u3")["walk"]["friends"]] == ["u2"]; w("get", f"/walk-home/{r['id']}", "u3", 404); w("post", "/me/walk-home/off", code=404, id="u3")
    w.beat(); w.beat(False); w.go(16); assert (len(ph.to("u3")), len(w.told("u3"))) == n; w("post", "/me/walk-home/off", code=409, id="u2")
def test_20_who_said_no_sees_no_alarm(w): r = w.start(); yes(w, r, "u2"); w("post", f"/walk-home/{r['id']}/answer", "u3", yes=False); w.beat(); w.beat(False); w.go(16); c = w("get", f"/walk-home/{r['id']}", "u3"); assert c["live"] and "told" not in c
def test_a_walker_who_is_leaving_is_still_shown_while_it_runs(w, ph):
    r = w.start(); yes(w, r, "u2"); p = f"/walk-home/{r['id']}"
    with SessionLocal() as db: u = db.get(M.User, "u1"); old = u.settings; u.settings = {**(old or {}), "deleteAt": M.now_ms() + 86_400_000}; db.commit()
    try:
        w.go(91); assert ph.to("u2", "lost touch") and w("get", p, "u2")["told"] == "lost" and [a["id"] for a in w("get", "/me/walk-home", "u2")["asks"]] == [r["id"]]; w.go(61 * 60); w.go(61 * 60); w("get", p, "u2", 404)
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").settings = old; db.commit()
def test_24_letters_only_after_the_commit(w, monkeypatch):
    r = w.start(minutes=15); yes(w, r); seen = []
    def look(out):
        for o in out:
            if o[0] == "letters":
                with SessionLocal() as db: seen.append(all(db.get(DeadLetter, i) is not None for i in o[1]))
    monkeypatch.setattr(W, "_send", look); w.skip += 16 * 60_000; assert w.mine()["told"] == "time"; assert seen == [True]

def test_the_time_is_over_is_an_alarm_like_the_others(w, ph):
    r = w.start(minutes=15, lock=True); yes(w, r, "u2"); night("u2"); w.beat()
    for _ in range(15): w.go(60); w.beat()
    m = ph.to("u2", "time is over"); assert len(m) == 1 and LOUD(m[0]) and "last place" in m[0]["body"] and not LOUD(ph.to("u3", "time is over")[0]) and w.mine()["heard"]["sent"] == 1 and ph.to("u1", "The time is over")
    w("post", "/me/walk-home/stop", code=403, home=True); w("post", "/me/walk-home", code=409, to=["u3"], minutes=15); assert w("post", "/me/walk-home/fine", by="own")["walk"]["told"] is None and LOUD(ph.to("u2", "I am fine")[0])
    for _ in range(61): w.go(60); w.beat()
    assert len(ph.to("u2", "time is over")) == 2      # fine, but still not home: told again
def test_a_new_walk_does_not_make_the_end_quiet(w, ph):
    r = w.start(minutes=15); yes(w, r, "u2"); w.skip += 16 * 60_000
    with SessionLocal() as db: from app.kvutil import kv_put; kv_put(db, W.CLOCK, "at", {"at": M.now_ms()}); db.commit()
    w("post", "/me/walk-home", code=409, to=["u3"], minutes=15); assert LOUD(ph.to("u2", "time is over")[0]) and w.mine()["id"] == r["id"]
def test_the_lock_is_asked_before_any_alarm_too(w, ph):
    r = w.start(lock=True); yes(w, r, "u2"); w("post", "/me/walk-home/stop", code=403); w("post", "/me/walk-home/stop", code=403, home=True); assert w.mine()["lock"] and not ph.to("u2", "ended")
    v = w.beat(); v = w.beat(False); assert 25_000 < v["askMs"] <= 30_000; w("post", "/me/walk-home/fine", code=403); assert w("post", "/me/walk-home/stop", by="second", home=True) == {"walk": None}
    m = ph.to("u2", "needs help"); assert len(m) == 1 and LOUD(m[0]) and not ph.to("u2", "I am home") and w("get", f"/walk-home/{r['id']}", "u2")["place"] == AT
def test_a_quiet_call_that_comes_late(w, ph):
    r = w("get", "/me/walk-home")["walk"]; r = w.start(minutes=15, lock=True); yes(w, r, "u2"); w("post", "/me/walk-home/take", dev="B", lock=True); w("post", "/me/walk-home/stop", code=409, by="own", id=r["id"])
    w("post", "/me/walk-home/stop", by="second", id=r["id"]); assert len(ph.to("u2", "needs help")) == 1 and w.row(r["id"]).get("hidden") is None; w("post", "/me/walk-home/stop", by="second", id=r["id"]); assert len(ph.to("u2", "needs help")) == 1
    w("post", "/me/walk-home/stop", by="own", dev="B"); w("post", "/me/walk-home/stop", by="second", id=r["id"]); assert len(ph.to("u2", "needs help")) == 1      # ended with the lock: over
    r = w.start("u2", minutes=15, lock=True); yes(w, r, "u2"); w.go(16 * 60); w.go(61 * 60); assert w.row(r["id"])["how"] == "time"
    for _ in range(2): assert w("post", "/me/walk-home/stop", by="second", id=r["id"]) == {"walk": None}
    m = ph.to("u2", "needs help"); assert len(m) == 2 and LOUD(m[-1]) and w("get", f"/walk-home/{r['id']}", "u2")["told"] == "help"
    n = w.start("u2", lock=True); assert w("post", "/me/walk-home/stop", by="second", id="u2:other")["walk"]["id"] == n["id"]      # somebody else's walk is not touched, nor a newer one
def test_a_friend_whose_phone_we_can_not_wake(w, ph):
    r = w.start(); p = f"/walk-home/{r['id']}"; yes(w, r, "u2"); assert w("get", p, "u2")["wake"] and {f["id"]: f["wake"] for f in w.mine()["friends"]} == {"u2": True, "u3": True}
    assert w("post", p + "/answer", "u2", yes=True, rings=False)["wake"] is False and w.mine()["friends"][0]["wake"] is False; assert w("post", p + "/answer", "u2", yes=True)["wake"]
    with SessionLocal() as db: db.execute(delete(M.PushToken).where(M.PushToken.user_id == "u3")); db.commit()
    assert w("post", p + "/answer", "u3", yes=True)["wake"] is False
    with SessionLocal() as db: assert "can not wake their phone" in db.scalars(select(M.Notice).where(M.Notice.user_id == "u1", M.Notice.title.contains("is with you")).order_by(M.Notice.at.desc(), M.Notice.id.desc())).first().body
def test_the_place_has_the_time_it_was_found(w):
    r = w.start(age=50_000); yes(w, r); p = f"/walk-home/{r['id']}"; assert 50_000 <= w("get", p, "u2")["atAgo"] < 60_000
    w.beat(lat=13.09, lng=80.2, age=200_000); assert w("get", p, "u2")["place"] == AT; w.beat(lat=13.09, lng=80.2, age=10_000); c = w("get", p, "u2"); assert c["place"]["lat"] == 13.09 and c["atAgo"] >= 10_000
    w.go(700); w.beat(lat=13.1, lng=80.2, age=W.AGE_MS + 1); assert w("get", p, "u2")["place"]["lat"] == 13.09      # too old to be a place
def test_no_start_while_the_clock_stands_still(w):
    w.go(0); assert w("get", "/me/walk-home")["clock"]; w.skip += 50_000; assert w("get", "/me/walk-home")["clock"] is False and "Call a friend" in w("post", "/me/walk-home", code=409, to=["u2"], minutes=30)["detail"] and not w.told("u2")
def test_who_looks_is_not_who_writes(w, ph):
    """u2 and u3 blocked each other: what u2's look sets off still reaches u3."""
    r = w.start(); yes(w, r, "u2")
    with SessionLocal() as db: db.add(M.Edge(user_id="u3", target="u2", kind="block")); db.commit()
    w.beat(); w.skip += 95_000; w("get", f"/walk-home/{r['id']}", "u2"); assert len(ph.to("u3", "lost touch")) == 1 and len(ph.to("u2", "lost touch")) == 1
def test_a_closed_walk_can_be_opened(w, ph):
    r = w.start(); yes(w, r, "u2"); p = f"/walk-home/{r['id']}"
    try:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = True; db.commit()
        for _ in range(2): c = w("get", p, "u2"); assert c["live"] is False and c["how"] == "closed" and "13.08" not in str(c); w.go(5)
        w("get", p, "u5", 404); assert LOUD(ph.to("u2", "has ended")[0])
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").suspended = False; db.commit()
def test_no_one_holds_the_alarm_jobs():
    from app import job_control as JC
    assert {"walkhome", "deadletter"} <= set(JC.KEPT)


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
        with SessionLocal() as db: db.get(M.LiveEvent, "lv_street").title = "Call 9876543210 now"; db.commit()
        w("post", "/live/lv_street/street", code=422, townId="tw_street")
        with SessionLocal() as db: db.get(M.LiveEvent, "lv_street").title = "Evening songs"; db.commit()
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
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == "u2", M.Edge.target == "u1", M.Edge.kind == "follow")); db.commit()
        w.skip += 5
        with SessionLocal() as db: db.add(M.Edge(user_id="u2", target="u1", kind="follow", at=M.now_ms())); db.commit()
        assert w("get", "/me/fans-river")["names"] == [] and w("get", "/fans/u1/name", "u2")["yes"] is False; w("put", "/fans/u1/name", "u2", yes=True); assert w("get", "/me/fans-river")["names"] == [name]      # left and came back: asked anew
        with SessionLocal() as db: db.add(M.Edge(user_id="u2", target="u1", kind="block")); db.commit()
        assert w("get", "/me/fans-river") == {"fans": 1, "names": []}
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == "u2", M.Edge.target == "u1", M.Edge.kind == "block")); db.commit()
        on.discard("fanRiver"); w("get", "/me/fans-river", code=404); w("put", "/fans/u1/name", "u3", 404, yes=True); assert w("put", "/fans/u1/name", "u2", yes=False) == {"yes": False}; on.add("fanRiver"); assert w("get", "/me/fans-river")["names"] == []
    finally:
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "u1")); db.add_all([M.Edge(user_id=a, target=b, kind="follow") for a, b in was]); db.commit()
