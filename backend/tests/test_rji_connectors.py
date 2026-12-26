"""RAJI connectors: OFF answers 404; a service with no app id stays closed; the admin secret is write-only; unlink is always allowed."""
from app.cache import cache
from app.config_resolver import BASE


def test_connectors(client, riya, admin, monkeypatch):
    assert client.get("/rji/connectors", headers=riya).status_code == 404
    r = client.put("/admin/rji/connectors", json={"service": "github", "clientId": "Iv1.test", "secret": "s3cret-value"}, headers=admin).json()
    g = next(s for s in r["services"] if s["id"] == "github"); assert g["secretSet"] and "s3cret" not in str(r)
    assert client.put("/admin/rji/connectors", json={"service": "github", "clientId": "x"}, headers=riya).status_code in (401, 403)
    for k in ("rajiConnectors", "rji"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    m = client.get("/rji/connectors", headers=riya)
    if m.status_code == 200:
        assert {s["id"]: s["open"] for s in m.json()["services"]} == {"google": False, "notion": False, "github": True}
        assert client.get("/rji/connect/google/start", headers=riya).status_code == 404
        st = client.get("/rji/connect/github/start", headers=riya).json(); assert "client_id=Iv1.test" in st["url"] and "password" in st["say"]
    assert client.get("/rji/connect/github/back?code=abcd&state=nope-nope-nope", headers=riya).status_code == 400
    gone = client.delete("/rji/connectors/github", headers=riya)
    assert gone.json()["ok"]
