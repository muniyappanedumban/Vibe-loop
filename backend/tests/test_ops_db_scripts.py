"""The two scripts that DROP databases touch only a database they just created. Stand-ins replace psql & co.: no database is used."""
import hashlib, importlib.util, os, pathlib, subprocess, sys, tempfile, types
import pytest

OPS = pathlib.Path(__file__).resolve().parents[2] / "scripts/ops"
BASH = [b for b in ("/bin/bash", "/opt/homebrew/bin/bash", "/usr/bin/bash") if os.path.exists(b)]
PSQL = r'''#!/bin/bash
echo "psql|$1|$3$2" >> "$LOG"
case "$*" in
 *rows_of_each*) cat >/dev/null; printf "%b\\n" "${ARRIVED:-public.posts|0\\npublic.users|3}";;
 *ON_ERROR_STOP*) cat >/dev/null; [ -n "$SQL_FAILS" ] && exit 3; exit 0;;
 *"CREATE DATABASE"*) [ -n "$CREATE_FAILS" ] && exit 1; exit 0;;
 *current_database*) n="${1##*/}"; n="${n%%\?*}"; echo "${LANDS_IN:-$n}:${TABLES:-0}";;
 *"count(*) from users"*) echo "${USERS:-3}";;
 *alembic_version*) echo abc;;
 *server_version_num*) echo "${SERVER_VERSION:-160004}";;
 *) echo 1;;
esac'''


def run(url, bash=None, **env):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d); log = d / "log"; log.write_text(""); (d / "vibeloop-1.dump").write_text("x"); (d / "vibeloop-1.dump.sha256").write_text(env.pop("SHA", hashlib.sha256(b"x").hexdigest())); b = d / "bin"; b.mkdir()
        for n, t in (("psql", PSQL), ("pg_restore", '#!/bin/bash\necho "pg_restore|$*" >> "$LOG"\n[ -n "$NO_TABLES" ] || printf "COPY public.users (id) FROM stdin;\\na\\nCOPY public.x (id) FROM stdin;\\nc\\n\\\\.\\nCOPY public.posts (id) FROM stdin;\\n\\\\.\\n"\n[ -z "$RESTORE_FAILS" ]\n')): (b / n).write_text(t); (b / n).chmod(0o755)
        r = subprocess.run([bash or BASH[0], str(OPS / "restore-test.sh"), str(d / "vibeloop-1.dump")], capture_output=True, text=True, env={"PATH": f"{b}:/usr/bin:/bin", "LOG": str(log), "ADMIN_URL": url, **env})
        return r, [x for x in log.read_text().splitlines() if x]

def created(log): return [x.split("CREATE DATABASE ")[1].split()[0].removesuffix("-qc") for x in log if "CREATE DATABASE" in x]
def dropped(log): return [x.split("IF EXISTS ")[1].split()[0].removesuffix("-qc") for x in log if "DROP DATABASE" in x]


@pytest.mark.parametrize("bash", BASH)
@pytest.mark.parametrize("url", ["postgresql://u:p@db:5432/postgres", "postgres://u:p%40x@10.0.0.5/postgres", "postgresql://u@[::1]:5432/postgres", "postgresql://rds.example.com:5432/postgres?sslmode=require"])
def test_a_real_server_still_works_and_only_the_new_database_is_dropped(bash, url):
    r, log = run(url, bash); assert r.returncode == 0 and "restore ok" in r.stdout, r.stdout + r.stderr
    c, d = created(log), dropped(log); assert len(c) == 1 and c == d and c[0].startswith("vibeloop_restore_test_") and len(c[0]) == 38
    rest = [x for x in log if x.startswith("pg_restore")]; assert len(rest) == 1 and "--file=-" in rest[0]      # the SQL goes to psql, into the new database only
    into = [x for x in log if "ON_ERROR_STOP=1" in x]; assert len(into) == 1 and into[0].split("|")[1] == url.rsplit("/", 1)[0] + "/" + c[0] + ("?sslmode=require" if "sslmode" in url else "")
    assert created(run(url, bash)[1]) != c

@pytest.mark.parametrize("url", ["", "x", "postgresql://u:p@h", "postgresql://u:p@h/", "postgresql://u:p@h/a/b", "postgresql://u:p@h/postgres?dbname=vibeloop", "postgresql://u:p@h/postgres?sslmode=require&dbname=x", "postgresql://u:p@h/postgres?host=x",
                                 "postgresql://u:p@h,h2/postgres", "postgresql://u:p@a@b/postgres", "postgresql://u:p@h/postgres?service=x", "postgresql://u:p@h/post gres", "postgresql://u:p@h/postgres\n", "host=h dbname=postgres", "postgresql://u:p@h/postgres?sslrootcert=/a/b"])
def test_an_address_that_could_mean_something_else_runs_nothing(url):
    r, log = run(url); assert r.returncode != 0 and log == [] and "u:p" not in r.stdout + r.stderr

@pytest.mark.parametrize("env", [{"LANDS_IN": "vibeloop"}, {"TABLES": "140"}, {"LANDS_IN": " "}])
def test_if_the_connection_lands_elsewhere_nothing_is_restored(env):
    r, log = run("postgresql://u:p@h:5432/postgres", **env); assert r.returncode == 6 and not [x for x in log if x.startswith("pg_restore")] and dropped(log) == created(log)

def test_the_checksum_file_may_name_the_dump_and_a_wrong_one_stops_it():
    h = hashlib.sha256(b"x").hexdigest(); url = "postgresql://u:p@h:5432/postgres"
    assert run(url, SHA=f"{h}  vibeloop-1.dump\n")[0].returncode == 0      # how production's backups were written until Dec 2026
    r, log = run(url, SHA="0" * 64); assert r.returncode == 3 and log == []

def test_if_the_name_exists_nothing_is_restored_or_dropped():
    r, log = run("postgresql://u:p@h:5432/postgres", CREATE_FAILS="1"); assert r.returncode != 0 and dropped(log) == [] and not [x for x in log if x.startswith("pg_restore")]

def test_a_failed_restore_still_drops_only_its_own_and_fails():
    for env in ({"RESTORE_FAILS": "1"}, {"SQL_FAILS": "1"}, {"USERS": "0"}):      # SQL_FAILS: a statement of the dump fails on the server
        r, log = run("postgresql://u:p@h:5432/postgres", **env); assert r.returncode != 0 and dropped(log) == created(log) and len(created(log)) == 1


def drill():
    s = importlib.util.spec_from_file_location("dr_drill", OPS / "dr_drill.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

OK = "postgresql://postgres:pw@127.0.0.1:55499/postgres"
@pytest.mark.parametrize("url", [None, "", "postgresql://u:p@db:55499/postgres", "postgresql://u:p@10.0.0.5:55499/localhost", "postgresql://localhost:p@remote.example:55499/postgres", "postgresql://u:127.0.0.1@remote.example:55499/postgres",
                                 "postgresql://u:p@localhost.example.com:55499/postgres", "postgresql://u:p@127.0.0.1:5432/postgres", "postgresql://u:p@127.0.0.1/postgres", OK + "?host=10.0.0.5", "postgresql://u:p%00@127.0.0.1:55499/postgres"])
def test_the_drill_refuses_before_running_anything(url, monkeypatch):
    m = drill(); ran = []; monkeypatch.setattr(m, "subprocess", types.SimpleNamespace(run=lambda *a, **k: ran.append(a)))
    monkeypatch.setattr(sys, "argv", ["dr_drill.py"]); monkeypatch.delenv("DR_ADMIN_URL", raising=False)
    if url is not None: monkeypatch.setenv("DR_ADMIN_URL", url)
    assert m.main() == 2 and ran == []

def test_the_drill_creates_a_new_name_and_drops_only_that_even_when_it_fails(monkeypatch):
    m = drill(); ran = []
    def run_(cmd, **k): ran.append((cmd, k.get("env"))); return types.SimpleNamespace(returncode=1, stderr="x", stdout="") if cmd[0] == "psql" else (_ for _ in ()).throw(RuntimeError("stop"))
    monkeypatch.setattr(m, "subprocess", types.SimpleNamespace(run=run_)); monkeypatch.setattr(sys, "argv", ["dr_drill.py"]); monkeypatch.setenv("DR_ADMIN_URL", OK)
    for k, v in {"DATABASE_URL": "postgresql://real/x", "DATABASE_READ_URL": "postgresql://real/x", "MIGRATE_DATABASE_URL": "postgresql://real/x", "REDIS_URL": "redis://real"}.items(): monkeypatch.setenv(k, v)
    with pytest.raises(RuntimeError): m.main()
    sql = [c[-1] for c, _ in ran if c[0] == "psql"]; name = sql[0].removeprefix("CREATE DATABASE ").split()[0]; assert sql == [f"CREATE DATABASE {name} ENCODING 'UTF8' TEMPLATE template0", f"DROP DATABASE IF EXISTS {name}"] and len(name) == 28
    for c, e in ran:
        assert e is not None and "real" not in str({k: v for k, v in e.items() if "URL" in k}) and set(k for k in e if k.startswith(("PG", "DATABASE_"))) <= {"DATABASE_URL"}
    assert m.target(dict(os.environ))[1] != name

def test_every_table_must_have_the_rows_of_the_copy():
    url = "postgresql://u:p@h:5432/postgres"; r, _ = run(url); assert r.returncode == 0 and "same rows in all 2 tables, 3 rows" in r.stdout, r.stdout + r.stderr      # a person's text that looks like the start of a table is a row
    for arrived in ("public.posts|0\\npublic.users|2", "public.users|3", "public.posts|1\\npublic.users|3"):
        r, log = run(url, ARRIVED=arrived); assert r.returncode == 8 and "ROWS DIFFER" in r.stdout and dropped(log) == created(log) and len(created(log)) == 1
    r, log = run(url, NO_TABLES="1"); assert r.returncode == 7 and dropped(log) == created(log)
