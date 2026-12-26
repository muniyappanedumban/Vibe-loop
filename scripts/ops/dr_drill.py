#!/usr/bin/env python3
"""EM-24-032 disaster-recovery drill on a throwaway local Postgres (never staging or production).

Measures what the DR doc lists as undrilled:
  1. Restore time at size: fills users/posts to --users/--posts, pg_dump -Fc, then
     scripts/ops/restore-test.sh (checksum -> restore into a fresh DB -> sanity counts), timing each step (= RTO, host intact).
  2. Bad-migration rollback: alembic downgrade -1 then upgrade head on the filled DB; row counts must be unchanged.
Prints one JSON line per step and a summary; exit 1 if any check fails.

  docker run -d --name vl-dr -e POSTGRES_PASSWORD=pw -p 127.0.0.1:55499:5432 postgres:16-alpine
  DR_ADMIN_URL=postgresql://postgres:pw@127.0.0.1:55499/postgres backend/.venv/bin/python scripts/ops/dr_drill.py
"""
import argparse, json, os, secrets, subprocess, sys, tempfile, time, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def out(**k): print(json.dumps(k), flush=True)

def target(environ):
    """(admin url, new database name, its url, environment for every child, why not). Address check: backend/app/db_address.py."""
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    from app import db_address as A
    u, why = A.local(environ.get("DR_ADMIN_URL"), environ, "DR_ADMIN_URL")
    if not why and u.port == 5432: why = "port 5432 is this computer's own Postgres, which can hold other projects: start a throwaway one on another port"
    if why: return None, None, None, None, why
    u = u.set(drivername="postgresql"); db = f"vl_dr_drill_{secrets.token_hex(8)}"; s = lambda x: x.render_as_string(hide_password=False)  # noqa: E731
    # the app and the Postgres tools read other addresses too (read replica, direct, PG*): none of them reaches a child process
    env = {k: v for k, v in environ.items() if not (k.startswith(("PG", "DATABASE_")) or k.endswith("DATABASE_URL") or k in ("DR_ADMIN_URL", "ADMIN_URL", "REDIS_URL"))}
    return s(u), db, s(u.set(database=db)), env, None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--users", type=int, default=20000); ap.add_argument("--posts", type=int, default=100000)
    ap.add_argument("--messages", type=int, default=300000); a = ap.parse_args()
    admin, db, url, env0, why = target(os.environ)
    if why: print(f"REFUSED: {why}"); return 2
    subprocess.run(["psql", admin, "-qc", f"CREATE DATABASE {db} ENCODING 'UTF8' TEMPLATE template0"], check=True, env=env0)   # a new random name: an existing database is never dropped
    try: return drill(a, admin, db, url, env0)
    finally: subprocess.run(["psql", admin, "-qc", f"DROP DATABASE IF EXISTS {db}"], env=env0)

def drill(a, admin, db, url, env0):
    env = {**env0, "DATABASE_URL": url.replace("postgresql://", "postgresql+psycopg://"), "ENV": "dev", "WORKER_MODE": "off"}
    be = os.path.join(ROOT, "backend"); py = sys.executable; ok = True
    t = time.time(); subprocess.run([py, "-m", "alembic", "upgrade", "head"], cwd=be, env=env, check=True, capture_output=True)
    out(step="migrate", seconds=round(time.time() - t, 1))
    fill = f"""
import time, random
from sqlalchemy import insert
from app.db import SessionLocal
from app import models as M
U, P = {a.users}, {a.posts}
now = int(time.time() * 1000)
with SessionLocal() as db:
    db.execute(insert(M.User), [dict(id=f"usr_dr{{i}}", email=f"dr{{i}}@drill.example", handle=f"@dr{{i}}", name=f"Drill {{i}}", role="user", password_hash="!x", hue=i % 360) for i in range(U)])
    for s in range(0, P, 20000):
        db.execute(insert(M.Post), [dict(id=f"p_dr{{i}}", author_id=f"usr_dr{{i % U}}", kind="thought", text=f"drill post {{i}} " * 4, at=now - i * 1000) for i in range(s, min(P, s + 20000))])
    db.commit()
print("filled")
"""
    t = time.time(); r = subprocess.run([py, "-c", fill], cwd=be, env=env, capture_output=True, text=True)
    if r.returncode: print(r.stderr[-1500:]); return 1
    q = lambda sql, u=url: subprocess.run(["psql", u, "-tAc", sql], capture_output=True, text=True, check=True, env=env0).stdout.strip()
    counts = {tb: int(q(f"select count(*) from {tb}")) for tb in ("users", "posts")}
    out(step="fill", seconds=round(time.time() - t, 1), **counts, db_mb=round(int(q(f"select pg_database_size('{db}')")) / 1e6, 1))
    with tempfile.TemporaryDirectory() as d:
        dump = os.path.join(d, "vibeloop-drill.dump")
        t = time.time(); subprocess.run(["pg_dump", "-Fc", "-f", dump, url], check=True, env=env0); dump_s = time.time() - t
        open(dump + ".sha256", "w").write(hashlib.sha256(open(dump, "rb").read()).hexdigest())
        out(step="backup", seconds=round(dump_s, 1), dump_mb=round(os.path.getsize(dump) / 1e6, 1))
        t = time.time(); r = subprocess.run([os.path.join(ROOT, "scripts/ops/restore-test.sh"), dump], env={**env0, "ADMIN_URL": admin}, capture_output=True, text=True)
        rs = time.time() - t; ok &= r.returncode == 0
        out(step="restore", seconds=round(rs, 1), ok=r.returncode == 0, detail=(r.stdout or r.stderr).strip()[-200:])
    # bad-migration rollback: one step down and back up, data intact
    head = q("select version_num from alembic_version")
    t = time.time(); d1 = subprocess.run([py, "-m", "alembic", "downgrade", "-1"], cwd=be, env=env, capture_output=True, text=True)
    prev = q("select version_num from alembic_version") if d1.returncode == 0 else None
    u1 = subprocess.run([py, "-m", "alembic", "upgrade", "head"], cwd=be, env=env, capture_output=True, text=True)
    after = {tb: int(q(f"select count(*) from {tb}")) for tb in ("users", "posts")}
    rb_ok = d1.returncode == 0 and u1.returncode == 0 and after == counts and q("select version_num from alembic_version") == head
    ok &= rb_ok
    out(step="migration_rollback", seconds=round(time.time() - t, 1), ok=rb_ok, head=head, downgraded_to=prev, counts_kept=after == counts,
        error=None if rb_ok else (d1.stderr or u1.stderr)[-300:])
    out(step="summary", ok=ok, rto_restore_s=round(rs, 1), backup_s=round(dump_s, 1))
    return 0 if ok else 1

if __name__ == "__main__": sys.exit(main())
