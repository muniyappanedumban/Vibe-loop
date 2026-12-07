"""Runs last: every place where this run's other tests met a held database connection during slow work (an outside server, mail, FFmpeg).
Save first (db.commit()), ask afterwards. KNOWN: why a place may stay."""
from app.db_held import HELD

KNOWN = {"app.pay_orders:ask": "tests call confirm_and_mark without an answer; the webhooks ask first (routes_money.ask_first)"}


def test_nothing_slow_ran_with_a_connection_held():
    new = {k: v for k, v in HELD.items() if k not in KNOWN and k.startswith("app.")}
    assert not new, new
