"""The staging owner login: never on production, never prints the password, creates then resets an owner account."""
import importlib.util
import os

from sqlalchemy import select

SPEC = importlib.util.spec_from_file_location("staging_owner", os.path.join(os.path.dirname(__file__), "..", "scripts", "staging_owner.py"))
SO = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(SO)
PW = "Stg-Owner-Pass-2026!x"


def test_refuses_outside_dev_and_staging(monkeypatch, capsys):
    monkeypatch.setenv("STAGING_OWNER_HANDLE", "@ownerstg"); monkeypatch.setenv("STAGING_OWNER_PASSWORD", PW)
    for env in ("prod", "production", "live"):
        monkeypatch.setenv("ENV", env)
        assert SO.main() == 2 and "refused" in capsys.readouterr().out


def test_creates_then_resets_an_owner_and_never_prints_the_password(monkeypatch, capsys, client):
    from app.db import SessionLocal
    from app import models as M
    from app.security import verify_password
    monkeypatch.setenv("ENV", "staging"); monkeypatch.setenv("STAGING_OWNER_HANDLE", "@ownerstg"); monkeypatch.setenv("STAGING_OWNER_PASSWORD", PW)
    assert SO.main() == 0 and PW not in capsys.readouterr().out
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.handle == "@ownerstg")); assert u.role == "owner" and verify_password(PW, u.password_hash)
    monkeypatch.setenv("STAGING_OWNER_PASSWORD", PW + "2")
    assert SO.main() == 0 and PW not in capsys.readouterr().out
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.handle == "@ownerstg")); assert verify_password(PW + "2", u.password_hash)
        assert db.scalar(select(M.Audit.id).where(M.Audit.actor == "system:staging_owner").limit(1))

    monkeypatch.setenv("STAGING_OWNER_PASSWORD", "short")
    assert SO.main() == 2
