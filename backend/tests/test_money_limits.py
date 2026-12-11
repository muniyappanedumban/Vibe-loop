"""Money limits are admin settings; the defaults are today's values and the approval gate covers them."""
import pytest
from app import money_limits as ML, models as M
from app.db import SessionLocal


def set_money(**kv):
    with SessionLocal() as db:
        r = db.get(M.KV, ("money", "settings")); db.merge(M.KV(ns="money", key="settings", value={**((r.value if r else None) or {}), **kv})); db.commit()


def test_defaults_are_todays_values():
    with SessionLocal() as db:
        assert ML.link_ttl_ms(db) == 86_400_000
        assert ML.pending_ttl_ms(db) == 86_400_000
        assert ML.quote_ttl_ms(db) == 30 * 60_000
        assert ML.get(db, "briefFeeMin") == 10_000 and ML.get(db, "briefFeeMax") == 10_000_000
        assert ML.get(db, "b2clLimit") == 10_000_000


def test_admin_value_changes_the_ttls():
    set_money(payLinkHours=2, pendingHours=3, quoteMinutes=5)
    try:
        with SessionLocal() as db:
            assert ML.link_ttl_ms(db) == 2 * 3_600_000
            assert ML.pending_ttl_ms(db) == 3 * 3_600_000
            assert ML.quote_ttl_ms(db) == 5 * 60_000
    finally:
        set_money(payLinkHours=24, pendingHours=24, quoteMinutes=30)


@pytest.mark.parametrize("key,bad", [("payLinkHours", 0), ("pendingHours", 169), ("quoteMinutes", 4), ("briefFeeMin", -1), ("b2clLimit", 0)])
def test_out_of_range_is_refused_by_the_range_table(key, bad):
    lo, hi = ML.RANGES[key]
    assert not (lo <= bad <= hi)
