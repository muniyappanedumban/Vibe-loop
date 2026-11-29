"""Seed passwords: none in the repository, weak/retired refused, servers never reset, existing accounts untouched."""
import subprocess, sys, pathlib
import pytest
from app import models as M, seed, seed_password as SP, set_password as CMD
from app.db import SessionLocal
from app.security import verify_password

ROOT = pathlib.Path(__file__).resolve().parents[2]

def reset(env, engine=None):
    from sqlalchemy.engine import make_url
    SP.check(SP.generate(), True, {"ENV": "dev", **env}, make_url(engine or env["DATABASE_URL"]))
def U(port=55493, db="test_x"): return f"postgresql+psycopg://u:p@127.0.0.1:{port}/{db}"
@pytest.mark.parametrize("env", [{}, {"DATABASE_URL": "postgresql+psycopg://u:p@db:5432/test_x"}, {"DATABASE_URL": U() + "?port=5432"}, {"DATABASE_URL": "sqlite:///x"}, {"DATABASE_URL": U(), "PGHOST": "x"}])
def test_reset_uses_the_shared_address_check(env):      # all its cases: test_db_address
    with pytest.raises(RuntimeError, match="drop every table") as e: reset(env, U())
    assert "u:p" not in str(e.value)
@pytest.mark.parametrize("other", [U(5432), U(db="test_y"), U().replace("127.0.0.1", "10.0.0.5")])
def test_reset_refuses_when_the_engine_is_something_else(other):
    with pytest.raises(RuntimeError, match="open connection"): reset({"DATABASE_URL": U()}, other)
def test_reset_refuses_without_an_engine():
    with pytest.raises(RuntimeError): SP.check(SP.generate(), True, {"ENV": "dev", "DATABASE_URL": U()})
@pytest.mark.parametrize("db,ok,allowed", [("vibeloop", "vibeloop", False), ("nexa", "nexa", False), ("contest", "contest", False), ("vibeloop_test", None, False), ("vibeloop_test", "1", False), ("vibeloop_test", "VIBELOOP_TEST", False),
                                           ("vibeloop_test", "vibeloop_test ", False), ("vibeloop_test", "vibeloop_test", True), ("vibeloop_e2e", "vibeloop_e2e", True), ("dev-mine", "dev-mine", True)])
def test_port_5432_needs_the_exact_name_and_a_test_word(db, ok, allowed):
    env = {"DATABASE_URL": U(5432, db), **({"VIBELOOP_RESET_OK": ok} if ok else {})}
    if allowed: return reset(env)
    with pytest.raises(RuntimeError, match="5432"): reset(env)
def test_another_port_needs_neither(): reset({"DATABASE_URL": U(55493, "vibeloop")})
@pytest.mark.parametrize("env,refused", [({}, False), ({"ENV": "dev"}, False), ({"ENV": "dev", "PUBLIC_API_URL": "http://localhost:8787"}, False), ({"ENV": "staging"}, True), ({"ENV": "Production"}, True),
                                         ({"ENV": "prod"}, True), ({"ENV": "dev", "PUBLIC_API_URL": "https://api.example.com"}, True)])
def test_demo_accounts_are_not_added_on_a_server(env, refused):
    assert bool(SP.seed_problem(env)) is refused and SP.seed_problem({**env, "SEED_DEMO_ON_SERVER": "yes"}) is None and bool(SP.seed_problem({**env, "SEED_DEMO_ON_SERVER": "1"})) is refused
def test_an_empty_server_database_gets_nothing_not_even_tables(monkeypatch):
    import sqlalchemy as sa
    made = []; monkeypatch.setattr(sa.MetaData, "create_all", lambda *a, **k: made.append(1)); monkeypatch.setenv("ENV", "staging")
    class C:
        def __enter__(self): return self
        def __exit__(self, *a): pass
    class E:
        url = None
        def connect(self): return C()
    monkeypatch.setattr(seed, "engine", E()); monkeypatch.setattr(sa, "inspect", lambda c: type("I", (), {"has_table": lambda s, t: False})())
    with pytest.raises(RuntimeError, match="demo accounts"): seed.run()
    assert not made
def test_reset_refuses_before_touching_a_table(monkeypatch):
    import sqlalchemy as sa
    touched = []; monkeypatch.setattr(sa.MetaData, "drop_all", lambda *a, **k: touched.append(1)); monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(RuntimeError): seed.run(reset=True)
    assert not touched

@pytest.mark.parametrize("pw", ["", "   ", "short", "a" * 20, "x" * 13])
def test_weak_is_refused(pw): assert SP.problem(pw)
def test_retired_is_refused(monkeypatch):
    import hashlib; pw = "pretend-retired-password"; assert SP.problem(pw) is None
    monkeypatch.setitem(SP.RETIRED, hashlib.sha256(pw.encode()).hexdigest(), len(pw)); assert "published" in SP.problem(pw)
def test_generated_ones_are_strong_and_different(): a, b = SP.generate(), SP.generate(); assert a != b and SP.problem(a) is None
@pytest.mark.parametrize("env", [{"ENV": "prod"}, {"ENV": "staging"}, {"ENV": "Production"}, {"ENV": "dev", "PUBLIC_API_URL": "https://api.example.com"}])
def test_a_server_never_drops_tables(env):
    with pytest.raises(RuntimeError, match="drop every table"): SP.check(SP.generate(), True, env)
def test_prod_needs_a_password():
    with pytest.raises(RuntimeError, match="without SEED_PASSWORD"): SP.check("", False, {"ENV": "prod"})
    with pytest.raises(RuntimeError): SP.check("short", False, {"ENV": "dev"})
    SP.check("", False, {"ENV": "dev"}); SP.check(SP.generate(), True, {"ENV": "dev", "PUBLIC_API_URL": "http://localhost:8000", "DATABASE_URL": U()}, __import__("sqlalchemy").engine.make_url(U()))

def test_without_a_password_every_account_differs_and_nothing_is_printed(client, monkeypatch, capsys):
    made = []; real = SP.generate; monkeypatch.setattr(SP, "generate", lambda: made.append(real()) or made[-1]); monkeypatch.setattr(seed, "DEMO_PASSWORD", "")
    seed.run(reset=True); out = capsys.readouterr(); db = SessionLocal()
    hs = [u.password_hash for u in db.query(M.User) if u.password_hash.startswith("pbkdf2$")]; db.close()
    assert len(hs) >= 8 and len(set(hs)) == len(hs) and len(set(made)) == len(made) >= 8
    assert not any(p in out.out + out.err for p in made)

def test_seeding_again_leaves_existing_passwords_alone(client):
    db = SessionLocal(); u = db.get(M.User, "usr_admin"); u.password_hash = "mine"; db.commit(); seed.run(); db.expire_all()
    assert db.get(M.User, "usr_admin").password_hash == "mine"; db.close()

def test_set_password_signs_out_everywhere_and_audits_without_it(client, admin):
    assert client.get("/me", headers=admin).status_code == 200
    old, new = seed.DEMO_PASSWORD, SP.generate(); db = SessionLocal(); CMD.set_password(db, "@vibeloop.staff", new)
    rows = db.query(M.Audit).filter(M.Audit.action == "account.password_set").all(); db.close()
    assert client.get("/me", headers=admin).status_code == 401
    L = lambda p: client.post("/auth/login", json={"email": "admin@vibeloop.app", "password": p}).status_code
    assert L(old) == 401 and L(new) == 200 and len(rows) == 1 and new not in rows[0].detail

@pytest.mark.parametrize("handle,pw", [("@vibeloop.staff", "short"), ("@nobody.here", None)])
def test_set_password_refuses_and_changes_nothing(client, handle, pw):
    db = SessionLocal(); before = db.get(M.User, "usr_admin").password_hash
    with pytest.raises(ValueError): CMD.set_password(db, handle, pw or SP.generate())
    db.rollback(); assert db.get(M.User, "usr_admin").password_hash == before; db.close()

def test_the_command_never_takes_a_password_as_an_argument(): assert CMD.main(["@vibeloop.staff", SP.generate()]) == 2

def test_checker_finds_a_planted_value_and_never_prints_it(tmp_path):
    import hashlib, shutil; pw = "pretend-retired-password"; (tmp_path / "scripts").mkdir(); (tmp_path / "backend/app").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/check_old_secrets.py", tmp_path / "scripts"); s = (ROOT / "backend/app/seed_password.py").read_text()
    (tmp_path / "backend/app/seed_password.py").write_text(s + f"\nRETIRED['{hashlib.sha256(pw.encode()).hexdigest()}'] = {len(pw)}\n")
    (tmp_path / "a.txt").write_text("ok\n"); (tmp_path / "b.txt").write_text(f"ok\nx={pw}y\n")
    R = lambda *f: subprocess.run([sys.executable, str(tmp_path / "scripts/check_old_secrets.py"), *f], capture_output=True, text=True)
    assert R("a.txt").returncode == 0 and R("missing.txt").returncode == 2
    r = R("a.txt", "b.txt"); assert r.returncode == 1 and "b.txt:2" in r.stdout and pw not in r.stdout + r.stderr
def test_repository_is_clean(): assert subprocess.run([sys.executable, str(ROOT / "scripts/check_old_secrets.py")], capture_output=True).returncode == 0

def test_set_password_revokes_sessions_and_deletes_nothing(client, admin):
    """Sessions and audit rows are evidence: they stay, with the time they were revoked; earlier revocations keep theirs."""
    db = SessionLocal(); db.add(M.AuthSession(id="old1", user_id="usr_admin", device_id="d", ip="1.2.3.4", revoked_at=111)); db.commit()
    snap = lambda m: {x.id: x for x in db.query(m)}
    s0 = {k: (v.user_id, v.device_id, v.ip, v.created_at, v.last_seen) for k, v in snap(M.AuthSession).items()}; a0 = set(snap(M.Audit))
    CMD.set_password(db, "@vibeloop.staff", SP.generate()); db.expire_all(); s1 = snap(M.AuthSession)
    assert {k: (v.user_id, v.device_id, v.ip, v.created_at, v.last_seen) for k, v in s1.items()} == s0 and a0 <= set(snap(M.Audit))
    mine = [v for v in s1.values() if v.user_id == "usr_admin"]; assert len(mine) >= 2 and all(v.revoked_at for v in mine) and s1["old1"].revoked_at == 111
    db.close()
def test_set_password_leaves_other_accounts_signed_in(client, admin, riya):
    db = SessionLocal(); CMD.set_password(db, "@vibeloop.staff", SP.generate()); db.close(); assert client.get("/me", headers=riya).status_code == 200
