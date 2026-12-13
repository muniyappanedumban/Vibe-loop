"""41 decisions #36 (audit row 35): Pulse Score and Trust Horizon. OFF by default; admin-tuned; the feed is unchanged while off;
the author sees their own score only; the risk number is for security staff only."""
import pytest
from sqlalchemy import select
from app import models as M, pulse_score as PS
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys):
        for k in keys: monkeypatch.setitem(BASE["features"], k, True)
    return _on

def _post(author="usr_riya", **kw):
    with SessionLocal() as db:
        p = M.Post(author_id=author, kind="text", text="pulse test", **kw); db.add(p); db.commit(); return p.id


def test_score_and_stage_rules():
    cfg = PS.DEFAULTS; now = M.now_ms()
    p = M.Post(author_id="x", kind="text", text="t", at=now, views=0, shares=0)
    assert PS.pulse(p, {}, 0.0, now, cfg) == {"score": 20, "parts": {"engagement": 0, "completion": 0, "freshness": 100}}     # only freshness: 20 of 100
    hot = PS.pulse(p, {"reactions": 30, "comments": 10, "saves": 5}, 1.0, now, cfg); assert hot["score"] == 100 and hot["parts"]["engagement"] == 100
    old = M.Post(author_id="x", kind="text", text="t", at=now - 48 * 3_600_000, views=0, shares=0); assert PS.pulse(old, {}, 0.0, now, cfg)["parts"]["freshness"] == 25
    assert [PS.stage_of(s, cfg)["name"] for s in (0, 24, 25, 50, 75, 100)] == ["seed", "seed", "circle", "wider", "open", "open"]
    assert PS.stage_of(90, cfg, new_account=True)["name"] == "circle" and PS.stage_of(90, cfg, frozen=True)["name"] == "seed"

def test_off_by_default_and_feed_untouched(client, riya):
    assert BASE["features"]["pulseScore"] is False and BASE["features"]["trustHorizon"] is False
    pid = _post(); assert client.get(f"/posts/{pid}/pulse", headers=riya).status_code == 404
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); p = db.get(M.Post, pid); scored = [(1.0, p)]
        assert PS.apply(db, u, scored, {}, {}, M.now_ms()) is scored                                               # off: the same list back

def test_author_sees_own_score_admin_tunes_and_freezes(client, riya, admin, on):
    on("pulseScore"); pid = _post(); other = _post(author="u2")
    r = client.get(f"/posts/{pid}/pulse", headers=riya).json()
    assert r["score"] == 20 and r["stage"] == "seed" and r["frozen"] is False and "risk" not in str(r)
    assert client.get(f"/posts/{other}/pulse", headers=riya).status_code == 404                                    # not theirs
    assert client.get("/admin/pulse/config", headers=riya).status_code in (401, 403)
    assert client.put("/admin/pulse/config", headers=admin, json={"weights": {"likes": 5}}).status_code == 422
    assert client.put("/admin/pulse/config", headers=admin, json={"weights": {"engagement": 0, "completion": 0, "freshness": 0}}).status_code == 422
    assert client.put("/admin/pulse/config", headers=admin, json={"newAccountMaxStage": "nowhere"}).status_code == 422
    c = client.put("/admin/pulse/config", headers=admin, json={"weights": {"engagement": 0, "completion": 0, "freshness": 100}, "newAccountDays": 0}).json()
    assert c["weights"]["freshness"] == 100
    assert client.get(f"/posts/{pid}/pulse", headers=riya).json()["stage"] == "open"                               # fresh post, freshness only: 100
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); p = db.get(M.Post, pid); assert PS.apply(db, u, [(1.0, p)], {}, {}, M.now_ms())[0][0] == pytest.approx(1.2)
    assert client.post(f"/admin/pulse/posts/{pid}/freeze", headers=admin, json={"frozen": True, "reason": "no"}).status_code == 422
    assert client.post(f"/admin/pulse/posts/{pid}/freeze", headers=admin, json={"frozen": True, "reason": "looks coordinated"}).status_code == 200
    a = client.get(f"/admin/pulse/posts/{pid}", headers=admin).json(); assert a["frozen"] is True and a["stage"] == "seed" and a["freeze"]["reason"] == "looks coordinated"
    assert client.get(f"/posts/{pid}/pulse", headers=riya).json()["stage"] == "seed"
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); p = db.get(M.Post, pid); assert PS.apply(db, u, [(1.0, p)], {}, {}, M.now_ms())[0][0] == pytest.approx(0.8)
        assert db.scalar(select(M.Audit.id).where(M.Audit.action == "pulse.freeze").limit(1))
    assert client.post(f"/admin/pulse/posts/{pid}/freeze", headers=admin, json={"frozen": False, "reason": "checked, fine"}).status_code == 200
    assert client.get(f"/posts/{pid}/pulse", headers=riya).json()["frozen"] is False
    assert client.get("/feed/v2?mode=foryou", headers=riya).status_code == 200                                     # the feed still answers with it on

def test_new_account_cap(client, riya, on):
    on("pulseScore"); pid = _post()
    with SessionLocal() as db:
        db.merge(M.KV(ns="pulse", key="config", value={**PS.DEFAULTS, "weights": {"engagement": 0, "completion": 0, "freshness": 100}, "newAccountDays": 100000})); db.commit()
    r = client.get(f"/posts/{pid}/pulse", headers=riya).json(); assert r["score"] == 100 and r["stage"] == "circle" and r["newAccountCap"] is True

def test_trust_horizon_is_for_security_staff_and_holds_posts(client, riya, admin, on):
    assert client.get("/admin/trust-horizon/usr_riya", headers=admin).status_code == 404                           # off
    on("pulseScore", "trustHorizon")
    assert client.get("/admin/trust-horizon/usr_riya", headers=riya).status_code in (401, 403)
    h = client.get("/admin/trust-horizon/usr_riya", headers=admin).json()
    assert 0 <= h["risk"] <= 100 and h["band"] in ("low", "watch", "high") and h["risk"] == 100 - h["parts"]["trustScore"] and h["parts"]["openReports30d"] == 0
    pid = _post()
    with SessionLocal() as db:
        for i in range(3): db.add(M.Report(reporter_id="u2", target=pid, reason="spam"))
        db.commit()
    h2 = client.get("/admin/trust-horizon/usr_riya", headers=admin).json(); assert h2["parts"]["openReports30d"] == 3 and h2["risk"] == min(100, h["risk"] + 15)
    with SessionLocal() as db:
        db.merge(M.KV(ns="pulse", key="config", value={**PS.DEFAULTS, "freezeRisk": 1})); db.commit()
        from app.cache import cache; cache.clear() if hasattr(cache, "clear") else None
    a = client.get(f"/admin/pulse/posts/{pid}", headers=admin).json(); assert a["heldByAccount"] is True and a["stage"] == "seed"      # risk at the admin's level: held at the first stage
    assert client.get(f"/posts/{pid}/pulse", headers=riya).json()["stage"] == "seed"
    assert "risk" not in str(client.get(f"/posts/{pid}/pulse", headers=riya).json())                                # the person never sees the risk number
