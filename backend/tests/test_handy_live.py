"""Handy answers inside the server (handy_live.py) and the real numbers behind the staff answers (handy_real.py): off = nothing changes, on = one clear rule each."""
import pytest
from sqlalchemy import delete, func, select
from app import handy as H, handy_live as L, handy_real as R, models as M, push
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login
from tests.test_handy import RIYA, clean, on, put  # noqa: F401
from tests.test_v6 import expo, u  # noqa: F401

DAY = 86_400_000


@pytest.fixture()
def rows():
    """Rows of these tests, taken away again."""
    made = []
    def add(*xs):
        with SessionLocal() as db:
            for x in xs: db.add(x); db.flush(); made.append((type(x), x.id))
            db.commit()
        return [i for _, i in made[-len(xs):]]
    yield add
    with SessionLocal() as db:
        for t, i in reversed(made):
            if t is M.Post: db.execute(delete(M.Comment).where(M.Comment.post_id == i)); db.execute(delete(M.PostReaction).where(M.PostReaction.post_id == i))
            db.execute(delete(t).where(t.id == i))
        db.commit()

def post(by, n=0, **kw): return M.Post(id=M.nid("p"), author_id=by, kind="thought", text=f"handy test {n}", audience="public", interest="Life", **{"at": M.now_ms() - n, **kw})


def test_the_feed_only_gets_tighter_limits(client, riya, admin, on):
    cfg = {"pageSize": 20, "maxPerAuthorPerPage": 6, "maxSameCategoryRun": 3, "weights": {}}
    with SessionLocal() as db:
        me = db.get(M.User, RIYA); assert L.feed(db, me, cfg) is cfg      # off: the very same rules
    put(client, admin, "feed-topic-mixer"); put(client, admin, "feed-fair-share-cap", num=10)
    with SessionLocal() as db:
        c = L.feed(db, db.get(M.User, RIYA), cfg); assert (c["maxSameCategoryRun"], c["maxPerAuthorPerPage"], c["pageSize"]) == (1, 2, 20) and cfg["maxPerAuthorPerPage"] == 6
    from app.ranking import diversify
    q = [M.Post(id=f"p{i}", author_id=f"a{i}", interest=t) for i, t in enumerate(["Food", "Cricket", "Cricket", "Food"])]; two = {**cfg, "pageSize": 2, "maxSameCategoryRun": 1}      # pages of two
    assert [p.interest for p in diversify(q, two)] == ["Food", "Cricket", "Cricket", "Food"] and [p.interest for p in diversify(q, {**two, "runOverPages": c["runOverPages"]})] == ["Food", "Cricket", "Food", "Cricket"]
    put(client, admin, "feed-fair-share-cap", num=60)
    with SessionLocal() as db: assert L.feed(db, db.get(M.User, RIYA), cfg)["maxPerAuthorPerPage"] == 6      # never looser than the ranking's own
    assert client.get("/feed/v2?mode=foryou", headers=riya).status_code in (200, 404)

def test_a_rare_voice_gets_one_turn_under_the_pinned_one(client, riya, admin, on, rows):
    now = M.now_ms(); pid, = rows(post("u2")); mk = lambda by, text, **kw: M.Comment(id=M.nid("c"), post_id=pid, by=by, text=text, **{"at": now, **kw})
    with SessionLocal() as db: db.execute(delete(M.Comment).where(M.Comment.by.in_(["u4", "u5"]))); db.commit()
    rows(mk("u5", "I write here all the time", at=now - 9000), *[mk("u5", f"and one more thing {i}", at=now - 8000 + i) for i in range(4)], mk("u3", "the pinned words of the author", pinned=True, at=now - 9999)); quiet, = rows(mk("u4", "This is the first thing I say here", at=now - 100))
    get = lambda s="top": client.get(f"/posts/{pid}/comments?sort={s}", headers=riya).json()["items"]
    before = [c["id"] for c in get()]; assert not any("newVoice" in c for c in get())
    put(client, admin, "feed-quiet-voice-lift"); now_ = get(); assert now_[0]["pinned"] and now_[1]["id"] == quiet and now_[1]["newVoice"] is True and sorted(c["id"] for c in now_) == sorted(before)
    assert [c["id"] for c in now_ if c["id"] != quiet] == [i for i in before if i != quiet] and not any("newVoice" in c for c in get("new"))      # the others keep their places; "newest" stays newest
    assert not any("newVoice" in c for c in client.get(f"/posts/{pid}/comments?sort=top", headers=u(client, "u4")).json()["items"])      # not to the writer

def test_a_chain_of_names(client, riya, admin, on, rows):
    a, = rows(post("u2")); b, = rows(post("u3", canvas={"repostOf": a})); c, = rows(post("u4", canvas={"repostOf": a, "via": [b]}))
    assert client.get(f"/handy/chain/{c}", headers=riya).status_code == 404
    put(client, admin, "make-credit-chain")
    with SessionLocal() as db:
        me, name = db.get(M.User, RIYA), {i: db.get(M.User, i).name for i in ("u2", "u3", "u4")}
        assert L.via(db, me, db.get(M.Post, a), db.get(M.Post, a)) == {} and L.via(db, me, db.get(M.Post, b), db.get(M.Post, a)) == {"via": [b]} and L.via(db, me, db.get(M.Post, c), db.get(M.Post, a)) == {"via": [b, c]}
    assert client.get(f"/handy/chain/{c}", headers=riya).json()["names"] == [name["u2"], name["u3"]]
    with SessionLocal() as db: db.get(M.Post, b).hidden = True; db.commit()
    assert client.get(f"/handy/chain/{c}", headers=riya).json()["names"] == [name["u2"]]      # taken down: the name goes with it

def test_too_much_attention_asks_once_and_never_about_friends(client, riya, admin, on, rows):
    ids = rows(*[post(RIYA, 500 * DAY + i) for i in range(14)])
    def react(who):
        with SessionLocal() as db:
            for i in ids: db.merge(M.PostReaction(user_id=who, post_id=i, key="heart", at=M.now_ms()))
            db.commit(); said = L.attention(db, db.get(M.User, who), db.get(M.Post, ids[0])); db.commit(); return said
    with SessionLocal() as db: db.execute(delete(M.Friend).where(M.Friend.user_id == RIYA, M.Friend.friend_id == "u6")); db.execute(delete(M.Notice).where(M.Notice.kind == "attention")); db.commit()
    assert react("u6") is False      # off
    put(client, admin, "safe-too-much-attention"); assert react("u6") is True and react("u6") is False      # asked once
    with SessionLocal() as db:
        n = db.scalar(select(M.Notice).where(M.Notice.user_id == RIYA, M.Notice.kind == "attention")); assert n.params["id"] == "u6" and db.get(M.User, "u6").name not in n.title + n.body
        db.delete(n); db.merge(M.Friend(user_id=RIYA, friend_id="u6")); db.commit()
    assert react("u6") is False
    with SessionLocal() as db: db.execute(delete(M.Friend).where(M.Friend.user_id == RIYA, M.Friend.friend_id == "u6")); db.commit()

def test_a_friend_is_asleep_only_if_they_said_so(client, riya, admin, on, monkeypatch):
    now = 1_798_250_400_000; assert L.wakes({"quietHours": {"on": False}}, now) is None      # 26 Dec 2026, 02:00 UTC = 07:30 in India
    t = L.wakes({"quietHours": {"on": True, "from": 22, "to": 9, "tzOffsetMin": 330}}, now); assert t == now + 90 * 60_000      # nine o'clock
    with SessionLocal() as db:
        f = db.get(M.User, "u1"); was = f.settings; f.settings = {**(was or {}), "quietHours": {"on": True, "from": 0, "to": 23, "tzOffsetMin": 330}}
        db.merge(M.Friend(user_id=RIYA, friend_id="u1")); db.merge(M.Friend(user_id="u1", friend_id=RIYA)); db.commit()
    try:
        for i in H.SHARED: put(client, admin, i)
        assert client.get("/handy/with/u1", headers=riya).json() == {"ok": [], "wakes": None}      # they have not said yes
        assert client.put("/handy/chat-let-them-sleep/mine", headers=u(client, "u1"), json={"ok": True}).status_code == 200
        monkeypatch.setattr(L.M, "now_ms", lambda: now); r = client.get("/handy/with/u1", headers=riya).json(); assert r["ok"] == ["chat-let-them-sleep"] and r["wakes"] > now
        assert client.put("/handy/chat-let-them-sleep/mine", headers=u(client, "u1"), json={"off": True}).status_code == 200 and client.get("/handy/with/u1", headers=riya).json() == {"ok": [], "wakes": None}      # they hid it: the old yes is asleep too
        assert client.put("/handy/chat-let-them-sleep/mine", headers=u(client, "u1"), json={"off": False}).status_code == 200 and client.get("/handy/with/u1", headers=riya).json()["ok"] == ["chat-let-them-sleep"]
        assert client.get("/handy/with/usr_riya", headers=riya).status_code == 404 and client.get("/handy/with/nobody", headers=riya).status_code == 404
        monkeypatch.undo()
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").settings = was; db.commit()

def test_the_buzz_budget_and_its_evening_list(client, riya, admin, on, monkeypatch):
    with SessionLocal() as db:
        me = db.get(M.User, RIYA); db.execute(delete(M.PushSend).where(M.PushSend.user_id == RIYA)); assert L.evening(db, me, "reaction") is False
        db.add_all([M.PushSend(user_id=RIYA, kind="reaction", provider="expo", status="sent") for _ in range(3)]); db.commit()
    put(client, admin, "set-buzz-budget")
    with SessionLocal() as db: assert L.evening(db, db.get(M.User, RIYA), "reaction") is False      # three of five
    r = client.put("/handy/set-buzz-budget/mine", headers=riya, json={"num": 3}).json(); assert r["items"]["set-buzz-budget"]["num"] == 3 and r["lim"]["set-buzz-budget"] == [1, 20]
    assert client.put("/handy/set-buzz-budget/mine", headers=riya, json={"num": 21}).status_code == 422 and client.put("/handy/feed-topic-mixer/mine", headers=riya, json={"num": 3}).status_code == 422
    with SessionLocal() as db:
        me = db.get(M.User, RIYA); assert [L.evening(db, me, k) for k in ("reaction", "reaction", "follow")] == [True] * 3 and [L.evening(db, me, k) for k in ("message", "call", "payment", "security", "digest", *L.DIRECT)] == [False] * 9 and L.evening(db, me, "mention", "chat") is False      # somebody waits for these
        assert db.get(M.KV, (L.WAIT, RIYA)).value["kinds"] == {"reaction": 2, "follow": 1}
    out = []; monkeypatch.setattr(push, "queue", lambda *a, **k: out.append(a)); noon = 1_798_266_600_000      # 26 Dec 2026, noon in India
    monkeypatch.setattr(L.M, "now_ms", lambda: noon)
    with SessionLocal() as db: assert L.evening_due(db) == 0 and not out
    monkeypatch.setattr(L.M, "now_ms", lambda: noon + 8 * 3_600_000)
    with SessionLocal() as db: assert L.evening_due(db) == 1 and L.evening_due(db) == 0
    with SessionLocal() as db: assert L.evening(db, db.get(M.User, RIYA), "reaction") and L.evening_due(db) == 0 and len(out) == 1      # one list an evening; this one waits
    monkeypatch.setattr(L.M, "now_ms", lambda: noon + 32 * 3_600_000)
    with SessionLocal() as db: assert L.evening_due(db) == 1 and out[1][2] == "1 thing waited for you today"
    monkeypatch.setattr(L.M, "now_ms", lambda: noon + 56 * 3_600_000)
    with SessionLocal() as db: assert L.evening_due(db) == 0 and db.get(M.KV, (L.WAIT, RIYA)) is None      # nothing waits and nothing is kept
    assert out[0][2] == "3 things waited for you today" and out[0][3] == "Reactions: 2, New followers: 1"

def test_a_burst_rings_once_and_a_quiet_kind_never(client, riya, admin, on, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[handy1]", "platform": "android", "channels": ["safety_alarms", "quiet", "messages"]})
    try:
        say = lambda t: (client.post("/conv/cv_u1/messages", headers=riya, json={"text": t}), next(m for m in reversed(expo) if any(x["to"].endswith("[handy1]") for x in m["json"]))["json"][0])[1]
        assert [(m["sound"], m["channelId"]) for m in (say("one"), say("two"))] == [("default", "messages")] * 2      # off: as before
        put(client, admin, "chat-one-buzz"); cache.clear(); m = [say(t) for t in ("one", "two", "three")]
        assert [x["sound"] for x in m] == ["default", None, None] and [x["channelId"] for x in m] == ["messages", "quiet", "quiet"]
        put(client, admin, H.QUIETER)
        assert client.put(f"/handy/{H.QUIETER}/mine", headers=a1, json={"quiet": ["reaction"]}).json()["quiet"] == ["reaction"]
        for k in ("call", "message", "payment", "security", "nothing"): assert client.put(f"/handy/{H.QUIETER}/mine", headers=a1, json={"quiet": [k]}).status_code == 422
        with SessionLocal() as db: x = db.get(M.User, "u1"); assert L.hush(db, x, "reaction", {}) is True and L.hush(db, x, "comment", {}) is False and L.hush(db, x, "reaction", {"params": {"urgent": True}}) is False
    finally: client.request("DELETE", "/push/token", headers=a1, json={"token": "ExponentPushToken[handy1]"})

def test_ads_a_mistake_and_a_glance_cost_nothing(client, admin, on, monkeypatch):
    with SessionLocal() as db:
        assert not L.slip(db, "click", 100, 100, True) and not L.glance(db, "impression", 0)      # off
    put(client, admin, "ads-slip-of-the-finger"); put(client, admin, "ads-paid-by-attention", num=2)
    with SessionLocal() as db:
        assert L.slip(db, "click", 300, 1000, False) and L.slip(db, "click", 300, None, True) and not L.slip(db, "click", 300, None, False) and not L.slip(db, "click", 4000, 1000, True) and not L.slip(db, "click", None, 10, True) and not L.slip(db, "view", 1, 1, True)
        assert L.glance(db, "impression", 1999) and not L.glance(db, "impression", 2000) and not L.glance(db, "impression", None) and not L.glance(db, "click", 0)
    from app import ads_auction as AU, campaign_reports as CR
    monkeypatch.setattr(AU, "unseal", lambda *a: {"p": 1}); monkeypatch.setattr(CR, "record_invalid", lambda *a: None)
    tell = lambda **b: client.post("/ads/campaigns/none/event", headers=admin, json={"token": "x", **b}).json()      # noqa: E731  this campaign is not running: what gets past the two rules ends there
    say = [tell(type="impression", seenMs=300).get("reason"), tell(type="impression", seenMs=300, tap=True, stayMs=900).get("reason"), tell(type="click", seenMs=300, stayMs=900).get("reason")]; assert say == ["only scrolled past", "a tap by mistake", "a tap by mistake"]      # the phone reads these words (mobile/src/lib/adSlip.ts)
    assert tell(type="impression", seenMs=300, tap=True).get("reason") not in say      # tapped and stayed there: meant
    put(client, admin, "ads-slip-of-the-finger", states=["TN"])
    with SessionLocal() as db: assert L.slip(db, "click", 300, 1000, False)      # a rule of the place: the rules about people do not apply
    assert client.get("/admin/handy", headers=admin).json()["rules"]["ads-slip-of-the-finger"]["own"] is False

def test_every_fifth_place_is_for_a_small_shop(client, admin, on, monkeypatch):
    class C:
        def __init__(s, i, budget, cap): s.id, s.budget, s.daily_cap, s.post_id, s.creative = i, budget, cap, None, {}
    small, big, once = C("s", 500_000, 30_000), C("b", 50_000_000, 5_000_000), C("o", 40_000, None); all_ = [big, small, once]
    monkeypatch.setattr("app.ad_pools.is_house", lambda db, c: False)
    with SessionLocal() as db:
        assert L.seat(db, 4, all_) is all_
        put(client, admin, "ads-small-shop-seat"); assert [c.id for c in L.seat(db, 4, all_)] == ["s", "o"] and L.seat(db, 3, all_) is all_ and L.seat(db, 4, [big]) == [big]
        small.pricing = once.pricing = "free"; assert L.seat(db, 4, all_) is all_; small.pricing = once.pricing = "cpm"      # an ad that costs nothing takes no place from one that pays
        monkeypatch.setattr("app.ad_pools.is_house", lambda db, c: True); assert L.seat(db, 4, all_) is all_      # our own notices are no small shop

def test_a_small_shop_that_can_not_win_leaves_the_place_to_the_others(client, monkeypatch):
    from types import SimpleNamespace as NS
    from app import ads_auction as AU, next_ads as NA, routes_advertisers as RA
    s, b = [NS(id=i, status="active", pricing="cpm", creative={}, post_id=None) for i in "sb"]; asked = []; place = next(p for p in AU.PLACEMENTS if p not in AU.HUSH_PLACEMENTS)
    for m, k, v in ((RA, "open_places", lambda pol: [place]), (RA, "running", lambda db: [s, b]), (RA, "start_if_due", lambda *a: False), (RA, "eligible", lambda *a: True), (RA, "blocked_advertisers", lambda *a: set()), (NA, "keep", lambda *a: False), (L, "seat", lambda db, n, c: [s]),
                    (RA, "_winner", lambda db, u, lane, cands, *a: asked.append([c.id for c in cands]))): monkeypatch.setattr(m, k, v)
    with SessionLocal() as db: assert RA.campaign_for_slot(db, db.get(M.User, RIYA), place) is None
    assert [q for q in asked if q] == [["s"], ["s", "b"]]

def test_no_ad_for_what_was_bought(client, admin, on, rows, monkeypatch):
    from types import SimpleNamespace as NS
    now = M.now_ms(); rows(M.Order(user_id=RIYA, kind="product", ref_id="prod_handy", amount=100, provider="test", status="paid", at=now - 3 * DAY), M.Order(user_id=RIYA, kind="product", ref_id="prod_open", amount=100, provider="test", status="created", at=now)); pid, = rows(post("u2", canvas={"products": ["prod_handy"]}))
    with SessionLocal() as db:
        me = db.get(M.User, RIYA); assert L.bought(db, me, now) == set()
        put(client, admin, "ads-already-bought-it"); mine = L.bought(db, me, now); assert "prod_handy" in mine and "prod_open" not in mine and "prod_handy" not in L.bought(db, me, now + 40 * DAY)
        ad = lambda **kw: NS(**{"id": "cmp_x", "post_id": None, "creative": {}, **kw}); assert L.has_it(db, ad(post_id=pid), mine) and L.has_it(db, ad(creative={"url": "https://loopvib.com/shop/products/prod_handy?x=1"}), mine) and not L.has_it(db, ad(creative={"url": "https://loopvib.com/shop"}), mine) and not L.has_it(db, ad(post_id=pid), set())
        for url, yes in (("https://loopvib.com/?s=ShopProduct&id=prod_handy", True), ("https://loopvib.com/?ref=x&id=prod_handy&s=ProductView", True), ("https://loopvib.com/?s=Profile&id=prod_handy", False), ("https://[bad", False)): assert L.has_it(db, ad(creative={"url": url}), mine) is yes, url
        from app.routes_ad_creatives import AdCreative as C
        monkeypatch.setattr(db, "execute", lambda q: NS(all=lambda: made)) if (made := [("", {"productIds": ["prod_handy", "prod_other"]})]) else None; assert C and L.has_it(db, ad(), mine) is False and L.has_it(db, ad(), mine | {"prod_other"}) is True      # a collection: only when they have all of it

def test_real_numbers_for_every_staff_answer_that_can(client, riya, admin, on, monkeypatch):
    real = lambda i: client.get(f"/admin/handy/{i}/real", headers=admin).status_code      # noqa: E731
    assert client.get("/admin/handy", headers=admin).json()["real"] == [] and real("admin-shift-notes") == 409 and set(R.NEED) == set(R.REAL)      # off: nothing is read
    d = client.post("/admin/handy/all", headers=admin, json={"on": True, "reason": "open every part"}).json(); assert d["real"] == sorted(R.REAL) and all(H.ITEMS[i]["how"] == "staff" for i in R.REAL)
    for i in R.REAL:
        r = client.get(f"/admin/handy/{i}/real", headers=admin); assert r.status_code == 200, (i, r.text); assert set(r.json()["v"]) <= {"a", "b", "s", "p", "q", "w", "g"} and len(r.json()["from"]) > 20, i
        assert client.get(f"/admin/handy/{i}/real", headers=riya).status_code == 403
    assert real("video-flash-guard") == 404
    monkeypatch.setattr(R, "user_perms", lambda db, a: {"config.read"}); assert real("admin-the-day-in-sentences") == 403 and real("admin-forgotten-switches") == 200 and client.get("/admin/handy", headers=admin).json()["real"] == ["admin-before-you-press", "admin-forgotten-switches"]

def test_the_staff_numbers_count_the_right_rows(client, riya, admin, on, rows):
    from app.models_shop_drivers import ShopJob as J
    client.post("/admin/handy/all", headers=admin, json={"on": True, "reason": "open every part"}); get = lambda i: client.get(f"/admin/handy/{i}/real", headers=admin).json()      # noqa: E731
    now, me = M.now_ms(), client.get("/me", headers=riya).json()["id"]; boss = client.get("/me", headers=admin).json()["id"]
    q0, turns0 = get("admin-honest-waiting-time")["v"]["q"], get("move-whose-turn-to-earn")["v"].get("a", "")
    pid = rows(post(me))[0]; tick = lambda n, **kw: M.Ticket(code=f"HX{n}", reporter_id=me, **{"category": "payment", "at": now, **kw})      # noqa: E731
    rows(tick(1), tick(2, category="grievance"), tick(3, priority="urgent", at=now - DAY), tick(4, status="closed"))
    rows(M.Report(reporter_id=me, target=pid, reason="A threat to kill"), M.Report(reporter_id=me, target=boss, reason="handy: about the reader", at=now - 900 * DAY))
    assert get("admin-honest-waiting-time")["v"]["q"] == q0 + 2      # the desk's own kinds only, open ones only
    a = get("admin-shift-notes")["v"]["a"]; assert "Help request HX3 payment 24 3" in a and "Report: post 0 3" in a and "21600" not in a and "HX4" not in a
    job = lambda n, **kw: J(order_ref=f"handy{n}", work="stores", driver_id=me, pay_paise=64_000, at=now - 2 * 3_600_000, over_at=now, **{"state": "delivered", **kw})      # noqa: E731
    rows(job(1, state="cancelled")); assert get("move-whose-turn-to-earn")["v"].get("a", "") == turns0
    rows(job(2)); a = get("move-whose-turn-to-earn")["v"]["a"]; assert "Driver A " in a and " 640 2.0" in a and "Driver 1" not in a
    who = lambda h, **kw: M.User(id=M.nid("u"), email=f"{h[1:]}@example.com", password_hash="x", handle=h, name="H", **{"created_at": now, "verified": True, **kw})      # noqa: E731
    rows(who("@handyreal", badge=True, created_at=now - 90 * DAY), who("@handyrea1", verified=False)); assert get("safe-look-alike-names")["v"].get("b") != "handyrea1"      # sign-up never finished
    rows(who("@handyr3al")); assert get("safe-look-alike-names")["v"] == {"a": "handyreal", "b": "handyr3al"}
    assert " have none open" in get("group-even-helper-desk")["from"] and "the days since the last change" in get("admin-forgotten-switches")["from"]

def test_a_box_never_ends_in_half_a_row():
    a, cut = R._said(["abcd"] * 10, ", ", 20); assert a == "abcd, abcd, abcd" and cut == " The first 3 of 10 are shown." and R._said(["x"]) == ("x", "")

def test_a_search_of_one_person_is_never_shown_to_staff(client, admin, on):
    put(client, admin, "web-searches-without-an-answer")
    from app.search_ux import SearchLog as Q
    now = M.now_ms(); one, many, hush = "handyone lonely", "handymany zebra", "handyhush zebra"
    with SessionLocal() as db:
        db.add_all([Q(module="glow", q=one, who=f"d{i}", results=0, at=now - i * DAY) for i in range(7)] + [Q(module="glow", q=many, who=f"m{i}", results=0) for i in range(60)] + [Q(module="hush", q=hush, who=f"h{i}", results=0) for i in range(60)]); db.commit()
    try: v = client.get("/admin/handy/web-searches-without-an-answer/real", headers=admin).json()["v"]["a"]; assert many in v and one not in v and hush not in v
    finally:
        with SessionLocal() as db: db.execute(delete(Q).where(Q.q.in_([one, many, hush]))); db.commit()

def test_the_number_of_an_answer_has_ends(client, riya, admin, on):
    assert put(client, admin, "day-rest-your-eyes", num=5).status_code == 422 and put(client, admin, "feed-topic-mixer", num=5).status_code == 422
    assert put(client, admin, "day-rest-your-eyes", num=30).status_code == 200 and client.get("/handy", headers=riya).json()["items"]["day-rest-your-eyes"]["num"] == 30
    for i, (label, usual, lo, hi) in H.NUM.items(): assert i in H.ITEMS and lo <= usual <= hi and len(label) > 8 and H.ITEMS[i]["how"] == "auto"

def test_a_message_that_races_around_slows_down(client, riya, admin, on):
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"text": f"tell everybody {M.nid('x')}"}).json()["id"]; go = lambda: client.post(f"/messages/{mid}/forward", headers=riya, json={"convId": "cv_u1"})
    assert [go().status_code for _ in range(7)] == [200] * 7      # off: as before
    put(client, admin, "group-rumour-brake", num=5)
    with SessionLocal() as db: db.execute(M.ChatMsg.__table__.update().where(M.ChatMsg.id != mid, M.ChatMsg.sender == RIYA).values(meta=None)); db.commit()
    q = [go() for _ in range(6)]; assert [r.status_code for r in q] == [200] * 5 + [429] and "Is it true?" in q[5].json()["detail"] and "60 minutes" in q[5].json()["detail"]
    other = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "something else"}).json()["id"]; assert client.post(f"/messages/{other}/forward", headers=riya, json={"convId": "cv_u1"}).status_code == 200      # only this one is slowed down
    with SessionLocal() as db:
        me = db.get(M.User, RIYA); m = db.get(M.ChatMsg, other); assert L.brake(db, me, m) is True; m.meta = {"fwd": 5}
        card = lambda i: {"type": "post", "id": i}; db.add_all([M.ChatMsg(id=M.nid("m"), conv_id="cv_u1", sender=RIYA, kind="post", text="", ref=card(f"p{i}"), meta={"fwd": 1}, at=M.now_ms()) for i in range(6)]); db.flush(); new = M.ChatMsg(text="", ref=card("p_new"), meta={"fwd": 5})      # six different shared posts
        assert L.brake(db, me, new) is True; new.ref = {**card("p1"), "silent": True}
        with pytest.raises(Exception): L.brake(db, me, new)      # noqa: B017  the same post again
        with pytest.raises(Exception) as e: L.brake(db, me, m)      # passed on many times already: an eighth of the number
        assert e.value.status_code == 429; db.rollback()

def test_still_here_and_my_minutes_only_with_the_answer(client, riya, admin, on):
    from tests.test_calls_v2 import _answered
    from tests.test_v6 import recv_until, tok
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(u(client, 'u1'))}") as ws:
        _answered(rws, ws, "call_handy"); ws.send_json({"type": "call.answer", "callId": "call_handy", "sdp": "ans"}); recv_until(rws, "call.answer")
        def say(st): rws.send_json({"type": "call.state", "callId": "call_handy", "state": st}); return recv_until(ws, "call.state")["state"]
        assert say({"muted": True, "here": True, "mins": 10}) == {"muted": True}
        put(client, admin, "call-both-on-mute"); put(client, admin, "call-polite-ending"); assert say({"here": True, "mins": 10}) == {"here": True, "mins": 10} and say({"mins": 0}) == {"mins": 0}
        for x in (True, -1, 500, "9", None): assert say({"mins": x, "here": 1}) == {}
        rws.send_json({"type": "call.end", "callId": "call_handy"})

def test_a_first_hurried_payment_waits_and_a_known_person_does_not(client, riya, admin, on, monkeypatch):
    from app.config_resolver import BASE
    from app.routes_chat import open_dm
    monkeypatch.setitem(BASE["features"], "chatUpi", True); cache.clear()
    with SessionLocal() as db: cid = open_dm(db, db.get(M.User, RIYA), db.get(M.User, "usr_admin")).id; db.commit()
    assert client.put("/me/upi-id", json={"upiId": "riya.k@okaxis"}, headers=riya).status_code == 200
    ask = lambda: client.post(f"/conv/{cid}/upi-request", json={"amount": 5000, "note": "urgent"}, headers=riya).json()["ref"]["upiRequest"]["id"]; a = ask()
    see = lambda rid, who: {k: v for k, v in client.get(f"/upi-requests/{rid}", headers=who).json().items() if k in ("known", "wait")}
    assert see(a, admin) == {}      # off
    put(client, admin, "safe-slow-down-hold", num=20); assert see(a, admin) == {"known": False, "wait": 20} and see(a, riya) == {}      # only the one who pays is told
    assert client.post(f"/upi-requests/{a}/status", json={"status": "settled"}, headers=riya).status_code == 200; assert see(a, admin) == {}; b = ask(); assert see(b, admin) == {"known": False, "wait": 20}      # "settled" is only the asker's word
    assert client.get(f"/upi-requests/{b}/link", headers=admin).status_code == 200; c = ask(); assert see(b, admin)["known"] is False and see(c, admin)["known"] is False      # opened a moment ago: a small request first does not end the wait
    real = M.now_ms; monkeypatch.setattr(L.M, "now_ms", lambda: real() + 21 * 60_000); assert see(c, admin) == {"known": True, "wait": 20} and see(b, admin)["known"] is False
