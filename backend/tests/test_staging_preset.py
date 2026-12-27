"""The staging preset never runs on production, and never turns on money, cash or protected switches."""
import importlib.util
import os

SPEC = importlib.util.spec_from_file_location("staging_preset", os.path.join(os.path.dirname(__file__), "..", "scripts", "staging_preset.py"))
SP = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(SP)


def test_refuses_outside_dev_and_staging(monkeypatch, capsys):
    for env in ("prod", "production", "PROD", "live"):
        monkeypatch.setenv("ENV", env)
        assert SP.main(["--apply"]) == 2 and "refused" in capsys.readouterr().out
    monkeypatch.setenv("ENV", "staging"); assert SP.allowed_env()


def test_money_cash_and_protected_stay_off(client):
    from app.db import SessionLocal
    from app.feature_registry import META
    with SessionLocal() as db: on, kept = SP.plan(db)
    assert on and not set(on) & set(kept)
    for k in on:
        assert k in SP.ALWAYS or (META.get(k) or ("", "", "normal"))[2] not in SP.SKIP_KINDS, k
        assert not SP.SKIP_NAME.search(k), k
    assert {"rewardCash", "demoMode"} <= set(kept)


def test_english_only_and_the_old_preset_is_put_right_once(client, monkeypatch):
    """Owner, 13 Dec: other languages stay OFF until an admin turns them on; what an earlier preset turned on goes back OFF, once."""
    from sqlalchemy import delete
    from app import models as M
    from app.db import SessionLocal
    from app.routes_config import bump
    monkeypatch.setenv("ENV", "staging"); lang = ("languagePacks", "langDrafts", "pushInLanguage", "sealed", "sealedGroups")

    def features():
        with SessionLocal() as db: return (db.get(M.KV, ("config", "base")).value or {}).get("features") or {}

    def put(db, value):
        db.merge(M.KV(ns="config", key="base", value=value)); bump(db); db.commit()
    with SessionLocal() as db:
        on, kept = SP.plan(db); assert not set(lang) & set(on) and all(kept[k] == "English only" for k in lang[:3]) and all(kept[k] == "needs keys on every phone" for k in lang[3:])
        assert "travelOfflineMap" not in on and kept["travelOfflineMap"] == "map provider terms"
        assert not SP.NOT_READY & set(on) and SP.NOT_READY <= set(kept)      # every name is a real switch and stays OFF
        row = db.get(M.KV, ("config", "base")); first = dict(row.value) if row else None
        put(db, {**(first or {}), "features": {**((first or {}).get("features") or {}), **{k: True for k in lang}}})
    try:
        assert SP.main(["--apply"]) == 0 and all(features()[k] is False for k in lang)
        with SessionLocal() as db:      # an admin turns one on afterwards: the next preset leaves it
            v = dict(db.get(M.KV, ("config", "base")).value); put(db, {**v, "features": {**v["features"], "languagePacks": True}})
        assert SP.main(["--apply"]) == 0 and features()["languagePacks"] is True and features()["langDrafts"] is False
    finally:
        with SessionLocal() as db:
            db.execute(delete(M.KV).where(M.KV.ns == SP.NS))
            if first is None: db.execute(delete(M.KV).where(M.KV.ns == "config", M.KV.key == "base")); bump(db); db.commit()
            else: put(db, first)


def test_a_stop_that_is_on_is_told_and_never_taken_off(client, monkeypatch, capsys):
    from app import models as M
    from app.db import SessionLocal
    monkeypatch.setenv("ENV", "staging")
    with SessionLocal() as db:
        row = db.get(M.KV, ("kill", "ai_generation")); was = dict(row.value) if row else None
        db.merge(M.KV(ns="kill", key="ai_generation", value={"on": True})); db.commit()
    try:
        assert SP.main([]) == 0 and "'ai_generation' is ON" in capsys.readouterr().out
        with SessionLocal() as db: assert db.get(M.KV, ("kill", "ai_generation")).value == {"on": True}
    finally:
        with SessionLocal() as db:
            if was is None: db.delete(db.get(M.KV, ("kill", "ai_generation")))
            else: db.merge(M.KV(ns="kill", key="ai_generation", value=was))
            db.commit()
    assert SP.main([]) == 0 and "ai_generation" not in capsys.readouterr().out
