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
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200      # each language has its own switch, OFF by default (owner, 13 Dec)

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

def test_brand_names_not_in_coverage(client, admin):
    _packs_on(client, admin)      # only a language that is on has its coverage in the app config
    m = client.get("/app-config?lang=mr").json()["languages"]["meta"]["mr"]
    assert m["coverage"] == 1.0          # all nav + actions present; name.* (brand words) don't count against it


def test_drafts_only_while_the_admin_has_them_on(client, admin, monkeypatch):
    """R84: machine-drafted app strings (reviewed=false) stay out of /app-config until features.langDrafts is on."""
    from app.config_resolver import BASE
    from app.cache import cache
    from app import config
    k = next(iter(__import__("app.i18n_packs", fromlist=["pack"]).pack("hi")["draft"]))
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); _packs_on(client, admin); cache.clear()
    assert k not in client.get("/app-config?lang=hi").json()["languages"]["strings"]
    monkeypatch.setitem(BASE["features"], "langDrafts", True); cache.clear()
    assert client.get("/app-config?lang=hi").json()["languages"]["strings"][k]
    cache.clear()
