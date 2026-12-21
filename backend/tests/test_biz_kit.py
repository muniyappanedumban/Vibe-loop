"""biz_kit.py: OFF hides; on, the owner sees reorder lines with a supplier, a health check, the admin's tips and a card kit."""
import pytest
from app import biz_kit as K, config_resolver as R
from app.cache import cache
from tests.test_biz_web_lists import shop, owner  # noqa: F401
from tests.test_trust_safety import cfg

pytestmark = pytest.mark.usefixtures("dated")


def test_biz_kit(client, admin, shop, monkeypatch):
    o = owner(client)
    assert client.get("/org/health", headers=o).status_code == 404
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("loopvibBusiness", "bizSuppliers", "bizPlaces", *K.KEYS): monkeypatch.setitem(R.BASE["features"], k, True)
    cache.clear()
    assert client.put("/org/suppliers", headers=o, json={"name": "Ravi Milk", "person": "Ravi", "brings": "milk, curd"}).status_code == 200
    assert client.put("/org/places", headers=o, json={"kind": "branch", "name": "Main road", "stock": [{"name": "Milk", "qty": 2, "low": 5}]}).status_code == 200
    r = client.get("/org/reorder", headers=o).json()["items"]
    assert r[0]["name"] == "Milk" and r[0]["supplier"]["name"] == "Ravi Milk" and "Ravi" in r[0]["message"]
    h = client.get("/org/health", headers=o).json(); assert h["of"] == 7 and any(c["key"] == "stock" and not c["ok"] for c in h["checks"])
    assert client.put("/admin/biz/season-tips", headers=admin, json={"months": {"13": ["xx"]}}).status_code == 422
    assert client.put("/admin/biz/season-tips", headers=admin, json={"months": {str(m): ["Stock sweets early"] for m in range(1, 13)}}).status_code == 200
    assert client.get("/org/season-tips", headers=o).json()["tips"] == ["Stock sweets early"]
    c = client.get("/org/card-kit", headers=o).json(); assert c["name"] == "Kaapi Kadai" and c["link"]
    cache.clear()
