"""India-only §14-01: the public support contact is support@dendo.store, never a placeholder."""
def test_seed_support_contact(client):
    p = client.get("/pages/hit-us-up")
    if p.status_code == 404: p = client.get("/pages/hit-us-up?preview=1")
    items = p.json().get("items") or []
    emails = [i["value"] for i in items if i.get("type") == "email"]
    assert emails == ["support@dendo.store"], emails
    assert "placeholder" not in p.text.lower()
