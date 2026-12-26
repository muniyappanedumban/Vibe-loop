"""The app's first call (/app-config) stays light: the money settings are read once, not once for each kind of payment."""
from sqlalchemy import event
from app import money_pauses as MP
from app import config_resolver as R
from app.config_resolver import BASE
from app.db import SessionLocal, engine
from app.kvutil import kv_put


def test_the_payment_part_makes_few_reads_and_says_the_same(client, monkeypatch):
    seen = []; note = lambda c, cur, sql, *a: seen.append(sql)      # noqa: E731
    from app.cache import cache
    from app.models_earn import GiftItem
    from app.pay_open import hidden
    with SessionLocal() as db:
        with monkeypatch.context() as m: m.setattr(MP, "_f", lambda *a: False); off = MP.public(db, None)
        assert off["shown"] == [] and off["own"] == []
        monkeypatch.setitem(BASE["features"], "payments", True); monkeypatch.setitem(BASE["features"], "payDirectUpi", True)
        R.invalidate(db); cache.clear(); db.add(GiftItem(id="gi_reads", name="Tea", icon="tea", price=1000, active=True))      # a kind without a price isn't shown
        kv_put(db, "money", "modes", {"tip": "direct"}); kv_put(db, "money", "direct", {"upiId": "shop@okaxis"}); kv_put(db, "money", "payTimes", {"gift": {"page": 90}}); db.flush()
        MP.public(db, None); event.listen(engine, "before_cursor_execute", note)
        try: on = MP.public(db, None)
        finally: event.remove(engine, "before_cursor_execute", note)
        assert set(on["shown"]) == {k for k in MP.KINDS if MP.shown(db, None, k)} - hidden(db) and on["own"] == ["tip"] and on["minutes"]["gift"] == 90
        assert len(seen) <= 12, len(seen); db.rollback()
