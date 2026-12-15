"""Owner rule: every provider key is managed in Admin → Plugs (encrypted), never in code. New: PayU, Jio TrueConnect, SMTP, AI."""
from app import routes_integrations as RI


def test_new_plugs_listed_and_secrets_masked(client, admin):
    r = client.put("/admin/integrations", headers=admin, json={
        "ai": {"provider": "openai", "model": "gpt-x", "apiKey": "sk-secret-123456", "enabled": True},
        "payu": {"merchantKey": "mk", "salt": "salt-secret"},
        "jioTrueConnect": {"apiKey": "jio-secret", "entityId": "e1", "senderId": "SHOPKT"},
        "smtp": {"host": "smtp.example.com", "port": 587, "fromEmail": "no-reply@example.com", "password": "pw-secret", "tls": True}})
    assert r.status_code == 200, r.text
    d = client.get("/admin/integrations", headers=admin).json()
    for name in ("ai", "payu", "jioTrueConnect", "smtp"): assert d[name]["configured"], name
    blob = str(d)
    for secret in ("sk-secret-123456", "salt-secret", "jio-secret", "pw-secret"): assert secret not in blob


def test_validation(client, admin):
    assert client.put("/admin/integrations", headers=admin, json={"ai": {"provider": "nope"}}).status_code == 400
    assert client.put("/admin/integrations", headers=admin, json={"smtp": {"port": "99999"}}).status_code == 400
    assert client.put("/admin/integrations", headers=admin, json={"maps": {"provider": "mapbox"}}).status_code == 200


def test_ai_test_calls_models_endpoint(monkeypatch):
    seen = {}
    class R: status_code = 200; text = ""
    monkeypatch.setattr(RI.httpx, "get", lambda url, headers=None, params=None, timeout=None: seen.update(url=url, headers=headers) or R())
    assert RI.test_ai({"provider": "anthropic", "apiKey": "k"})["ok"] and seen["url"].endswith("/v1/models") and seen["headers"]["x-api-key"] == "k"


def test_stored_only_is_honest(client, admin):
    client.put("/admin/integrations", headers=admin, json={"jioTrueConnect": {"apiKey": "k", "entityId": "e1", "senderId": "SHOPKT"}})
    r = client.post("/admin/integrations/jioTrueConnect/test", headers=admin).json()
    assert r["ok"] and "doesn't call Jio TrueConnect yet" in r["message"]
