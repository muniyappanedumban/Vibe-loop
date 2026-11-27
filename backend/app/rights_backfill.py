"""Run once at deploy (idempotent): python -m app.rights_backfill  (inside the API container or backend/, with DATABASE_URL set).
Files PENDING_REVIEW rights records for existing library sounds and admin presets. Never approves anything."""
from app.db import SessionLocal
from app import rights, security

if __name__ == "__main__":
    db = SessionLocal()
    try:
        n = rights.backfill(db, "system:backfill"); security.audit(db, "system:backfill", "rights.backfill", str(n)); db.commit(); print("filed", n)
    finally: db.close()
