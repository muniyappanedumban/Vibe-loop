from app import i18n_packs as P

def test_every_pack_is_valid_and_honest():
    import os, json
    keys = set(P.catalog())
    for f in os.listdir(os.path.dirname(P.__file__)):
        if not f.endswith(".json") or f.startswith("_"): continue
        d = json.load(open(os.path.join(os.path.dirname(P.__file__), f), encoding="utf-8"))
        assert d["meta"]["source"] in ("machine", "native") and "reviewed" in d["meta"], f
        assert set(d["strings"]) <= keys | {k for k in d["strings"] if k.startswith("name.")}, (f, set(d["strings"]) - keys)          # only catalogue keys
        assert all(isinstance(v, str) and v.strip() for v in d["strings"].values()), f

def _packs_on(client, admin):   # R100: other languages only once an admin turns languagePacks on (CHANGED_EXPECTATIONS, 2 Dec)
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200

def test_app_config_serves_pack_and_meta(client, admin):
    _packs_on(client, admin)
    c = client.get("/app-config?lang=mr").json()
    assert c["languages"]["strings"]["ui.action.send"] == "पाठवा"
    m = c["languages"]["meta"]
    assert m["en"]["coverage"] == 1.0 and m["mr"]["source"] == "machine" and m["mr"]["reviewed"] is False
    assert m["brx"]["coverage"] < 1 and m.get("sat", {}).get("coverage", 0) == 0   # Bodo: tabs only; Santali: no pack yet

def test_db_layer_wins_over_pack(client, admin):
    _packs_on(client, admin)
    c = client.get("/app-config?lang=hi").json()["languages"]["strings"]
    assert c["nav.Home"] == "हब"                  # seeded DB layer value kept
    assert c["ui.action.post"] == "पोस्ट करें"     # pack fills what the DB layer lacks

def test_brand_names_not_in_coverage(client):
    m = client.get("/app-config?lang=mr").json()["languages"]["meta"]["mr"]
    assert m["coverage"] == 1.0          # all nav + actions present; name.* (brand words) don't count against it
