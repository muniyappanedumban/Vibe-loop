"""Orders that ring (features.shopRing OFF): rung once, stopped for everybody by the first answer, over by itself; nothing of the order leaves with the push."""
import pytest
from sqlalchemy import delete, select
from app import models as M, push as P, ring as R
from app.config_resolver import BASE
from app.db import SessionLocal

@pytest.fixture()
def out(client, monkeypatch):
    """What would go to Expo. Two phones of riya (one can ring), one iPhone of u2."""
    from app.cache import cache
    for k in ("shop", "shopRing", "push"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); sent = []
    monkeypatch.setattr(P, "_ask_expo", lambda db, msgs, *a: sent.extend(msgs) or [{"status": "ok", "id": "x"}] * len(msgs)); monkeypatch.setattr(P, "_submit", lambda f, *a: f(*a)); monkeypatch.setattr(P, "_later", lambda *a: None)
    monkeypatch.setattr("app.session_end.live", lambda db, u: list(db.scalars(select(M.PushToken).where(M.PushToken.user_id == u.id))))
    with SessionLocal() as db:
        db.execute(delete(M.KV).where(M.KV.ns == "ring")); db.execute(delete(M.PushToken))
        for t, u, p, c in (("ExponentPushToken[a]", "usr_riya", "android", ["orders_ring"]), ("ExponentPushToken[b]", "usr_riya", "android", None), ("ExponentPushToken[c]", "u2", "ios", ["orders_ring"])):
            db.add(M.PushToken(token=t, user_id=u, platform=p, provider="expo")); P._keep_caps(db, t, c)
        db.commit()
    yield sent
    with SessionLocal() as db: db.execute(delete(M.PushToken)); db.execute(delete(M.KV).where(M.KV.ns == "ring")); db.commit()

def begin(rid="j1", secs=60):
    with SessionLocal() as db: n = R.start(db, rid, ["usr_riya", "u2", "usr_riya"], "job", "DriverWork", {"id": rid, "name": "Anu, 7 Lake Road"}, secs); db.commit(); return n

def test_off_means_nothing_rings(client, riya, out, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "shopRing", False); cache.clear(); assert begin() == 0 and out == [] and client.get("/me/rings", headers=riya).json() == {"items": []}

def test_it_rings_once_without_a_name(client, riya, out):
    assert begin() == 2 and begin() == 0 and {m["to"][-2] for m in out} == {"a", "b", "c"}
    by = {m["to"][-2]: m for m in out}; assert by["a"]["channelId"] == "orders_ring" and by["a"]["sound"] == "ring.wav" and by["b"]["channelId"] == "account" and by["b"]["sound"] == "default"
    assert all(m["priority"] == "high" and m["data"]["ringId"] == "j1" and m["ttl"] <= 60 for m in out) and "Anu" not in str(out) and "Lake" not in str(out) and by["a"]["title"] == "LoopVib"
    assert [x["id"] for x in client.get("/me/rings", headers=riya).json()["items"]] == ["j1"]

def test_an_answer_stops_everybody_not_now_only_me(client, riya, out):
    begin("j1"); begin("j2"); out.clear()
    assert client.post("/me/rings/j1/quiet", headers=riya).status_code == 200 and [m["data"] for m in out] == [{"ringStop": "j1"}] and [m["to"][-2] for m in out] == ["a"]
    with SessionLocal() as db: assert db.get(M.KV, ("ring", "u2:j1")); R.stop(db, "j1"); R.stop(db, "j2"); db.commit(); assert not list(db.scalars(select(M.KV).where(M.KV.ns == "ring")))
    assert client.get("/me/rings", headers=riya).json()["items"] == [] and client.post("/me/rings/nothing/quiet", headers=riya).status_code == 200

def test_the_clock(client, riya, out, monkeypatch):
    begin(secs=60); out.clear(); now = M.now_ms(); monkeypatch.setattr(M, "now_ms", lambda: now + 31_000)
    with SessionLocal() as db: assert R.sweep(db) == 0 and [m["to"][-2] for m in out] == ["c"] and out[0]["collapseId"] == "ring-j1"; out.clear(); R.sweep(db); assert out == []      # an iPhone, every half minute
    monkeypatch.setattr(M, "now_ms", lambda: now + 61_000)
    with SessionLocal() as db: assert R.sweep(db) == 2 and [m["data"] for m in out] == [{"ringStop": "j1"}]

def test_nothing_rings_when_the_order_was_not_saved(client, out):
    with SessionLocal() as db: R.start(db, "j9", ["usr_riya"], "order", "ShopStoreOrders", {"id": "x"}, 60); db.rollback()
    assert out == []


@pytest.fixture()
def calls(out, monkeypatch):
    """A call from riya to u1, who is away: phone a can ring calls, phone b has an older app that only knows orders."""
    from app import realtime as RT
    from app.cache import cache
    for k in ("calls", "callRinging"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); monkeypatch.setattr(RT.hub, "online", lambda uid: False)
    with SessionLocal() as db:
        db.execute(delete(M.PushToken)); db.execute(delete(M.Call))
        for t, c in (("ExponentPushToken[a]", ["orders_ring", "calls_ring"]), ("ExponentPushToken[b]", ["orders_ring"])): db.add(M.PushToken(token=t, user_id="u1", platform="android", provider="expo")); P._keep_caps(db, t, c)
        w = db.get(M.User, "u1"); w.settings = {k: v for k, v in (w.settings or {}).items() if k != "hush"}; db.commit()
    from app import calls as C
    def say(who, **msg):
        with SessionLocal() as db: return C.handle(db, db.get(M.User, who), msg["type"], msg)
    return say

def _rung():
    with SessionLocal() as db: return [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == "ring"))]

def test_a_call_rings_a_phone_that_is_away_until_it_is_answered(client, out, calls):
    r = calls("usr_riya", type="call.invite", callId="ring_1", to="u1", media="audio", sdp="v=0"); assert r["type"] == "call.ringing" and _rung() == ["u1:ring_1"]
    by = {m["to"][-2]: m for m in out}; assert by["a"]["channelId"] == "calls_ring" and by["a"]["data"]["ringId"] == "ring_1" and by["a"]["data"]["kind"] == "call_invite" and by["a"]["ttl"] <= 60
    assert by["b"]["channelId"] == "calls" and "ringId" not in by["b"]["data"] and by["b"]["data"]["params"] == {"callId": "ring_1"} and "is calling" in by["b"]["title"]      # it would have said "New order"
    out.clear(); calls("u1", type="call.answer", callId="ring_1", sdp="v=0"); assert _rung() == [] and [m["data"] for m in out if "ringStop" in m["data"]] == [{"ringStop": "ring_1"}] * 2

@pytest.mark.parametrize("who,how", [("u1", "call.reject"), ("usr_riya", "call.end")])
def test_a_no_or_a_hang_up_stops_it(client, out, calls, who, how):
    calls("usr_riya", type="call.invite", callId="ring_2", to="u1", media="video", sdp="v=0"); out.clear(); calls(who, type=how, callId="ring_2"); assert _rung() == [] and {"ringStop": "ring_2"} in [m["data"] for m in out]

def test_without_the_switch_or_with_their_own_no_it_is_the_usual_notice(client, out, calls, monkeypatch):
    from app.cache import cache
    with SessionLocal() as db: w = db.get(M.User, "u1"); w.settings = {**(w.settings or {}), "hush": {"callParts": {"callRinging": False}}}; db.commit()
    calls("usr_riya", type="call.invite", callId="ring_3", to="u1", media="audio", sdp="v=0"); assert _rung() == [] and {m["channelId"] for m in out} == {"calls"} and not [m for m in out if "ringId" in m["data"]]
    with SessionLocal() as db: w = db.get(M.User, "u1"); w.settings = {k: v for k, v in w.settings.items() if k != "hush"}; db.commit()
    calls("usr_riya", type="call.end", callId="ring_3"); out.clear(); monkeypatch.setitem(BASE["features"], "callRinging", False); cache.clear()
    calls("usr_riya", type="call.invite", callId="ring_4", to="u1", media="audio", sdp="v=0"); assert _rung() == [] and out and not [m for m in out if "ringId" in m["data"]]
