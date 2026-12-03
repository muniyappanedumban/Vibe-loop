"""Runs last: every place where this run's other tests met a held database connection during slow work (an outside server, mail, FFmpeg).
Save first (db.commit()), ask afterwards. KNOWN: why a place may stay."""
from app.db_held import HELD

KNOWN = {"app.pay_orders:ask": "a signed payment event: its replay mark is saved together with the answer, so a failure is tried again"}


def test_nothing_slow_ran_with_a_connection_held():
    new = {k: v for k, v in HELD.items() if k not in KNOWN and k.startswith("app.")}
    assert not new, new
