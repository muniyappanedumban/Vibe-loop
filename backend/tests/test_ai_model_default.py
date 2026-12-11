"""Owner 5 Dec: AI features use Claude Haiku 5.5. A typed "haiku 5.5" is saved as the API id; the default is claude-haiku-5-5."""
from app.routes_integrations import AI_DEFAULT_MODEL, ai_model_id, DEFAULTS


def test_default_and_aliases():
    assert AI_DEFAULT_MODEL == "claude-haiku-5-5" and DEFAULTS["ai"]["model"] == "claude-haiku-5-5"
    for v in ("haiku 5.5", "Haiku-5.5", " haiku 5.5 ", "", "claude-haiku-5-5"):
        assert ai_model_id(v) == "claude-haiku-5-5", v
    assert ai_model_id("claude-sonnet-5-5") == "claude-sonnet-5-5"


def test_saved_model_is_normalised(client, admin):
    r = client.put("/admin/integrations", headers=admin, json={"ai": {"provider": "anthropic", "model": "haiku 5.5"}})
    assert r.status_code == 200
    g = client.get("/admin/integrations", headers=admin).json()
    ai = g.get("ai") or next((x for x in g.get("items", []) if x.get("name") == "ai"), {})
    assert "claude-haiku-5-5" in str(ai)
