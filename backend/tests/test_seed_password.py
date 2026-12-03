"""No seed password in the repository; demo accounts only on a database that is clearly on this machine; the server command."""
import pathlib, subprocess, sys
import pytest
from sqlalchemy.engine import make_url
from app import models as M, seed, seed_password as SP, set_password as CMD
from app.db import SessionLocal

ROOT = pathlib.Path(__file__).resolve().parents[2]
def U(port=55493, db="test_x", host="127.0.0.1"): return f"postgresql+psycopg://u:p@{host}:{port}/{db}"
def no(env, reset=False, engine=None): return SP.refusal(env, make_url(engine or env.get("DATABASE_URL") or U()), reset)


@pytest.mark.parametrize("reset", [False, True])
@pytest.mark.parametrize("env", [{}, {"DATABASE_URL": U(host="10.0.0.5")}, {"DATABASE_URL": U(host="db")}, {"DATABASE_URL": U(), "ENV": "prod"}, {"DATABASE_URL": U(), "ENV": "staging"},
                                 {"DATABASE_URL": U(), "ENV": "dev", "PUBLIC_API_URL": "https://api.example.com"}, {"DATABASE_URL": U(5432, "vibeloop"), "ENV": "dev"}, {"DATABASE_URL": U(), "PGHOST": "x"}])
def test_not_clearly_local_is_refused(env, reset): why = no(env, reset); assert why and "u:p" not in why and "10.0.0.5" not in why


def test_local_ones_are_fine():
    assert no({"DATABASE_URL": U()}) is None and no({"DATABASE_URL": U()}, True) is None and no({"DATABASE_URL": U(5432, "vibeloop_e2e")}) is None
    assert no({"DATABASE_URL": U(5432, "vibeloop_test")}, True) and no({"DATABASE_URL": U(5432, "vibeloop_test"), "VIBELOOP_TEST_DB_OK": "1"}, True) is None
    assert no({"DATABASE_URL": U()}, engine=U(db="test_y")) and SP.refusal({"DATABASE_URL": U()}, None, False)      # the engine is something else, or unknown


def test_the_flag_adds_accounts_but_never_drops_tables():
    e = {"DATABASE_URL": U(host="db"), "SEED_DEMO_ON_SERVER": "yes"}; assert no(e) is None and no(e, True) and no({**e, "SEED_DEMO_ON_SERVER": "1"}) and "production" in no({**e, "ENV": "prod"})


def test_a_refused_run_touches_nothing(client, monkeypatch):
    import sqlalchemy as sa
    made = []; monkeypatch.setattr(sa.MetaData, "create_all", lambda *a, **k: made.append(1)); monkeypatch.setattr(sa.MetaData, "drop_all", lambda *a, **k: made.append(1))
    monkeypatch.setattr(SP, "refusal", lambda *a: "this looks like a server")
    with pytest.raises(RuntimeError, match="drop every table"): seed.run(reset=True)
    seed.run(); assert not made      # seeded already: left alone, as a restart expects


@pytest.mark.parametrize("pw", ["", "   ", "short", "a" * 20, "x" * 13])
def test_weak_is_refused(pw): assert SP.problem(pw)
def test_generated_ones_are_strong_and_different(): a, b = SP.generate(), SP.generate(); assert a != b and SP.problem(a) is None
def test_repository_is_clean(): assert subprocess.run([sys.executable, str(ROOT / "scripts/check_old_secrets.py")], capture_output=True).returncode == 0


def test_the_server_command(client, admin):
    old, new = seed.DEMO_PASSWORD, SP.generate()
    with SessionLocal() as db:
        with pytest.raises(ValueError): CMD.set_password(db, "@vibeloop.staff", "short")
        db.rollback(); CMD.set_password(db, "@vibeloop.staff", new); rows = [a.detail for a in db.query(M.Audit).filter(M.Audit.action == "account.password_set")]
    assert client.get("/me", headers=admin).status_code == 401 and len(rows) == 1 and new not in rows[0]
    sign_in = lambda p: client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": p}).status_code  # noqa: E731
    assert sign_in(old) == 401 and sign_in(new) == 200 and CMD.main(["@vibeloop.staff", new]) == 2      # never as an argument
