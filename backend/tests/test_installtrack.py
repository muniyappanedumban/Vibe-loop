"""R170 InstallTrack: once per event, classed on our side, OFF twice over (switch + the product's own flag), counts only in reports."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_trust_safety import cfg


def _product(db, pid="dendo", tracking=True):
    from app.routes_app_family import live
    cur = live(db); cur["apps"] = {**cur["apps"], pid: {"name": pid, "enabled": False, "product": {"ownership": "platform", "status": "active", "installTracking": tracking}}}
    kv_put(db, "app_family", "live", cur); db.commit()


def test_off_once_and_classes(client, admin, monkeypatch):
    from app import installtrack as T, config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        _product(db)
        assert T.mark(db, "install", product_id="dendo", event_id="i1")["status"] == "off"                 # switch OFF
        cfg(client, admin, {"features": {"installTrack": True, "adsManager": True}}); db.info.pop(("vl_features", None), None)      # the switch is read once per session
        assert T.mark(db, "impression", product_id="dendo", event_id="x")["status"] == "ignored"         # the engine keeps those
        assert T.mark(db, "install", product_id="dendo", event_id="i1") == {"status": "kept", "class": "organic"}
        assert T.mark(db, "install", product_id="dendo", event_id="i1")["status"] == "duplicate"        # once
        assert T.mark(db, "first_open", product_id="dendo", event_id="i1")["status"] == "kept"           # another stage of the same install
        assert T.mark(db, "install", product_id="dendo", event_id="i2", campaign_id="c_none", seen=False)["class"] == "unattributed"
        assert T.mark(db, "install", product_id="dendo", event_id="i3", invalid=True)["class"] == "invalid"
        _product(db, "nxaride", tracking=False)
        assert T.mark(db, "install", product_id="nxaride", event_id="n1")["status"] == "off"            # the product's own flag
        db.commit()
        rows = {r["product"]: r for r in T.report(db, since=0, until=M.now_ms() + 1)}
        assert rows["dendo"]["stages"] == {"install": 3, "first_open": 1} and rows["dendo"]["classes"] == {"organic": 1, "unattributed": 1, "invalid": 1}
        assert "nxaride" not in rows


def test_a_minor_is_never_named_and_reports_need_analytics(client, riya, admin, monkeypatch):
    from app import installtrack as T, config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    cfg(client, admin, {"features": {"installTrack": True, "adsManager": True}})
    with SessionLocal() as db:
        _product(db); kid = db.get(M.User, "u2"); kid.profile = {**(kid.profile or {}), "teen": True}; db.commit()
        assert T.mark(db, "registration", product_id="dendo", event_id="r1", user_id="u2")["status"] == "kept"; db.commit()
        assert db.query(T.InstallEvent).filter_by(event_id="r1").one().user_id is None
    assert client.get("/admin/installtrack/report?since=0&until=9", headers=riya).status_code == 403
    assert client.get("/admin/installtrack/report?since=0&until=99999999999999", headers=admin).status_code == 400   # 400 days at most
    assert "measured" in client.get("/admin/installtrack/report?since=0&until=9", headers=admin).json()
