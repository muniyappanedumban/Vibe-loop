import threading, time
from sqlalchemy import text
from app import seed
from app.db import SessionLocal
from tests.conftest import _join_background_scans


def test_reset_waits_for_background_scan_threads(client):
    """FLAKE-1: a scan thread still holding a row lock must not deadlock the next test's DROP TABLE."""
    started = threading.Event()

    def _scan_async():  # same name as routes_trust's worker, holding a lock in an open transaction
        db = SessionLocal()
        try:
            db.execute(text("SELECT id FROM users FOR UPDATE")); started.set(); time.sleep(1.5); db.commit()
        finally: db.close()

    threading.Thread(target=_scan_async, daemon=True).start()
    assert started.wait(10)
    t0 = time.time(); _join_background_scans(); seed.run(reset=True)
    assert time.time() - t0 < 20
