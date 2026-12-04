"""R72 slice 4: brand drop alerts and following an info page (features.dropAlerts, pageFollow; OFF). Each alert goes out once."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def _sent(monkeypatch):
    got = []
    from app import routes_addons
    monkeypatch.setattr(routes_addons, "push", lambda uid, title, body, route, params=None, must=False: got.append((uid, title, route)))
    return got


def test_drop_alerts_once_and_only_while_on(client, admin, riya, monkeypatch):
    from app import config, follow_alerts as F
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); got = _sent(monkeypatch)
    b = client.post("/admin/brands", json={"name": "Alert Store", "ownership": "own"}, headers=admin).json()
    assert client.post(f"/brands/{b['id']}/drop-alerts", headers=riya).status_code == 404       # OFF
    for k in ("brandDrops", "dropAlerts"): monkeypatch.setitem(BASE["features"], k, True)
    assert client.post(f"/brands/{b['id']}/drop-alerts", headers=riya).json() == {"on": True}
    assert client.get(f"/brands/{b['id']}/drop-alerts", headers=riya).json() == {"on": True}
    assert client.post("/brands/nope/drop-alerts", headers=riya).status_code == 404
    later = client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Soon", "launchAt": M.now_ms() + 86_400_000}, headers=admin).json()
    client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Now"}, headers=admin)
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: F.tick(db)
    assert [g for g in got if g[0] == me] == [(me, "New from Alert Store", "BrandPage")]
    with SessionLocal() as db: F.tick(db)
    assert len([g for g in got if g[0] == me]) == 1              # told once; the scheduled one waits for its time
    assert later["state"] == "scheduled"
    assert client.delete(f"/brands/{b['id']}/drop-alerts", headers=riya).json() == {"on": False}


def test_page_follow_tells_about_a_new_version_only(client, riya, monkeypatch):
    from app import config, follow_alerts as F
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); got = _sent(monkeypatch)
    with SessionLocal() as db:
        db.merge(M.Page(slug="r72-rules", title="Rules", body="v1", published=True, version=1)); db.commit()
    assert client.post("/pages/r72-rules/follow", headers=riya).status_code == 404       # OFF
    monkeypatch.setitem(BASE["features"], "pageFollow", True)
    assert client.post("/pages/r72-rules/follow", headers=riya).json() == {"on": True}
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: F.tick(db)
    assert not [g for g in got if g[0] == me]                     # nothing new since following
    with SessionLocal() as db:
        p = db.get(M.Page, "r72-rules"); p.version = 2; db.commit(); F.tick(db); F.tick(db)
    assert [g for g in got if g[0] == me] == [(me, "A page you follow changed", "PageView")]
    assert client.post("/pages/not-there/follow", headers=riya).status_code == 404


def test_a_long_slug_is_refused_not_a_crash(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "pageFollow", True)
    with SessionLocal() as db: db.merge(M.Page(slug="r72-" + "x" * 50, title="Long", body="b", published=True, version=1)); db.commit()
    assert client.post("/pages/r72-" + "x" * 50 + "/follow", headers=riya).status_code == 400


def test_a_big_audience_goes_out_over_several_ticks_once_each(client, admin, monkeypatch):
    from app import config, follow_alerts as F
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); got = _sent(monkeypatch)
    monkeypatch.setattr(F, "PER_TICK", 2); monkeypatch.setattr(F, "BATCH", 2)
    for k in ("brandDrops", "dropAlerts"): monkeypatch.setitem(BASE["features"], k, True)
    b = client.post("/admin/brands", json={"name": "Big Store", "ownership": "own"}, headers=admin).json()
    with SessionLocal() as db:
        ids = [u.id for u in db.query(M.User).filter(M.User.suspended.is_(False)).order_by(M.User.id).limit(5)]
        for i in ids: db.merge(M.Edge(user_id=i, kind="dropalert", target=b["id"]))
        db.commit()
    client.post(f"/admin/brands/{b['id']}/drops", json={"title": "Now"}, headers=admin)
    for _ in range(4):
        with SessionLocal() as db: F.tick(db)
    mine = [g[0] for g in got if g[1] == "New from Big Store"]
    assert sorted(mine) == sorted(i for i in ids if i in mine) and len(mine) == len(set(mine)) and len(mine) >= 4
