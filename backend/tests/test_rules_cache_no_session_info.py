"""CI (vibeloop1, 7 Dec): settings_registry._rules_cached must work on a database session that has no .info (a stub in tests, or any
session-like object). Without the cache it reads the rules each time; it never fails for want of the cache."""
from types import SimpleNamespace

from app import settings_registry as SR


def test_a_session_without_info_still_gets_the_rules():
    stub = SimpleNamespace(get=lambda *a, **k: None, commit=lambda: None)      # no .info, like tests/test_social_privacy_merge.DB
    assert isinstance(SR._rules_cached(stub), dict)


def test_a_session_with_info_still_caches():
    class Sess:
        def __init__(self): self.info = {}; self.reads = 0
        def get(self, *a, **k): self.reads += 1; return None
    s = Sess(); SR._rules_cached(s); SR._rules_cached(s)
    assert s.reads == 1      # cached for the session, as before
