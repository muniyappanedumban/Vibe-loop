"""Tiny shared TTL cache for hot, read-mostly values (app-config resolution).

* REDIS_URL set   → values are JSON in Redis (shared by every API process/replica), key prefix `vl:c:`.
* REDIS_URL unset → per-process dict (fine for one process; other processes may serve values up to TTL seconds stale).
* Redis errors fail open: the value is computed from the source and the error logged — the cache is never a hard dependency.
Values must be JSON-serialisable. Every hit returns a fresh copy, so callers may mutate what they get."""
import json, logging, threading, time
from .config import REDIS_URL
from .reqcache import drop, forget_resolved, memo
from .server_bridge import bridge

log = logging.getLogger("vibeloop")
PREFIX = "vl:c:"

class Cache:
    def __init__(self, url: str | None = REDIS_URL):
        self.url, self.r = url, None
        self.local: dict[str, tuple[float, str]] = {}; self.lock = threading.Lock()
        self.parsed: dict[str, tuple[str, object]] = {}      # shared(): the stored text and what it says
        self.hits = self.misses = self.errors = 0; self.cleared = 0; self._pub = 0; self._sent: dict[str, int] = {}      # how often clear() ran: an answer worked out before a clear is never kept after it

    def _n(self, kind: str):
        """One more hit, miss or error of this process; with Redis the counts also go to the shared place after every 50, so the admin sees every server together."""
        setattr(self, kind, getattr(self, kind) + 1)
        if self.url and self.hits + self.misses + self.errors - self._pub >= 50: self._publish()

    def _publish(self):
        self._pub = self.hits + self.misses + self.errors
        d = {k: getattr(self, k) - self._sent.get(k, 0) for k in ("hits", "misses", "errors")}
        try:
            p = self._redis().pipeline()
            for k, v in d.items():
                if v: p.hincrby(PREFIX + "stats", k, v)
            p.execute(); self._sent = {k: getattr(self, k) for k in d}
        except Exception: pass      # counted again next time; a count is never lost, it waits in this process

    def stats(self) -> dict:
        """hits, misses, errors and their scope: all servers together (Redis) or this server process only."""
        if self.url:
            try:
                self._publish(); h = self._redis().hgetall(PREFIX + "stats"); g = lambda k: int(h.get(k.encode(), h.get(k, 0)) or 0)  # noqa: E731
                return {"hits": g("hits"), "misses": g("misses"), "errors": g("errors"), "scope": "all servers"}
            except Exception: return {"hits": self.hits, "misses": self.misses, "errors": self.errors, "scope": "this server process only; the shared place did not answer"}
        return {"hits": self.hits, "misses": self.misses, "errors": self.errors, "scope": "this server process only"}

    @property
    def name(self) -> str: return "redis" if self.url else "memory"

    def _redis(self):
        if self.r is None:
            import redis; self.r = redis.Redis.from_url(self.url, socket_timeout=0.3, socket_connect_timeout=0.3)
        return self.r

    def _get(self, key: str) -> str | None:
        if self.url:
            # Config is asked many times in one request: one Redis read per key and request (a miss is never kept; _set, incr and delete forget it).
            m = memo() if key.startswith("cfg:") else None
            if m is not None and ("cache", key) in m: return m[("cache", key)]
            v = self._redis().get(PREFIX + key); raw = v.decode() if v is not None else None
            if m is not None and raw is not None: m[("cache", key)] = raw
            return raw
        with self.lock:
            hit = self.local.get(key)
            if hit and hit[0] > time.monotonic(): return hit[1]
            self.local.pop(key, None); return None

    def _set(self, key: str, raw: str, ttl: float):
        drop(("cache", key))
        if self.url: self._redis().set(PREFIX + key, raw, px=max(1, int(ttl * 1000))); return
        with self.lock:
            if len(self.local) > 10_000: self.local.clear()  # bounded; keys are few (country × slab × lang)
            self.local[key] = (time.monotonic() + ttl, raw)

    def get_or_set(self, key: str, ttl: float, compute):
        if ttl <= 0: return compute()
        try:
            raw = self._get(key)
            if raw is not None: self._n("hits"); return json.loads(raw)
        except Exception as e:
            self._n("errors"); log.warning("cache get failed (%s) — computing", type(e).__name__); return compute()
        self._n("misses"); at = self.cleared
        val = compute()
        try:
            if at == self.cleared: self._set(key, json.dumps(val, separators=(",", ":")), ttl)
        except Exception as e: self._n("errors"); log.warning("cache set failed (%s)", type(e).__name__)
        return json.loads(json.dumps(val))  # same copy semantics as a hit

    def many(self, keys: dict, ttl: float, compute) -> dict:
        """get_or_set for a whole list: `keys` is {id: cache key}, compute(ids not kept) gives {id: value}. One Redis read for all of them, not one each."""
        raw: dict = {}
        try:
            if self.url and keys: raw = {i: v.decode() for i, v in zip(keys, self._redis().mget([PREFIX + k for k in keys.values()])) if v is not None}
            else: raw = {i: v for i, k in keys.items() if (v := self._get(k)) is not None}
        except Exception as e: self._n("errors"); log.warning("cache get failed (%s) — computing", type(e).__name__)
        self.hits += len(raw); out = {i: json.loads(v) for i, v in raw.items()}
        if left := [i for i in keys if i not in out]:
            self.misses += len(left); new = compute(left)
            for i in left: out[i] = new[i]; self.put(keys[i], new[i], ttl)
        return out

    def shared(self, key: str):
        """Like peek, but the SAME parsed object for every caller while the stored text is the same: read it, never change it. The text
        itself is asked for each time, so this keeps nothing longer than the cache does; it only saves parsing it again."""
        try: raw = self._get(key)
        except Exception as e: self._n("errors"); log.warning("cache get failed (%s)", type(e).__name__); return None
        if raw is None: self.parsed.pop(key, None); return None
        hit = self.parsed.get(key)
        if hit is not None and hit[0] == raw: self._n("hits"); return hit[1]
        val = json.loads(raw)
        if len(self.parsed) > 200: self.parsed.clear()      # bounded; a config is a few hundred KB
        self.parsed[key] = (raw, val); return val

    def shared_or_set(self, key: str, ttl: float, compute):
        if ttl <= 0: return compute()
        val = self.shared(key)
        if val is not None: return val
        self._n("misses"); at = self.cleared; val = json.loads(json.dumps(compute()))
        if at == self.cleared: self.put(key, val, ttl)
        return val

    def peek(self, key: str):
        """The cached value or None (a cache error counts as a miss)."""
        try: raw = self._get(key)
        except Exception as e: self._n("errors"); log.warning("cache get failed (%s)", type(e).__name__); return None
        return None if raw is None else json.loads(raw)

    def put(self, key: str, value, ttl: float):
        try: self._set(key, json.dumps(value, separators=(",", ":")), ttl)
        except Exception as e: self._n("errors"); log.warning("cache set failed (%s)", type(e).__name__)

    def incr(self, key: str) -> int | None:
        """A shared counter with no expiry (Redis INCR; in memory without Redis). None on a cache error."""
        if key == "cfg:gen": bridge.send("inc", key)      # the settings' own. Not "cfg:wgen": it is raised at every save, and what hangs on it is kept for 5 seconds
        return self.incr_here(key)

    def incr_here(self, key: str) -> int | None:
        forget_resolved(); drop(("cache", key))
        try:
            if self.url: return int(self._redis().incr(PREFIX + key))
            with self.lock:
                n = int(json.loads(self.local.get(key, (0, "0"))[1])) + 1; self.local[key] = (float("inf"), str(n)); return n
        except Exception as e: self._n("errors"); log.warning("cache incr failed (%s)", type(e).__name__); return None

    def delete(self, *keys: str):
        if self is cache: bridge.send("del", keys)      # servers with a Redis of their own keep a copy too
        self.drop_here(keys)

    def forget_settings(self):
        """We may have missed that a setting changed."""
        self.drop_here(["cfg:meta"]); self.incr_here("cfg:gen")

    def drop_here(self, keys):
        forget_resolved()
        for k in keys: drop(("cache", k))
        with self.lock:
            for k in keys: self.local.pop(k, None)
        if self.url:
            try: self._redis().delete(*[PREFIX + k for k in keys])
            except Exception as e: self._n("errors"); log.warning("cache delete failed (%s)", type(e).__name__)

    def clear(self):
        """Local entries only (tests / dev). Redis entries expire by TTL."""
        with self.lock: self.cleared += 1; self.local.clear()
        from .config_resolver import _PERSON; _PERSON.clear()     # the per-person config cache follows a full clear

    def ping(self) -> bool:
        if not self.url: return True
        return bool(self._redis().ping())

cache = Cache()
