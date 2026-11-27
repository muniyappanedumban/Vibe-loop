from app import config_resolver as R

class _DB: pass

def test_old_seed_list_upgrades_to_22(monkeypatch):
    monkeypatch.setattr(R, "kv", lambda db, ns, k: {"available": list(R.OLD_SEED_LANGS), "default": "en"})
    v = R.languages(_DB())
    assert len(v["available"]) == 23 and "sat" in v["available"] and v["default"] == "en"

def test_admin_edited_list_is_kept(monkeypatch):
    monkeypatch.setattr(R, "kv", lambda db, ns, k: {"available": ["en", "hi"], "default": "hi"})
    assert R.languages(_DB())["available"] == ["en", "hi"]

def test_missing_uses_default(monkeypatch):
    monkeypatch.setattr(R, "kv", lambda db, ns, k: None)
    assert R.languages(_DB()) is R.DEFAULT_LANGS
