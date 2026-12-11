"""Scale seed for query plans and load checks (bg vibeloop8, R185 performance). DEV/TEST ONLY: fake data, built from the ORM models.

  VIBELOOP_SEED_OK=1 DATABASE_URL=postgresql+psycopg://user@127.0.0.1:PORT/<name> python -m scripts.seed_scale --users 10000 --posts 50000 --messages 100000

Refuses unless: VIBELOOP_SEED_OK=1, the host is localhost/127.0.0.1, and the database name contains 'scale' or 'test' and not
'prod' or 'staging'. Run `alembic upgrade head` on the database first, so the schema is the real one. Rows are inserted in batches
of 5000, one commit per batch. Passwords are a placeholder hash (no login works); no real email or phone is written.
"""
import argparse, os, random, sys, time
from urllib.parse import urlparse

def guard() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if os.environ.get("VIBELOOP_SEED_OK") != "1": sys.exit("refused: set VIBELOOP_SEED_OK=1 (dev/test only)")
    u = urlparse(url.replace("postgresql+psycopg://", "postgresql://"))
    name = (u.path or "/").lstrip("/").lower()
    if (u.hostname or "") not in ("127.0.0.1", "localhost"): sys.exit("refused: the host must be 127.0.0.1 or localhost")
    if not ("scale" in name or "test" in name) or "prod" in name or "staging" in name: sys.exit(f"refused: database '{name}' does not look like a test or scale database")
    return name

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=10_000); ap.add_argument("--posts", type=int, default=50_000); ap.add_argument("--messages", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(); name = guard()
    from app import models as M
    from app.db import SessionLocal
    rnd = random.Random(a.seed); B = 5000
    now = M.now_ms(); week = 7 * 86_400_000
    PH = "seed-placeholder-no-login"
    t0 = time.time()
    uids = []
    with SessionLocal() as db:
        for start in range(0, a.users, B):
            rows = []
            for i in range(start, min(a.users, start + B)):
                uid = f"sc_u{i:06d}"; uids.append(uid)
                rows.append(M.User(id=uid, email=f"seed{i}@example.invalid", handle=f"seed{i:06d}", name=f"Seed {i}", password_hash=PH, role="creator"))
            db.add_all(rows); db.commit(); print(f"users {len(uids)}", flush=True)
    with SessionLocal() as db:
        for start in range(0, a.posts, B):
            rows = []
            for i in range(start, min(a.posts, start + B)):
                rows.append(M.Post(id=f"sc_p{i:07d}", author_id=rnd.choice(uids), kind="thought", text=f"seed post {i} " + "lorem ipsum " * rnd.randint(1, 6),
                                   at=now - rnd.randint(0, week)))
            db.add_all(rows); db.commit(); print(f"posts {min(a.posts, start + B)}", flush=True)
    convs = []
    n_conv = max(1, a.messages // 100)
    with SessionLocal() as db:
        for c in range(n_conv):
            x, y = rnd.sample(uids, 2)
            cid = f"sc_cv{c:06d}"; convs.append(cid)
            db.add(M.Conv(id=cid, members=[x, y], at=now - week, last_at=now, pair_key=f"sc:{c:06d}"))
        db.commit()
    with SessionLocal() as db:
        for start in range(0, a.messages, B):
            rows = []
            for i in range(start, min(a.messages, start + B)):
                cid = convs[i % n_conv]
                rows.append(M.ChatMsg(id=f"sc_m{i:07d}", conv_id=cid, sender=rnd.choice(uids), text=f"seed message {i}", at=now - rnd.randint(0, week)))
            db.add_all(rows); db.commit(); print(f"messages {min(a.messages, start + B)}", flush=True)
    print(f"done in {time.time() - t0:.1f}s into {name}: users={a.users} posts={a.posts} messages={a.messages} conversations={n_conv}", flush=True)

if __name__ == "__main__":
    main()
