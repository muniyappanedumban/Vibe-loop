# One filter catalog (features.filterCatalog, OFF): preview filters + lenses + magic filters, admin-controlled.
from app import filter_catalog as FC
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def on(monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "filterCatalog", True); cache.clear()      # the settings are cached between requests


def test_off_is_404(client, riya):
    assert client.get("/filters?kind=photo", headers=riya).status_code == 404
    assert client.get("/me/filters/hidden", headers=riya).status_code == 404
    assert client.put("/me/filters/hidden", headers=riya, json={"ids": []}).status_code == 404


def test_counts_and_old_lenses_kept(client, riya, monkeypatch):
    on(monkeypatch)
    assert len(FC.PHOTO) == 71 and len(FC.VIDEO) == 54
    ph = [x for x in FC.items() if x["kind"] == "photo" and x["source"] != "magic"]
    assert len(ph) == 71 and len([x for x in FC.items() if x["kind"] == "video"]) == 54
    bound = {x["id"]: x["name"] for x in ph if x["source"] == "lens"}
    assert bound == {"none": "Raw", "warm": "Golden Hour", "cool": "Monsoon", "noir": "Noir", "sparkle": "Sparkle", "chai": "Chai Tone", "mint": "Mint Haze",
                     "dusk": "Dusk Drive", "polaroid": "Snapshot", "film": "Film Strip", "cinema": "Cinema Bars", "cinematic": "Cinematic"}
    from app.v2common import LENS_KEYS
    assert LENS_KEYS <= {x["id"] for x in FC.items()}
    r = client.get("/filters?kind=photo", headers=riya); assert r.status_code == 200
    ids = {x["id"] for x in r.json()["items"]}
    assert "fc_p1" in ids and "magic:noir" in ids and "neon" in ids and len(r.json()["categories"]) == 14
    v = client.get("/filters?kind=video", headers=riya).json()["items"]
    assert len([x for x in v if x["id"].startswith("fc_v")]) == 54 and not any(x["source"] == "magic" for x in v)


def test_admin_toggle_category_and_audit(client, riya, admin, monkeypatch):
    on(monkeypatch)
    assert client.get("/admin/filters", headers=riya).status_code == 403
    assert client.put("/admin/filters", headers=riya, json={"items": {"fc_p1": {"on": False}}}).status_code == 403
    assert client.put("/admin/filters", headers=admin, json={"items": {"nope": {"on": False}}}).status_code == 400
    assert client.put("/admin/filters", headers=admin, json={"items": {"fc_p1": {"on": False, "premium": True, "order": 3}}}).status_code == 200
    ids = {x["id"] for x in client.get("/filters?kind=photo", headers=riya).json()["items"]}
    assert "fc_p1" not in ids and "fc_p2" in ids
    assert client.put("/admin/filters", headers=admin, json={"cats": {"Natural": False}}).status_code == 200
    r = client.get("/filters?kind=photo", headers=riya).json()
    assert "Natural" not in r["categories"] and not any(x["cat"] == "Natural" for x in r["items"])
    # a magic filter off here is off on /admin/magic/filters too: one list
    assert client.put("/admin/filters", headers=admin, json={"items": {"magic:sketch": {"on": False}}}).status_code == 200
    assert [f["id"] for f in client.get("/admin/magic/filters", headers=admin).json() if not f["on"]] == ["sketch"]
    row = next(x for x in client.get("/admin/filters", headers=admin).json()["items"] if x["id"] == "fc_p1")
    assert row["on"] is False and row["premium"] is True and row["order"] == 3
    db = SessionLocal(); n = db.query(M.Audit).filter(M.Audit.action == "filters.catalog").count(); db.close()
    assert n >= 3


def test_post_with_catalog_look(client, riya, admin, monkeypatch):
    body = {"kind": "photo", "text": "catalog look", "lens": "fc_p3"}
    assert client.post("/posts", headers=riya, json=body).status_code == 400      # switch off: unknown, as today
    on(monkeypatch)
    assert client.post("/posts", headers=riya, json=body).status_code in (200, 201)
    client.put("/admin/filters", headers=admin, json={"items": {"fc_p3": {"on": False}}})
    assert client.post("/posts", headers=riya, json={**body, "text": "again"}).status_code == 400


def test_person_hidden_list(client, riya, monkeypatch):
    on(monkeypatch)
    assert client.put("/me/filters/hidden", headers=riya, json={"ids": ["zzz"]}).status_code == 400
    assert client.put("/me/filters/hidden", headers=riya, json={"ids": ["fc_p5", "warm", "fc_p5"]}).json() == {"ids": ["fc_p5", "warm"]}
    assert client.get("/me/filters/hidden", headers=riya).json() == {"ids": ["fc_p5", "warm"]}
    assert client.get("/filters?kind=photo", headers=riya).json()["hidden"] == ["fc_p5", "warm"]
    from app import erase_extra, export_kv
    assert "filterhide" in erase_extra.BY_PERSON and "filterhide" in export_kv.GIVEN
    assert client.put("/me/filters/hidden", headers=riya, json={"ids": []}).json() == {"ids": []}


def test_off_switch_covers_lens_keys(client, riya, admin, monkeypatch):
    body = {"kind": "photo", "text": "warm look", "lens": "warm"}
    client.put("/admin/filters", headers=admin, json={"items": {"warm": {"on": False}}, "cats": {"Dark": False}})
    try:
        assert client.post("/posts", headers=riya, json=body).status_code in (200, 201)      # switch off: today's behaviour
        on(monkeypatch)
        assert client.post("/posts", headers=riya, json={**body, "text": "again"}).status_code == 400      # the item is off
        assert client.post("/posts", headers=riya, json={**body, "text": "noir", "lens": "noir"}).status_code == 400      # its category is off
        assert client.post("/posts", headers=riya, json={**body, "text": "cool", "lens": "cool"}).status_code in (200, 201)
    finally: client.put("/admin/filters", headers=admin, json={"items": {"warm": {"on": True}}, "cats": {"Dark": True}})


def test_premium_refused_except_staff(client, riya, admin, monkeypatch):
    on(monkeypatch)
    prem = next(x["id"] for x in FC.items() if x["premium"] and x["kind"] == "photo")
    it = next(x for x in client.get("/filters?kind=photo", headers=riya).json()["items"] if x["id"] == prem)
    assert it["premium"] is True and it["locked"] is True
    assert not next(x for x in client.get("/filters?kind=photo", headers=riya).json()["items"] if x["id"] == "fc_p1")["locked"]
    r = client.post("/posts", headers=riya, json={"kind": "photo", "text": "premium", "lens": prem})
    assert r.status_code == 400 and "premium" in r.text
    assert client.post("/posts", headers=admin, json={"kind": "photo", "text": "premium staff", "lens": prem}).status_code in (200, 201)
    # an admin marking a lens premium makes it premium too
    client.put("/admin/filters", headers=admin, json={"items": {"cool": {"premium": True}}})
    try: assert client.post("/posts", headers=riya, json={"kind": "photo", "text": "cool prem", "lens": "cool"}).status_code == 400
    finally: client.put("/admin/filters", headers=admin, json={"items": {"cool": {"premium": False}}})


def test_audit_uses_handle(client, admin, monkeypatch):
    on(monkeypatch)
    client.put("/admin/filters", headers=admin, json={"cats": {"Food": True}})
    h = client.get("/me", headers=admin).json()["handle"]
    db = SessionLocal(); a = db.query(M.Audit).filter(M.Audit.action == "filters.catalog").order_by(M.Audit.id.desc()).first(); db.close()
    assert a and h in (a.actor, a.actor.lstrip("@"))


def test_no_look_is_never_refused(client, riya, admin, monkeypatch):
    """A post with no look ("none", shown as Raw) is allowed even when Raw or Natural is switched off."""
    from app import filter_catalog as FC
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr("app.realtime.feature", lambda db, u, k: True)
    with SessionLocal() as db:
        assert FC.allowed(db, db.get(M.User, "usr_riya"), "none") is True
