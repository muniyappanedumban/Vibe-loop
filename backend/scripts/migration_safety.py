"""Migration safety for a release (docs/30_DEPLOYMENT_ROLLBACK_PLAN.md, "Release checklist").

  python scripts/migration_safety.py heads                 one alembic head, or exit 1 (no database needed)
  python scripts/migration_safety.py roundtrip             on a THROWAWAY copy: upgrade head, downgrade one step, upgrade head again
  python scripts/migration_safety.py backup <file.dump>    pg_dump -Fc of DATABASE_URL before migrating
  python scripts/migration_safety.py smoke <base-url>      /health/ready answers 200 within 5 minutes

roundtrip refuses unless MIGRATION_SCRATCH_OK=1, so it is never pointed at a real database by mistake.
Run from backend/ with DATABASE_URL set (roundtrip, backup)."""
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cfg():
    from alembic.config import Config
    return Config(os.path.join(HERE, "alembic.ini"))


def heads() -> int:
    from alembic.script import ScriptDirectory
    h = ScriptDirectory.from_config(_cfg()).get_heads()
    print(f"alembic heads: {h}")
    if len(h) != 1: print("FAIL: more than one head; rebase the newest migration's down_revision"); return 1
    return 0


def roundtrip() -> int:
    if os.environ.get("MIGRATION_SCRATCH_OK") != "1": print("refused: set MIGRATION_SCRATCH_OK=1 on a throwaway database only"); return 2
    if heads(): return 1
    from alembic import command
    c = _cfg()
    for step, arg in (("upgrade", "head"), ("downgrade", "-1"), ("upgrade", "head")):
        print(f"alembic {step} {arg}"); getattr(command, step)(c, arg)
    print("OK: upgrade → downgrade -1 → upgrade"); return 0


def _pg_url() -> str:
    u = os.environ["DATABASE_URL"]
    return u.replace("postgresql+psycopg://", "postgresql://", 1)


def backup(path: str) -> int:
    r = subprocess.run(["pg_dump", "-Fc", "--no-owner", "-f", path, _pg_url()])
    if r.returncode: print("FAIL: pg_dump"); return 1
    print(f"OK: backup written to {path} ({os.path.getsize(path)} bytes). Restore: pg_restore --clean --no-owner -d <url> {path}"); return 0


def smoke(base: str, wait_s: int = 300) -> int:
    url = base.rstrip("/") + "/health/ready"; end = time.time() + wait_s
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                if r.status == 200: print(f"OK: {url} 200"); return 0
        except Exception as e: print(f"waiting: {e}")
        time.sleep(10)
    print(f"FAIL: {url} not ready in {wait_s}s: roll back (docs/30_DEPLOYMENT_ROLLBACK_PLAN.md)"); return 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(2)
    sys.path.insert(0, HERE)
    if a[0] == "heads": sys.exit(heads())
    if a[0] == "roundtrip": sys.exit(roundtrip())
    if a[0] == "backup" and len(a) == 2: sys.exit(backup(a[1]))
    if a[0] == "smoke" and len(a) == 2: sys.exit(smoke(a[1]))
    print(__doc__); sys.exit(2)
