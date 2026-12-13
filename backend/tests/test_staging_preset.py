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
