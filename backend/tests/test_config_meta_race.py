"""A switch change reaches every process on its next request, with no window (bg vibeloop4, vibeloop1 8 Dec): a config read that began
before the last committed change is never served from the cache, even if a slow request in another process put it back after the delete.
One shared counter decides, never a host clock."""
import time

from app import config_resolver as R
from app.cache import cache
import pytest


@pytest.fixture(autouse=True)
def _no_fake_meta_left():
    """These tests put stand-in metas (only ver and layers) in the shared cache. None may outlive the test: the next test's setup
    resolves config before its client fixture clears the cache (CI 771506094 shard 6: KeyError 'slabs')."""
    cache.clear(); yield; cache.clear()


def full(ver):
    return {**{k: {} for k in R.META_KEYS}, "ver": ver}


def _counting(monkeypatch, ver):
    n = {"reads": 0}
    monkeypatch.setattr(R, "_meta", lambda db: (n.__setitem__("reads", n["reads"] + 1), full(ver()))[1])
    return n


def test_a_meta_read_before_the_last_change_is_not_served(monkeypatch):
    cache.clear(); n = _counting(monkeypatch, lambda: 2)
    old = cache.peek(R.GEN_KEY) or 0
    cache.put(R.META_KEY, {**full(1), "_gen": old}, 5)      # the old rows, read before the change, put back after the delete
    cache.incr(R.GEN_KEY)                                                 # the change committed
    assert R.meta_cached(None, 5)["ver"] == 2 and n["reads"] == 1
    assert R.meta_cached(None, 5)["ver"] == 2 and n["reads"] == 1        # the fresh one is served from the cache


def test_host_clocks_dont_matter(monkeypatch):
    cache.clear(); n = _counting(monkeypatch, lambda: 3)
    monkeypatch.setattr(time, "time", lambda: 10.0)                       # this host's clock far behind
    R.meta_cached(None, 5); cache.incr(R.GEN_KEY)
    monkeypatch.setattr(time, "time", lambda: 9_999_999_999.0)            # and far ahead
    R.meta_cached(None, 5); R.meta_cached(None, 5)
    assert n["reads"] == 2                                                # one read per generation, whatever the clock says


def test_a_committed_change_raises_the_generation_and_drops_the_meta(client):
    from app.db import SessionLocal
    cache.clear(); g = cache.peek(R.GEN_KEY) or 0
    cache.put(R.META_KEY, {**full(0), "_gen": g}, 5)
    with SessionLocal() as db:
        R.invalidate(db); db.commit()
    assert cache.peek(R.META_KEY) is None and cache.peek(R.GEN_KEY) == g + 1


def test_without_a_change_the_cache_works_as_before(monkeypatch):
    cache.clear(); n = _counting(monkeypatch, lambda: 7)
    R.meta_cached(None, 5); R.meta_cached(None, 5)
    assert n["reads"] == 1


def test_a_cached_meta_missing_a_key_is_a_miss(monkeypatch):
    """A partial write (an older deploy, an eviction mid-write) is never served: it is read again whole."""
    n = _counting(monkeypatch, lambda: 9)
    cache.put(R.META_KEY, {"ver": 1, "layers": {}, "_gen": cache.peek(R.GEN_KEY) or 0}, 5)
    m = R.meta_cached(None, 5)
    assert n["reads"] == 1 and m["ver"] == 9 and all(k in m for k in R.META_KEYS)


def test_the_guard_knows_every_key_the_meta_has(client):
    from app.db import SessionLocal
    with SessionLocal() as db: assert set(R._meta(db)) == set(R.META_KEYS)      # a key added to _meta must be added to META_KEYS


def test_a_save_in_the_middle_of_a_read_never_keeps_the_old_settings_under_the_new_number(client, monkeypatch):
    """Found by the virtual testers (16 Dec): layers read, then a switch saved elsewhere, then the version read: the old layers under the new number."""
    from app import config, models as M
    from app.db import SessionLocal
    from app.routes_config import bump
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 5); cache.clear()
    real, done = R.layers, []

    def layers_then_a_save(db):
        out = real(db)
        if not done:
            done.append(1)
            with SessionLocal() as other:
                r = other.get(M.KV, ("config", "base")); v = dict(r.value) if r else {}
                other.merge(M.KV(ns="config", key="base", value={**v, "features": {**(v.get("features") or {}), "postsSave": False}})); bump(other); other.commit()
        return out
    monkeypatch.setattr(R, "layers", layers_then_a_save)
    with SessionLocal() as db: R.resolve(db, None)                        # the request that was in the middle of it
    with SessionLocal() as db: assert R.resolve(db, None)["features"]["postsSave"] is False      # the next one: the new setting, at once
