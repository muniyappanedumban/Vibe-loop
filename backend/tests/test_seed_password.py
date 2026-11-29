"""Seed passwords: none in the repository, weak/retired refused, servers never reset, existing accounts untouched."""
import subprocess, sys, pathlib
import pytest
from app import models as M, seed, seed_password as SP, set_password as CMD
from app.db import SessionLocal
from app.security import verify_password

ROOT = pathlib.Path(__file__).resolve().parents[2]

LOCAL = "postgresql+psycopg://u:p@127.0.0.1:55493/test_x"
U = "postgresql+psycopg://u:p@"
BAD_URLS = [None, "", "  ", "not a url", "postgresql:///test_x", U + "db:5432/test_x", U + "10.0.0.5:5432/test_x", U + "localhost.example.com:5432/test_x", U + "127.0.0.1/test_x",
            # read differently by different parsers, or able to move the connection
            U + "127.0.0.1:55442/test@remote.example:5432", U + "127.0.0.1:55442/test@remote.example:5432/x", "postgresql+psycopg://u@127.0.0.1:1/@remote.example:5432/test",
            U + "127.0.0.1:1,remote.example:2/test", U + "127.0.0.1:55442/host=remote.example dbname=test", U + "127.0.0.1:55442/host%3Dremote.example", U + "127.0.0.1:55442/test%40remote.example",
            U + "127.0.0.1:55442\\@remote.example/test", U + "127.0.0.1:55442#@remote.example:5432/test", U + "127.0.0.1:55442/", U + "127.0.0.1:55442/a/b", U + "0.0.0.0:55442/test_x", "postgresql+psycopg://u:p%00@127.0.0.1:55442/test_x", "postgresql+psycopg://u%00:p@127.0.0.1:55442/test_x", "postgresql+psycopg://u:p%0A@127.0.0.1:55442/test_x", LOCAL + "?application_name=%00", U + "[::2]:55442/test_x",
            "postgresql+psycopg2://u:p@127.0.0.1:55442/test_x", "sqlite:///x.db", "mysql://u:p@127.0.0.1:55442/test_x"]
BAD_URLS += [LOCAL + "?" + q for q in ("host=10.0.0.5", "HOST=10.0.0.5", "hostaddr=10.0.0.5", "service=prod", "port=1", "dbname=x", "options=-c%20x", "passfile=/x", "sslmode=disable&sslmode=require", "", "x", "sslmode", "sslmode=")]
BAD_DB = [{"DATABASE_URL": x} if x is not None else {} for x in BAD_URLS] + [{"DATABASE_URL": LOCAL, k: "x"} for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR", "PGOPTIONS")]
@pytest.mark.parametrize("env", BAD_DB)
def test_reset_refuses_anything_not_clearly_on_this_machine(env):
    with pytest.raises(RuntimeError, match="drop every table") as e: SP.check(SP.generate(), True, {"ENV": "dev", **env})
    assert "u:p@" not in str(e.value)
    SP.check(SP.generate(), False, {"ENV": "dev", **env})      # seeding without a reset is not affected
@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_reset_is_allowed_on_this_machine(host): SP.check(SP.generate(), True, {"ENV": "dev", "DATABASE_URL": f"postgresql+psycopg://u:p@{host}:55493/test_x"})
def test_the_engine_itself_must_be_the_checked_address():
    from sqlalchemy.engine import make_url
    env = {"ENV": "dev", "DATABASE_URL": LOCAL}; SP.check(SP.generate(), True, env, make_url(LOCAL))
    for other in (LOCAL.replace("127.0.0.1", "10.0.0.5"), LOCAL.replace("55493", "5432"), LOCAL + "y", LOCAL + "?host=10.0.0.5", LOCAL.replace("u:p", "u:q")):
        with pytest.raises(RuntimeError, match="open connection"): SP.check(SP.generate(), True, env, make_url(other))
def test_what_comes_back_is_rebuilt_from_the_checked_parts():
    from app.db_address import local
    u, why = local(LOCAL + "?sslmode=disable", {}); assert why is None and (u.host, u.port, u.database, dict(u.query)) == ("127.0.0.1", 55493, "test_x", {"sslmode": "disable"})
    kw = u.get_dialect()().create_connect_args(u)[1]; assert kw["host"] == "127.0.0.1" and kw["port"] == 55493 and kw["dbname"] == "test_x"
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
@pytest.mark.parametrize("env", [{"ENV": "prod"}, {"ENV": "dev", "PUBLIC_API_URL": "https://api.example.com"}])
def test_a_server_never_drops_tables(env):
    with pytest.raises(RuntimeError, match="drop every table"): SP.check(SP.generate(), True, env)
def test_prod_needs_a_password():
    with pytest.raises(RuntimeError, match="without SEED_PASSWORD"): SP.check("", False, {"ENV": "prod"})
    with pytest.raises(RuntimeError): SP.check("short", False, {"ENV": "dev"})
    SP.check("", False, {"ENV": "dev"}); SP.check(SP.generate(), True, {"ENV": "dev", "PUBLIC_API_URL": "http://localhost:8000", "DATABASE_URL": LOCAL})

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
