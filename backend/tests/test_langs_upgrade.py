from app import config_resolver as R

class _DB: pass

def _has(monkeypatch, v): monkeypatch.setattr(R, "kv", lambda db, ns, k: v)

def test_a_seeded_list_was_never_chosen(monkeypatch):
    """Owner, 13 Dec: every language is OFF until an admin turns it on. The seed's lists (eight, then all 23) count as none."""
    for seeded in (R.OLD_SEED_LANGS, R.ALL_LANGS):
        _has(monkeypatch, {"available": list(seeded), "default": "en"}); assert R.languages(_DB()) == R.DEFAULT_LANGS == {"available": ["en"], "default": "en"}

def test_admin_edited_list_is_kept(monkeypatch):
    _has(monkeypatch, {"available": ["en", "hi"], "default": "hi"}); assert R.languages(_DB()) == {"available": ["en", "hi"], "default": "hi"}
    _has(monkeypatch, {"available": list(R.ALL_LANGS), "default": "en", "chosen": True}); assert R.languages(_DB())["available"] == R.ALL_LANGS

def test_missing_uses_default(monkeypatch):
    _has(monkeypatch, None); assert R.languages(_DB()) == R.DEFAULT_LANGS
