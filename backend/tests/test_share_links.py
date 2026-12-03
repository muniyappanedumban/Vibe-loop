def test_app_config_links_default_to_api_site(client):
    cfg = client.get("/app-config").json()
    assert cfg["links"]["site"].endswith("/_site")
    assert cfg["links"]["post"] == cfg["links"]["site"] + "/p/{id}"
    assert cfg["links"]["profile"] == cfg["links"]["site"] + "/@{handle}"

def test_app_config_links_use_site_url(client, monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://example.test/")
    cfg = client.get("/app-config").json()
    assert cfg["links"]["site"] == "https://example.test"
    assert cfg["links"]["post"] == "https://example.test/p/{id}"
