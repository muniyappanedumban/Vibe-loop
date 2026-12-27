"""Which views count for income (REST_23 V): server's clock, once a person, reasons, odd days wait for staff, no list of who watched. All OFF."""
import datetime as dt
import pytest
from sqlalchemy import delete, select
from app import view_quality as C, models as M
from app.activity import today
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_signals import PostView as V
from app.models_views import ViewDay as D, ViewMark as K
from tests.conftest import login

SET = {"minSec": 10, "share": None, "minLen": None, "againDays": 1, "liveMinSec": 60, "newDays": 1, "newShare": 100, "sameNet": 1000, "sameDevice": 1000, "dayNet": 1000, "dayDevice": 1000, "linkShare": 100, "jumpTimes": 1000, "jumpFrom": 1000, "jumpDays": 7}
Y = (dt.date.fromisoformat(today()) - dt.timedelta(days=1)).isoformat()

def setup(**k):
    with SessionLocal() as db: kv_put(db, C.NS, "rules", {"v": 1, "set": {**SET, **k}}); db.commit()

@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "qualifiedViews", True)
    with SessionLocal() as db:
        for t in (K, D, V): db.execute(delete(t))
        db.execute(delete(M.KV).where(M.KV.ns == C.NS)); db.commit()
    setup()

def video(pid, by="u5", **k):
    with SessionLocal() as db: db.merge(M.Post(**{**dict(id=pid, author_id=by, kind="motion", text=pid, audience="public", media_kind="video", media_url=f"/media/med_{pid}.mp4", at=M.now_ms()), **k})); db.commit()
def ping(c, w, pid, ms=10_000, src="feed"): r = c.post("/me/views", headers=w, json={"items": [{"postId": pid, "watchMs": ms, "source": src}]}); assert r.status_code == 200, r.text; return r.json()
def back(sec, table=V):
    with SessionLocal() as db: db.execute(table.__table__.update().values(last_at=table.last_at - sec * 1000)); db.commit()
def marks(pid):
    with SessionLocal() as db: return [(k.state, k.reason) for k in db.scalars(select(K).where(K.item_id == pid).order_by(K.id))]
def yesterday():
    with SessionLocal() as db: db.execute(V.__table__.update().values(day=Y)); db.execute(K.__table__.update().values(day=Y)); kv_put(db, C.NS, "mark", {"day": Y, "id": ""}); db.commit()
def day_done():
    with SessionLocal() as db: return C.close_day(db)
def one(pid, day=Y):
    with SessionLocal() as db: return db.get(D, (pid, day))

@pytest.fixture()
def other(client): return login(client, "u2@demo.vibeloop.app")


def test_off_by_default_keeps_nothing(client, riya, admin):
    assert BASE["features"]["qualifiedViews"] is False
    video("cv0"); ping(client, riya, "cv0", 60_000); assert marks("cv0") == [] and client.get("/me/counted-views", headers=riya).status_code == 404 and day_done() == 0

def test_the_servers_clock(client, riya, on):
    video("cv1"); ping(client, riya, "cv1", 5_000); ping(client, riya, "cv1", 600_000); assert marks("cv1") == []      # "ten minutes" a moment later
    back(20); ping(client, riya, "cv1", 20_000); assert marks("cv1") == [("ok", "")]
    back(20); ping(client, riya, "cv1", 20_000); assert len(marks("cv1")) == 1
    video("cv1a"); video("cv1b"); back(11); client.post("/me/views", headers=riya, json={"items": [{"postId": p, "watchMs": 11_000} for p in ("cv1a", "cv1b")]})
    assert len(marks("cv1a")) + len(marks("cv1b")) == 1      # eleven seconds aren't enough for two

def test_nothing_counts_before_every_rule_is_set(client, riya, on):
    setup(sameNet=None); video("cv2"); ping(client, riya, "cv2", 15_000); assert marks("cv2") == []
    with SessionLocal() as db: assert C.missing(C.rules(db), "video") == ["sameNet"]

def test_one_view_and_its_reason(client, on):
    with SessionLocal() as db:
        u, owner, day = db.get(M.User, "u2"), db.scalar(select(M.User).where(M.User.role == "owner")), today(); say = lambda v, ms=10_000, **k: C.decide(db, "video", "cvx", "u5", v, ms, day, **k)      # noqa: E731
        assert say(u) == ("ok", "") and say(u, 9_999) == ("short", "short") and say(None) == ("out", "account") and say(db.get(M.User, "u5")) == ("out", "own")
        assert say(owner) == ("out", "staff") and say(u, guests=["u2"]) == ("out", "guest")
        from app.spark_boost import BoostImpression, SparkBoost
        b = SparkBoost(target_kind="post", target_id="cvx", author_id="u5", kind="awarded", by="x", ends_at=1); db.add(b); db.flush(); db.add(BoostImpression(boost_id=b.id, viewer_id="u2", day=day, cost=0)); db.flush()
        assert say(u) == ("out", "promoted"); db.rollback()
        r = {**C.rules(db), "share": 50, "minLen": 5}
        assert C.decide(db, "video", "cvx", "u5", u, 10_000, day, 60_000, r) == ("short", "short") and C.decide(db, "video", "cvx", "u5", u, 30_000, day, 60_000, r) == ("ok", "")
        assert C.decide(db, "video", "cvx", "u5", u, 4_000, day, 4_000, r) == ("out", "too_short_video") and C.decide(db, "video", "cvx", "u5", u, 99_000, day, None, r) == ("short", "short")

def test_again_only_after_the_days(client, riya, on):
    video("cv3"); ping(client, riya, "cv3"); yesterday(); setup(againDays=7); back(20); ping(client, riya, "cv3"); assert marks("cv3") == [("ok", ""), ("out", "repeat")]

def test_cleared_history_changes_no_count(client, riya, other, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "library", True); video("cv4")
    ping(client, riya, "cv4"); gone = client.delete("/me/library/history", headers=riya); assert gone.status_code == 200
    ping(client, riya, "cv4"); ping(client, other, "cv4", 3_000); assert marks("cv4") == [("ok", "")]
    with SessionLocal() as db: k = db.scalar(select(K).where(K.item_id == "cv4")); me = client.get("/me", headers=riya).json()["id"]; assert me not in (k.viewer, k.net, k.dev) and C.viewer_key("cv4", me) != C.viewer_key("cv5", me)
    yesterday(); day_done(); d = one("cv4"); assert (d.seen, d.ok, d.ok_ms, d.out, d.state) == (2, 1, 10_000, {"short": 1}, "closed")
    assert day_done() == 0

def test_odd_days_wait_for_staff(client, riya, other, admin, on):
    setup(sameNet=1); video("cv6"); ping(client, riya, "cv6"); ping(client, other, "cv6"); yesterday(); day_done(); d = one("cv6")
    assert (d.state, d.ok, d.held, d.why) == ("held", 0, 2, ["same_address"])
    with SessionLocal() as db: assert C.days(db, "u5") == [] and C.totals(db, "u5", Y, Y)["waiting"] == 2
    u = f"/admin/counted-views/cv6/{Y}"; go = lambda w, count, note="looked at it": client.post(u, headers=w, json={"count": count, "note": note}).status_code      # noqa: E731
    assert go(riya, True) == 403 and go(admin, True, "x") == 422 and [x["id"] for x in client.get("/admin/counted-views", headers=admin).json()["items"]] == ["cv6"]
    assert go(admin, False) == 200 and (one("cv6").ok, one("cv6").out, one("cv6").held_ms) == (0, {"staff_decision": 2}, 20_000) and go(admin, False) == 409
    assert go(admin, True) == 200 and (one("cv6").ok, one("cv6").out, one("cv6").ok_ms, one("cv6").rev) == (2, {}, 20_000, 2) and go(admin, True) == 409
    with SessionLocal() as db: assert [d.item_id for d in C.days(db, "u5")] == ["cv6"] and db.scalar(select(M.Audit.id).where(M.Audit.action == "views.decide"))

def test_what_the_income_engine_gets(client, on):
    with SessionLocal() as db:
        for i, st, ok, out in (("cva", "closed", 4, {"repeat": 1}), ("cvb", "held", 0, {}), ("cvc", "closed", 2, {})): db.add(D(item_id=i, day=Y, kind="video", author_id="u5", seen=5, ok=ok, ok_ms=ok * 40_000, held=0 if ok else 5, held_ms=0, out=out, state=st, length_sec=30 if i == "cva" else 300))
        db.commit(); setup(longFrom=60); db.expire_all(); rows, left = C.qualified(db, ["u5"], Y)
        assert [(r["ref"], r["kind"], r["units"]) for r in rows] == [("cva", "short", 4), ("cva", "watch", 2), ("cvc", "long", 2), ("cvc", "watch", 1)] and left == [("u5", "cva", "repeat", 1)]
        assert C.qualified(db, ["u2"], Y) == ([], []) and C.changed(db, 0) == [] and {r["rev"] for r in rows} == {0} and rows[0]["event"] == f"viewday:cva:{Y}"

def test_jump_and_removed(client, riya, on):
    setup(jumpFrom=1, jumpTimes=2, jumpDays=1); video("cv7"); video("cv8"); ping(client, riya, "cv7"); back(20); ping(client, riya, "cv8")
    with SessionLocal() as db: r = C.rules(db); assert C.odd(db, "video", "cv7", "u5", today(), 1, r) == [] and C.odd(db, "video", "cv7", "u5", today(), 1, {**r, "jumpDays": 1, "jumpTimes": 1}) == ["jump"]; db.get(M.Post, "cv8").hidden = True; db.commit()
    yesterday(); day_done(); assert one("cv8").ok == 0 and one("cv8").out == {"removed": 1}

def test_live_is_counted_by_the_server(client, riya, on):
    with SessionLocal() as db:
        db.merge(M.LiveEvent(id="lcv", author_id="u5", title="t", at=M.now_ms(), hue=1, status="live", started_at=M.now_ms())); db.commit(); v, u, me = db.get(M.LiveEvent, "lcv"), db.get(M.User, "u2"), db.get(M.User, "u5")
        C.live_beat(db, v, me, []); C.live_beat(db, v, u, []); assert marks("lcv") == [("short", "short")]
        for _ in range(2): back(31, K); db.expire_all(); C.live_beat(db, v, u, [])
        assert marks("lcv") == [("ok", "")]; back(600, K); db.expire_all(); C.live_beat(db, v, u, []); v.status = "ended"; v.ended_at = M.now_ms(); db.commit()
    yesterday(); day_done(); d = one("lcv"); assert d.kind == "live" and d.ok == 1 and 60_000 <= d.ok_ms < 70_000

def test_rules_are_kept_with_a_reason(client, riya, admin, on):
    from app import makerchecker as MC
    u = "/admin/counted-views/rules"; put = lambda w, v, why="a new rule": client.put(u, headers=w, json={"values": v, "why": why})      # noqa: E731
    assert put(riya, {"minSec": 5}).status_code == 403 and [put(admin, *x).status_code for x in (({"minSec": 0},), ({"nope": 1},), ({"minSec": 5}, "x"), ({"minSec": 5}, "      "))] == [422] * 4
    r = put(admin, {"minSec": 5, "sameNet": None}); assert r.status_code == 202 and client.get(u, headers=admin).json()["rules"]["minSec"] == 10      # nothing changed yet
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin, json={}).status_code in (403, 409)      # never one's own
    with SessionLocal() as db:
        a = db.get(M.User, "u2"); p = {"values": {"minSec": 5, "sameNet": None}, "was": 1, "why": "a new rule"}; j = MC.EXECUTORS["views.rules"](db, p, a)
        assert j["rules"]["minSec"] == 5 and j["rules"]["v"] == 2 and j["missing"]["video"] == ["sameNet"] and j["before"][0]["changed"] == {"minSec": [10, 5], "sameNet": [1000, None]}
        with pytest.raises(Exception, match="since this was asked"): MC.EXECUTORS["views.rules"](db, p, a)

def test_many_small_videos_are_looked_at_together(client, riya, admin, on):
    setup(dayNet=2)
    for i in range(3): video(f"cvs{i}"); ping(client, riya, f"cvs{i}"); back(20)
    yesterday(); day_done(); assert {(one(f"cvs{i}").state, tuple(one(f"cvs{i}").why)) for i in range(3)} == {("held", ("same_address",))}
    r = client.post(f"/admin/counted-views/cvs0/{Y}", headers=admin, json={"count": True, "note": "a real fan", "day": True}); assert r.json()["with"] == 2 and sum(one(f"cvs{i}").ok for i in range(3)) == 3

def test_the_creators_own_numbers(client, riya, on):
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: db.add(D(item_id="cv9", day=Y, kind="video", author_id=me, seen=5, ok=3, ok_ms=30_000, held=0, held_ms=0, out={"repeat": 2})); db.commit()
    j = client.get("/me/counted-views", headers=riya).json(); assert (j["seen"], j["counted"], j["watchSec"], j["leftOut"]) == (5, 3, 30, {"repeat": 2}) and j["items"][0]["id"] == "cv9"

def test_posts_and_blinks_count_under_the_same_rules(client, riya, other, on, monkeypatch):
    """vibeloop10's check, 27 Dec: admin's rate for "post" and "story" earned nothing, since only video views were counted."""
    monkeypatch.setitem(BASE["features"], "storyViewers", True); me = client.get("/me", headers=riya).json()["id"]
    video("cp1", kind="photo", media_kind="photo", media_url="/media/med_cp1.jpg"); ping(client, riya, "cp1", 9_000); assert marks("cp1") == []
    back(10); ping(client, riya, "cp1", 10_000); assert marks("cp1") == [("ok", "")]      # ten seconds on the screen, by the server's clock
    with SessionLocal() as db: db.add(M.Spark(id="cps", author_id="u5", hue=1, text="t", expires_at=M.now_ms() + 9_000_000)); db.commit()
    see = lambda w: client.post("/sparks/cps/view", headers=w).status_code      # noqa: E731
    assert see(riya) == 200 and marks("cps") == [("ok", "")] and see(riya) == 200 and len(marks("cps")) == 1      # opened: counted, once a day
    with SessionLocal() as db:
        k = db.scalar(select(K).where(K.item_id == "cps")); assert me not in (k.viewer, k.net) and k.kind == "story" and db.get(M.SparkView, ("cps", me))
        assert C.decide(db, "story", "cps", "u5", db.get(M.User, "u5"), 0, today()) == ("out", "own") and C.decide(db, "post", "cp1", "u5", db.get(M.User, "u2"), 10_000, today(), None, {**C.rules(db), "share": 50}) == ("ok", "")
        assert C.missing({**C.rules(db), "minSec": None, "share": 50}, "post") == ["minSec"] and C.missing({**C.rules(db), "minSec": None, "share": 50}, "video") == []      # a post has no length: seconds are needed
    setup(minSec=None, share=50); video("cp2", kind="photo", media_kind="photo"); back(20); ping(client, riya, "cp2", 20_000); assert marks("cp2") == []      # and until they are typed, a post counts nothing
    with SessionLocal() as db: db.add(M.Spark(id="cps2", author_id="u5", hue=1, text="t", expires_at=M.now_ms() + 9_000_000)); db.commit()
    assert see(riya) == 200 and marks("cps2") == []
    setup(); yesterday(); day_done(); p, s = one("cp1"), one("cps"); assert (p.kind, p.ok, p.seen, p.length_sec, s.kind, s.ok, s.seen) == ("post", 1, 1, None, "story", 1, 1)
    with SessionLocal() as db: rows, _ = C.qualified(db, ["u5"], Y); assert sorted((r["ref"], r["kind"], r["units"]) for r in rows) == [("cp1", "post", 1), ("cps", "story", 1)]
    j = client.get("/me/counted-views", headers=riya).json(); assert j["counting"] == {"video": True, "post": True, "story": True, "live": True}

def test_watch_time_is_never_longer_than_the_video(client, riya, on):
    video("cvl")
    with SessionLocal() as db: db.merge(M.MediaFile(id="med_cvl", owner_id="u5", kind="video", mime="video/mp4", size=1, name="a", duration_sec=12, at=M.now_ms())); db.commit()
    ping(client, riya, "cvl"); back(30); ping(client, riya, "cvl", 30_000); assert marks("cvl") == [("ok", "")]; yesterday(); day_done(); assert one("cvl").ok_ms == 12_000
