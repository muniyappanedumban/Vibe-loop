"""R94 J3 (vibeloop9): All Switches takes unset features from /admin/features/registry. These are OFF on the server; the registry must
list each with default False (the admin page then shows them OFF), and features.savedSearches must be settable on the base layer."""
J3_OFF = ["chatBubble", "money", "subscriptions", "store", "tips", "ads", "platformFees", "chatExport", "showNotReady", "autoCaptions", "rtlLayout", "gifLibrary", "orbit"]
R112_ON = ["savedSearches"]   # owner R112 (4 Dec): ON in the code defaults now; the registry must show it ON


def test_registry_lists_them_off(client, admin):
    rows = {r["key"]: r for r in client.get("/admin/features/registry", headers=admin).json()}
    for k in J3_OFF:
        assert k in rows, k
        assert rows[k]["default"] is False, k
    for k in R112_ON: assert rows[k]["default"] is True, k


def test_saved_searches_can_be_turned_on(client, admin):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}   # as All Switches saves it: the whole base layer
    r = client.put("/admin/config/base", json={**b, "features": {**(b.get("features") or {}), "savedSearches": True}}, headers=admin)
    assert r.status_code == 200, r.text
    assert {x["key"]: x for x in client.get("/admin/features/registry", headers=admin).json()}["savedSearches"]["baseValue"] is True
