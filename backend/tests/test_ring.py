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
