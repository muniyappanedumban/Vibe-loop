"""vlq #374: menus.meSections validation; Trendcheck off by default."""
def test_me_sections_validation(client, admin):
    before = client.get("/admin/config/layers", headers=admin).json()["layers"].get("zone:IN-SOUTH")
    ok = {"menus": {"meSections": [{"key": "content", "label": "Content", "icon": "bookmark", "module": "social", "rows": [{"route": "Scheduled", "label": "Scheduled"}]}]}}
    assert client.put("/admin/config/zone:IN-SOUTH", headers=admin, json=ok).status_code == 200
    for bad in ({"key": "x", "label": "X", "module": "web", "rows": [{"route": "Scheduled", "label": "S"}]},
                {"key": "x", "label": "X", "module": "social", "rows": [{"route": "https://evil.com", "label": "S"}]},
                {"key": "x", "label": "X", "module": "social", "rows": []}):
        assert client.put("/admin/config/zone:IN-SOUTH", headers=admin, json={"menus": {"meSections": [bad]}}).status_code == 400
    if before is not None: client.put("/admin/config/zone:IN-SOUTH", headers=admin, json=before)
    else: client.delete("/admin/config/zone:IN-SOUTH", headers=admin)

def test_trendcheck_off(client):
    assert client.get("/app-config").json()["features"]["trendcheck"] is False
