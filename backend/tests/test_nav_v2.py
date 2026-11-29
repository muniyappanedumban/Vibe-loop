"""vlq #350: V2 tab sets behind features.navV2 (off), editable through layers (navV2), old tab deep links aliased."""
def test_off_by_default(client):
    c = client.get("/app-config").json()
    assert [i["key"] for i in c["nav"]["social"]][:1] == ["Home"] and "navAlias" not in c and "navV2" not in c

def test_on_swaps_tabs_and_aliases(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"chat": [{"key": "Work", "label": "Gigs"}]}}).status_code == 200
    c = client.get("/app-config").json()
    assert [i["key"] for i in c["nav"]["social"]] == ["Today", "Explore", "Create", "Spaces", "Me"]
    assert [i["key"] for i in c["nav"]["chat"]] == ["Inbox", "Rooms", "Work", "VaultTab", "HushMe"]
    assert next(i for i in c["nav"]["chat"] if i["key"] == "Work")["label"] == "Gigs"
    assert c["navAlias"]["Home"] == "Today" and c["navAlias"]["Chats"] == "Inbox"
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"chat": [{"key": "Nope"}]}}).status_code == 400
    off = [{"key": k, "enabled": False} for k in ("Today", "Explore", "Create", "Spaces", "Me")]
    assert client.put("/admin/config/base", headers=admin, json={"features": {"navV2": True}, "navV2": {"social": off}}).status_code == 400
    client.put("/admin/config/base", headers=admin, json={})
