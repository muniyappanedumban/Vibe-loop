"""Rules, names, icons and hours of modules and sections (owner 20 Dec): OFF by default; admin writes with a reason; versions; must-read; a person's own off; safety sections never closed or hidden."""
from app.config_resolver import BASE
from tests.test_shop_orders import shop, ok  # noqa: F401, F811


def test_module_rules(shop, monkeypatch):
    x = shop
    assert "moduleRules" not in ok(x.c.get("/app-config", headers=x.buyer))      # OFF
    monkeypatch.setitem(BASE["features"], "moduleRules", True)
    item = {"name": {"en": "Shop", "ta": "கடை"}, "icon": "shop", "rules": {"en": "Pay only in the app."}, "mustRead": True, "hours": [{"days": [0, 1, 2, 3, 4, 5, 6], "from": "09:00", "to": "21:00"}]}
    assert x.c.put("/admin/module-rules", headers=x.admin, json={"items": {"Settings.privacy-data": {"hours": item["hours"]}}, "was": {}, "reason": "try it"}).status_code == 422      # safety: never closed
    assert x.c.put("/admin/module-rules", headers=x.admin, json={"items": {"bad key!": item}, "was": {}, "reason": "try it"}).status_code == 422
    assert x.c.put("/admin/module-rules", headers=x.buyer, json={"items": {"shop": item}, "was": {}, "reason": "try it"}).status_code in (401, 403)
    one = ok(x.c.put("/admin/module-rules", headers=x.admin, json={"items": {"shop": item, "ShopHome.near": {"rules": {"en": "Near you"}}}, "was": {}, "reason": "first rules"}))["items"]
    assert one["shop"]["v"] == 1
    assert x.c.put("/admin/module-rules", headers=x.admin, json={"items": {"shop": item}, "was": {}, "reason": "stale"}).status_code == 409
    cfg = ok(x.c.get("/app-config", headers=x.buyer))["moduleRules"]; assert cfg["items"]["shop"]["name"]["ta"] == "கடை" and cfg["read"] == {}
    assert x.c.post("/me/module-rules/shop/read", headers=x.buyer, json={"v": 0}).status_code == 409
    ok(x.c.post("/me/module-rules/shop/read", headers=x.buyer, json={"v": 1})); assert ok(x.c.get("/app-config", headers=x.buyer))["moduleRules"]["read"] == {"shop": 1}
    two = ok(x.c.put("/admin/module-rules", headers=x.admin, json={"items": {**{k: {kk: vv for kk, vv in v.items() if kk != "v"} for k, v in one.items()}, "shop": {**item, "rules": {"en": "New rule"}}}, "was": one, "reason": "rules changed"}))["items"]
    assert two["shop"]["v"] == 2 and two["ShopHome.near"]["v"] == one["ShopHome.near"]["v"]
    assert x.c.put("/me/module-rules/shop", headers=x.buyer, json={"off": True}).status_code == 404      # only a section
    ok(x.c.put("/me/module-rules/ShopHome.near", headers=x.buyer, json={"off": True}))
    c = ok(x.c.get("/app-config", headers=x.buyer)); assert c["sections"]["ShopHome"]["near"]["shown"] is False
    ok(x.c.put("/me/module-rules/Settings.privacy-data", headers=x.buyer, json={"off": True}))      # kept, but a safety section is never hidden
    assert (ok(x.c.get("/app-config", headers=x.buyer))["sections"].get("Settings") or {}).get("privacy-data", {}).get("shown") is not False


def test_lift_fares_shown_read_only(shop, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    x = shop; monkeypatch.setitem(BASE["features"], "moduleRules", True)
    with SessionLocal() as db: db.merge(M.KV(ns="lift", key="prices", value={"IN": {"bike": {"start": 2000, "least": 500, "most": 1200}}})); db.commit()
    ok(x.c.put("/admin/module-rules", headers=x.admin, json={"items": {"lift": {"rules": {"en": "Wear a helmet."}, "prices": ["lift:bike", "lift:car", "lift:boat"]}}, "was": {}, "reason": "fares"}))
    p = ok(x.c.get("/app-config", headers=x.buyer))["moduleRules"]["items"]["lift"]["prices"]
    assert p[0]["lines"] == ["Bike: start ₹20, then ₹5 to ₹12 a km"] and p[1]["lines"] == [] and p[2]["lines"] == []      # car not set, boat no kind
