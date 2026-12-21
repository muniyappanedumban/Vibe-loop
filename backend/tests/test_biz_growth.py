"""biz_growth.py: OFF hides; on, a friend code works once and never for oneself; rules queue a Hush message and the loop sends it."""
import pytest
from app import biz_growth as G, config_resolver as R, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.test_biz_web_lists import shop, owner  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")


def test_biz_growth(client, admin, shop, riya, monkeypatch):
    o = owner(client)
    assert client.get("/org/referral", headers=o).status_code == 404
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("loopvibBusiness", *G.KEYS): monkeypatch.setitem(R.BASE["features"], k, True)
    cache.clear()
    assert client.put("/org/referral", headers=o, json={"on": True, "offer": ""}).status_code == 422
    assert client.put("/org/referral", headers=o, json={"on": True, "offer": "10% off your first order", "reward": "A free coffee"}).status_code == 200
    assert client.put("/org/automations", headers=o, json={"rules": [{"id": "hi", "when": "referral_joined", "text": "Welcome, show this chat at the counter"}]}).status_code == 200
    code = client.post(f"/biz-referral/{shop}/code", headers=o).json()["code"]
    assert client.post(f"/biz-referral/use/{code}", headers=o).status_code == 409          # own code
    assert client.post(f"/biz-referral/use/{code}", headers=riya).json()["offer"].startswith("10%")
    assert client.post(f"/biz-referral/use/{code}", headers=riya).status_code == 409        # once
    p = client.get("/org/referral", headers=o).json()["people"]; assert p[0]["joined"] == 1 and p[0]["given"] == 0
    assert client.post(f"/org/referral/{p[0]['id']}/given", headers=o).json()["people"][0]["given"] == 1
    with SessionLocal() as db:
        assert db.query(M.KV).filter(M.KV.ns == G.QUEUE).count() == 1
        G.send_due(db); assert db.query(M.KV).filter(M.KV.ns == G.QUEUE).count() == 0
    assert client.get("/org/buyers", headers=o).json()["items"] == []
    assert client.put("/org/buyers/nobody", headers=o, json={"note": "x"}).status_code == 404
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_((G.REF, G.CUST, G.AUTO, G.QUEUE))).delete(synchronize_session=False); db.commit()
    cache.clear()
