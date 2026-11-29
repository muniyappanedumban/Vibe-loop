from app import catalog10k as C

def test_catalogue_shape():
    assert len(C.modules()) == 100 and C.item("00001")["title"] == "System default — quick toggle"
    assert C.item("10000")["title"] == "Delivery diagnostics — admin policy control"
    assert C.chain("00123") == ["*", "M002", "M002.A03", "00123"]

def test_levels_and_apps(client, admin):
    h = admin
    put = lambda ch, **kw: client.put("/admin/catalog10k/switch", json={"changes": ch, **kw}, headers=h)
    assert put([{"key": "M002.A03", "app": "hush", "on": False}]).status_code == 200
    it = client.get("/admin/catalog10k/item/00123", headers=h).json()
    assert it["on"] == {"hush": False, "glow": True}
    assert "M002.A03" in client.get("/app-config").json()["catalog"]["off"]["hush"]
    assert put([{"key": "*", "app": "global", "on": False}]).status_code == 400
    assert put([{"key": "*", "app": "global", "on": False}], confirm="EMERGENCY").status_code == 200
    assert client.get("/admin/catalog10k/item/09999", headers=h).json()["on"] == {"hush": False, "glow": False}
    assert put([{"key": "*", "app": "global", "on": None}, {"key": "00124", "app": "glow", "on": False}]).status_code == 200
    sec = {i["id"]: i["on"] for i in client.get("/admin/catalog10k/section/M002.A03", headers=h).json()["items"]}
    assert sec["00124"] == {"hush": False, "glow": False} and sec["00125"] == {"hush": False, "glow": True}
    assert put([{"key": "nope", "app": "hush", "on": False}]).status_code == 400
    assert client.get("/admin/catalog10k").status_code in (401, 403)
