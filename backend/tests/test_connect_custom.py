"""EM-10-021 admin-added providers + EM-22-018 AI usage/cost view."""
from app import connect as C

P = {"name": "sarvamTts", "label": "Sarvam TTS", "capability": "text_to_speech", "baseUrl": "https://api.example.test/tts",
     "apiKey": "test-key-1234567890", "costPerCallPaise": 25, "reason": "trial provider"}

def test_add_route_and_remove_provider(client, admin):
    o = client.post("/admin/connect/providers", headers=admin, json=P).json()
    assert "sarvamTts" in o["capabilities"]["text_to_speech"] and o["plugs"]["sarvamTts"]["custom"]
    assert "test-key-1234567890" not in str(o) and "not wired" in o["plugs"]["sarvamTts"]["status"]
    assert client.post("/admin/connect/providers", headers=admin, json={**P, "name": "msg91"}).status_code == 409
    assert client.put("/admin/connect/plugs/sarvamTts", headers=admin, json={"dailySpendCapPaise": 500, "reason": "cap it"}).status_code == 200
    assert client.put("/admin/connect/routes", headers=admin, json={"routes": {"text_to_speech": {"primary": "sarvamTts", "fallback": None}}, "reason": "use it"}).status_code == 200
    assert client.delete("/admin/connect/providers/sarvamTts?reason=done", headers=admin).status_code == 409   # still routed
    client.post("/admin/connect/providers", headers=admin, json={**P, "name": "otherTts", "apiKey": None})
    client.put("/admin/connect/routes", headers=admin, json={"routes": {"text_to_speech": {"primary": "otherTts", "fallback": None}}, "reason": "switch"})
    o = client.delete("/admin/connect/providers/sarvamTts?reason=done", headers=admin).json()
    assert "sarvamTts" not in o["plugs"] and o["capabilities"]["text_to_speech"] == ["otherTts"]
    assert client.delete("/admin/connect/providers/msg91?reason=x", headers=admin).status_code == 404

def test_ai_usage(client, admin):
    C.record("ai", True, 120, 300); C.record("ai", False, 900, 0)
    r = client.get("/admin/connect/ai-usage", headers=admin).json()
    ai = next(x for x in r["items"] if x["plug"] == "ai")
    assert ai["today"]["calls"] >= 2 and ai["today"]["spendPaise"] >= 300 and r["totalMonthSpendPaise"] >= 300
