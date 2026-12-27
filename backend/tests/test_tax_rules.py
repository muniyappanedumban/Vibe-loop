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

def test_every_rate_needs_the_accountant(client, admin, monkeypatch):
    from app.cache import cache
    from app.db import SessionLocal
    from app.kvutil import kv_put
    from app import gst, models as M
    U, W = "/admin/finance/tax-rules", "/admin/finance/with-gst?kind=subscription&amount=10000"; monkeypatch.setitem(BASE["features"], "taxRules", True); cache.clear()
    assert BASE["features"]["taxCare"] is False and client.get(W, headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "taxCare", True); cache.clear()
    with SessionLocal() as db: kv_put(db, "money", "tax_rules", {"rateBps": {"tip": 500}}); kv_put(db, "money", "gst", {**gst.DEFAULTS, "rateBps": 1800, "enabled": True, "gstin": "33ABCDE1234F1Z5"}); db.commit()
    try:
        for b in ({"rateBps": {"tip": 1800}}, {"rateBps": {"tip": 500}, "tdsBps": 100}, {"rateBps": {"tip": 500}, "tcsBps": 0}): r = client.put(U, headers=admin, json={**b, "reason": "a new rate"}); assert r.status_code == 400 and "reference" in r.json()["detail"]
        assert client.put(U, headers=admin, json={"rateBps": {}, "reason": "take it away"}).status_code in (200, 202) and client.put(U, headers=admin, json={"rateBps": {"tip": 1800}, "caReference": "CA letter 7", "reason": "a new rate"}).status_code in (200, 202)
        g = {"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33", "rateBps": 500}; assert client.put("/admin/gst/settings", headers=admin, json=g).status_code == 400 and client.put("/admin/gst/settings", headers=admin, json={**g, "rateBps": 1800}).status_code in (200, 202)
        assert client.get(W, headers=admin).json() == {"before": 10000, "tax": 1800, "total": 11800, "bps": 1800}
    finally:
        with SessionLocal() as db:
            for k in ("tax_rules", "gst"): db.delete(db.get(M.KV, ("money", k)))
            db.commit()
        cache.clear()
