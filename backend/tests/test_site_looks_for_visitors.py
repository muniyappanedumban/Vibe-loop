"""The landing website's looks for visitors (admin Websites → Looks for visitors): which of light, dark and glass a visitor may pick,
and the look before they pick one. As built: light and dark, by the visitor's own device; other websites can't set them."""
from app.site_look import EMPTY

def put(client, h, site="landing", was=EMPTY, **b): return client.put(f"/admin/site-look/{site}", headers=h, json={**EMPTY, **b, "was": was, "reason": "glass for the festival"})

WHY = {"reason": "landing website for the looks test"}

def landing(client, admin):
    """What visitors' browsers read: the landing website switched on with its address, as in test_web_properties."""
    client.put("/admin/web-properties/landing", headers=admin, json={"url": "https://vibeloop.dendoadd.in/", **WHY}); client.put("/admin/web-properties/landing", headers=admin, json={"enabled": True, **WHY})
    return next((r.get("look") for r in client.get("/web-properties").json() if r.get("key") == "landing"), None)

def test_as_built_light_and_dark_by_the_device(client, admin):
    assert EMPTY["themes"] == ["light", "dark"] and EMPTY["theme"] == "system"
    assert client.get("/admin/site-look", headers=admin).json()["landing"]["themes"] == ["light", "dark"]

def test_staff_allow_glass_and_set_the_first_look(client, admin, riya):
    assert put(client, riya, themes=["light", "dark", "glass"]).status_code == 403
    r = put(client, admin, themes=["glass", "light", "glass"], theme="glass"); assert r.status_code == 200, r.text
    assert r.json()["themes"] == ["light", "glass"] and r.json()["theme"] == "glass"      # each once, in the website's order
    look = landing(client, admin); assert look and look["themes"] == ["light", "glass"] and look["theme"] == "glass"      # what visitors' browsers read
    assert "themes: ['light', 'dark'] → ['light', 'glass']" in client.get("/admin/audit", headers=admin).text
    assert put(client, admin, was=r.json()).status_code == 200      # back as built

def test_a_first_look_must_be_allowed_and_one_look_stays(client, admin):
    assert put(client, admin, themes=["light"], theme="dark").status_code == 422
    assert put(client, admin, themes=[]).status_code == 422
    assert put(client, admin, themes=["light", "dark"], theme="sepia").status_code == 422
    r = put(client, admin, themes=["dark"], theme="system"); assert r.status_code == 200 and r.json()["themes"] == ["dark"]
    assert put(client, admin, was=r.json()).status_code == 200

def test_only_the_landing_website_has_looks_here(client, admin):
    r = put(client, admin, site="adsPortal", themes=["light", "dark", "glass"]); assert r.status_code == 422 and "Appearance" in r.text
    assert put(client, admin, site="pages", theme="dark").status_code == 422
