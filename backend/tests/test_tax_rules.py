"""Owner decision 2: tax rules as finance settings (taxRules, OFF). Nothing preset; SAC must look like a services SAC; only finance."""
from app.config_resolver import BASE


def test_tax_rules(client, admin, riya, monkeypatch):
    assert client.get("/admin/finance/tax-rules", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "taxRules", True); from app.cache import cache; cache.clear()
    r = client.get("/admin/finance/tax-rules", headers=admin).json()
    assert r["sac"] == {} and r["tdsBps"] is None and r["tcsBps"] is None              # nothing guessed
    assert client.put("/admin/finance/tax-rules", headers=admin, json={"sac": {"tip": "12345"}, "reason": "CA call"}).status_code == 400
    assert client.put("/admin/finance/tax-rules", headers=admin, json={"sac": {"nope": "998314"}, "reason": "CA call"}).status_code == 400
    w = client.put("/admin/finance/tax-rules", headers=admin, json={"sac": {"subscription": "998439"}, "tcsBps": 50, "reason": "CA call 12 Dec"})
    assert w.status_code in (200, 202)
    if w.status_code == 200: assert w.json()["sac"] == {"subscription": "998439"} and w.json()["tcsBps"] == 50
    assert client.get("/admin/finance/tax-rules", headers=riya).status_code in (401, 403)

def test_a_gst_rate_per_kind(client, admin, monkeypatch):
    from app.config_resolver import BASE
    from app.db import SessionLocal
    from app.kvutil import kv_put
    from app import gst
    monkeypatch.setitem(BASE["features"], "taxRules", True)
    assert client.put("/admin/finance/tax-rules", headers=admin, json={"rateBps": {"tip": 700}, "reason": "check the rate"}).status_code == 400
    assert client.put("/admin/finance/tax-rules", headers=admin, json={"rateBps": {"nope": 500}, "reason": "check the kind"}).status_code == 400
    with SessionLocal() as db:
        kv_put(db, "money", "tax_rules", {"rateBps": {"tip": 500}}); kv_put(db, "money", "gst", {**gst.DEFAULTS, "rateBps": 1800, "enabled": True, "gstin": "33ABCDE1234F1Z5"}); db.commit()
        a = gst.snapshot(db, "platform", "rk:1", 10500, None, category="tip"); b = gst.snapshot(db, "platform", "rk:2", 11800, None, category="gift")
        assert (a.rate_bps, a.taxable, a.cgst + a.sgst) == (500, 10000, 500) and (b.rate_bps, b.taxable) == (1800, 10000); db.rollback()
