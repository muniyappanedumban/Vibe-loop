"""A switch change reaches every process on its next request, with no window (bg vibeloop4, vibeloop1 8 Dec): a config read that began
before the last committed change is never served from the cache, even if a slow request in another process put it back after the delete."""
import time

from app import config_resolver as R
from app.cache import cache


def test_a_meta_read_before_the_last_change_is_not_served(monkeypatch):
    cache.clear(); n = {"reads": 0}
    monkeypatch.setattr(R, "_meta", lambda db: (n.__setitem__("reads", n["reads"] + 1), {"ver": n["reads"], "layers": {}})[1])
    cache.put(R.META_KEY, {"ver": 0, "layers": {}, "_at": time.time() - 10}, 5)      # the old rows, put back after the delete
    cache.put(R.CHANGED_KEY, time.time() - 1, 60)                                      # the change committed after that read began
    assert R.meta_cached(None, 5)["ver"] == 1 and n["reads"] == 1
    assert R.meta_cached(None, 5)["ver"] == 1 and n["reads"] == 1                      # the fresh one is served from the cache


def test_a_committed_change_stamps_the_time_and_drops_the_meta(client):
    from app.db import SessionLocal
    cache.clear(); cache.put(R.META_KEY, {"ver": 0, "layers": {}, "_at": time.time()}, 5)
    before = time.time()
    with SessionLocal() as db:
        R.invalidate(db); db.commit()
    assert cache.peek(R.META_KEY) is None and (cache.peek(R.CHANGED_KEY) or 0) >= before


def test_without_a_change_stamp_the_cache_works_as_before(monkeypatch):
    cache.clear(); n = {"reads": 0}
    monkeypatch.setattr(R, "_meta", lambda db: (n.__setitem__("reads", n["reads"] + 1), {"ver": 7, "layers": {}})[1])
    R.meta_cached(None, 5); R.meta_cached(None, 5)
    assert n["reads"] == 1
