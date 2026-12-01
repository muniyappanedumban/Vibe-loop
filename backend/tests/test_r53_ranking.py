"""R53 on the ONE ranking engine: location is one signal (weight 0 by default; admin switch + the person's own yes; coarse state only);
paid never enters organic ranking (the ranker reads no boost/ad/payment data, and a boosted post scores the same organically)."""
import ast, pathlib
import pytest
from app import config
from app import ranking as RK
from app.config_resolver import BASE


def test_the_ranker_reads_no_money_or_ad_data():
    src = pathlib.Path(RK.__file__).read_text()
    mods = {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    assert not mods & {"spark_boost", "models_ads", "routes_money", "ads_auction", "ledger", "pay_orders"}, mods
    assert RK.DEFAULTS["weights"]["location"] == 0.0 and BASE["features"]["locationDiscovery"] is False


def test_location_signal_needs_switch_and_consent(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.put("/me/discovery", headers=riya, json={"useLocation": True}).status_code == 403
    monkeypatch.setitem(BASE["features"], "locationDiscovery", True)
    assert client.put("/me/discovery", headers=riya, json={"useLocation": True, "state": "zz"}).status_code == 422
    assert client.put("/me/discovery", headers=riya, json={"useLocation": True, "state": "tn"}).json()["state"] == "TN"
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); ctx = RK.user_context(db, u)
        assert ctx["state"] == "TN"
        p = M.Post(id="x", author_id="u2", kind="thought", text="", at=M.now_ms())
        ctx["authorStates"] = {"u2": "TN"}; f = RK.features(p, ctx, {}, {}, M.now_ms(), RK.get_config(db)); assert f["location"] == 1.0
        ctx["authorStates"] = {"u2": "KA"}; assert RK.features(p, ctx, {}, {}, M.now_ms(), RK.get_config(db))["location"] == 0.0
    client.put("/me/discovery", headers=riya, json={"useLocation": False})
    with SessionLocal() as db: assert RK.user_context(db, db.get(M.User, "usr_riya"))["state"] == ""
