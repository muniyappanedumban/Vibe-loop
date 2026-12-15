"""APPEAR-2: admin-controlled appearance (per-module modes, wallpapers, keyboard) + per-chat wallpaper choice."""
from tests.test_v4 import upload, PNG


def test_defaults_and_admin_layer(client, admin):
    a = client.get("/app-config").json()["appearance"]
    # Owner order 11 Dec (repeated 12 Dec): light, dark and glass only by default, light for both; system / schedule are the admin's to add.
    # Owner, 15 Dec: separate looks, a keyboard look, a background behind Home and Black show only when the admin turns them on.
    assert a["wallpapers"]["enabled"] and not a["split"] and not a["keyboard"]["enabled"] and not a["wallpapers"]["home"] and client.get("/app-config").json()["features"]["amoledTheme"] is False
    assert client.put("/admin/config/base", headers=admin, json={"appearance": {"wallpapers": {"home": "yes"}}}).status_code == 400
    assert a["modes"] == {"social": ["light", "dark", "glass"], "chat": ["light", "dark", "glass"]} and a["defaults"] == {"social": "light", "chat": "light"}
    assert client.put("/admin/config/base", headers=admin, json={"appearance": {"modes": {"social": ["light", "dark", "system", "schedule"], "chat": ["light", "dark", "system", "schedule"]}, "amoled": {"enabled": True}, "split": True}}).status_code == 200
    a = client.get("/app-config").json()["appearance"]
    assert a["split"] and a["defaults"] == {"social": "light", "chat": "light"} and set(a["modes"]["chat"]) == {"light", "dark", "system", "schedule"} and a["amoled"]["enabled"] and a["schedule"] == {"from": "19:00", "to": "07:00"}
    bad = [{"appearance": {"modes": {"chat": ["sepia"]}}}, {"appearance": {"defaults": {"chat": "dark"}, "modes": {"chat": ["light"]}}},
           {"appearance": {"wallpapers": {"presets": [{"id": "x1", "name": "X", "kind": "gradient", "colors": ["#fff"]}]}}},
           {"appearance": {"wallpapers": {"presets": [{"id": "f1", "name": "F", "kind": "filter", "image": "/media/abcd1234.jpg", "tint": "#000000", "tintOpacity": 2}]}}},
           {"appearance": {"bogus": 1}}, {"appearance": {"schedule": {"from": "25:00"}}}, {"appearance": {"schedule": {"from": "07:00", "to": "07:00"}}},
           {"appearance": {"amoled": {"enabled": "yes"}}}]
    for b in bad: assert client.put("/admin/config/base", json=b, headers=admin).status_code == 400, b
    ok = client.put("/admin/config/base", headers=admin, json={"appearance": {"defaults": {"chat": "dark"}, "wallpapers": {"kinds": {"personal": False}}}})
    assert ok.status_code == 200, ok.text
    a = client.get("/app-config").json()["appearance"]
    assert a["defaults"] == {"social": "light", "chat": "dark"} and a["wallpapers"]["kinds"]["personal"] is False
    assert client.put("/admin/config/lang:ta", headers=admin, json={"appearance": {"split": False}}).status_code == 400


def _wallpapers_on(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"appearance": {"wallpapers": {"enabled": True}}}).status_code == 200   # R114: OFF by default


def test_chat_wallpaper(client, admin, riya):
    _wallpapers_on(client, admin)
    cid = client.post("/conv", headers=riya, json={"members": ["u4"]}).json()["id"]
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "preset:lagoon"}).json()["wallpaper"] == "preset:lagoon"
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "preset:nope"}).status_code == 400
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "color:#12AB34"}).json()["wallpaper"] == "color:#12AB34"
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "color:red"}).status_code == 400
    mine = upload(client, riya, "bg.png", PNG)["url"]
    theirs = upload(client, admin, "bg2.png", PNG)["url"]
    r = client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": f"personal:{mine}"}).json(); assert "sig=" in r["wallpaperUrl"]
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": f"personal:{theirs}"}).status_code == 400   # not your photo
    client.put("/admin/config/base", headers=admin, json={"appearance": {"wallpapers": {"enabled": True, "kinds": {"personal": False}}}})
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": f"personal:{mine}"}).status_code == 400  # admin turned it off
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "none"}).json()["wallpaper"] is None
    client.put("/admin/config/base", headers=admin, json={"appearance": {"wallpapers": {"enabled": False}}})
    assert client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "preset:lagoon"}).status_code == 400


def test_reset_chat_looks(client, admin, riya):
    _wallpapers_on(client, admin)
    cid = client.post("/conv", headers=riya, json={"members": ["u4"]}).json()["id"]
    client.patch(f"/conv/{cid}", headers=riya, json={"wallpaper": "preset:lagoon", "theme": "grape"})
    assert client.post("/me/appearance/reset", headers=riya).json()["reset"] == 1
    c = client.patch(f"/conv/{cid}", headers=riya, json={}).json()
    assert c["wallpaper"] is None and c.get("theme") is None
