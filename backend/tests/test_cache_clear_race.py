"""An answer that was being worked out while the cache was cleared is never kept (26 Dec: a background job after a sign-in put the old switches back, and a test failed by chance)."""
from app.cache import Cache


def test_an_answer_begun_before_a_clear_is_not_kept():
    for way in ("get_or_set", "shared_or_set"):
        c = Cache(None); ask = getattr(c, way)
        def old(): c.clear(); return {"on": False}
        assert ask("cfg:x", 60, old) == {"on": False} and ask("cfg:x", 60, lambda: {"on": True}) == {"on": True} and ask("cfg:x", 60, old) == {"on": True}, way
