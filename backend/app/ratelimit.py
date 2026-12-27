"""Sliding-window rate limiter with pluggable storage.

Backends (same interface: hit(key, limit, window_sec) -> None | retry_after_seconds, reset()):
  * MemoryBackend — per-process; counts reset on restart and are NOT shared between workers/replicas. Dev + tests.
  * RedisBackend  — used automatically when REDIS_URL is set: one sorted set per key (ZREMRANGEBYSCORE + ZCARD + ZADD in a
                    Lua script, so check-and-add is atomic across every API replica). If Redis is unreachable the request is
                    counted by a per-process in-memory limiter instead (ENT-03: still limited, just not shared across replicas) and an
                    error is logged — never fail-open for OTP/login brute force.

Buckets: auth buckets (15 min windows, keyed by identifier + IP) and write buckets (per user AND per client IP)."""
import ipaddress, logging, math, threading, time, uuid
from collections import deque
from fastapi import Depends, HTTPException, Request
from .config import REDIS_URL, TRUST_PROXY, TRUST_PROXY_HOPS
from .server_bridge import SHARED_WINDOW, bridge

log = logging.getLogger("vibeloop.ratelimit")

def share(limit: int, window_sec: int) -> int:
    """A limit counted over less than SHARED_WINDOW is counted per server (sharing every hit would flood the bridge). There are no
    sticky sessions (deploy/nginx/nginx.conf), so requests spread evenly over the servers: each takes its share of the limit,
    rounded up and never below 1, and N servers together allow about the configured number, not N times it (27 Dec, row 2)."""
    if window_sec >= SHARED_WINDOW or limit <= 1 or not bridge.active(): return limit
    n = bridge.servers()
    return limit if n <= 1 else max(1, -(-limit // n))

class MemoryBackend:
    name = "memory"
    def __init__(self):
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_sec: int) -> int | None:
        """Record a hit. Returns None if allowed, else seconds until the oldest hit leaves the window (Retry-After)."""
        now = time.monotonic(); limit = share(limit, window_sec)
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and q[0] <= now - window_sec: q.popleft()
            if len(q) >= limit: return max(1, math.ceil(q[0] + window_sec - now))
            q.append(now)
            if len(self._hits) > 200_000: self._gc(now)
        if window_sec >= SHARED_WINDOW: bridge.send("hit", key, [[uuid.uuid4().hex, time.time()]], window_sec)
        return None

    def note(self, key: str, hits: list, window_sec: int):
        """Hits that another server counted (server_bridge)."""
        off = time.monotonic() - time.time()
        with self._lock:
            q = sorted(self._hits.get(key, ())); new = sorted(at + off for _, at in hits)
            from bisect import bisect_left      # the same hit told by two servers differs by a rounding: within 2 ms of one we have, it is that one
            near = lambda t: any(0 <= i < len(q) and abs(q[i] - t) < 0.002 for i in (bisect_left(q, t) - 1, bisect_left(q, t)))      # noqa: E731
            self._hits[key] = deque(sorted([*q, *(t for t in new if not near(t))]))

    def copy(self, most: int, each: int):
        """The slow limits that are not about writing (codes, sign-ins), for a server that has just begun."""
        off = time.time() - time.monotonic()
        with self._lock: rows = [(k, list(q)[-each:]) for k, q in self._hits.items() if q and not k.startswith(("w:", "ip:"))][:most]
        for k, q in rows: yield ("hits", k, [["", t + off] for t in q], 86_400 if ":day:" in k else WINDOW)

    def _gc(self, now: float):
        for k in [k for k, q in self._hits.items() if not q or q[-1] < now - 3600]: del self._hits[k]

    def reset(self):
        with self._lock: self._hits.clear()

_LUA = """
local key, now, window, limit, member = KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3]), ARGV[4]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if redis.call('ZCARD', key) >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  return math.max(1, math.ceil(tonumber(oldest[2]) + window - now))
end
redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, math.ceil(window) + 1)
return 0
"""

class RedisBackend:
    name = "redis"
    def __init__(self, url: str, prefix: str = "vl:rl:"):
        import redis  # optional dependency (requirements.txt); only imported when REDIS_URL is set
        self.r = redis.Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)
        self.prefix = prefix
        self._script = self.r.register_script(_LUA)
        self.fallback = MemoryBackend()  # used only while Redis is unreachable

    def hit(self, key: str, limit: int, window_sec: int) -> int | None:
        now, who = time.time(), uuid.uuid4().hex; limit = share(limit, window_sec)
        try:
            retry = int(self._script(keys=[self.prefix + key], args=[now, window_sec, limit, who]))
        except Exception as e:  # fail to local counting, not open
            log.error("rate limiter: redis unavailable (%s) — counting in this process", type(e).__name__)
            return self.fallback.hit(key, limit, window_sec)
        if not retry and window_sec >= SHARED_WINDOW: bridge.send("hit", key, [[who, now]], window_sec)
        return retry or None

    def note(self, key: str, hits: list, window_sec: int):
        """Hits that another server counted (server_bridge). Each has its own name, so the same one twice counts once."""
        p = self.r.pipeline(); p.zadd(self.prefix + key, {who: at for who, at in hits}); p.expire(self.prefix + key, int(window_sec) + 1); p.execute()

    def copy(self, most: int, each: int):
        """The slow limits that are not about writing (codes, sign-ins), for a server that has just begun."""
        n = 0
        for k in self.r.scan_iter(self.prefix + "*", count=1000):
            key = k.decode()[len(self.prefix):]
            if key.startswith(("w:", "ip:")): continue
            rows = self.r.zrange(k, -each, -1, withscores=True); n += 1
            if rows: yield ("hits", key, [[m.decode(), at] for m, at in rows], 86_400 if ":day:" in key else WINDOW)
            if n >= most: return

    def reset(self):
        for k in self.r.scan_iter(self.prefix + "*"): self.r.delete(k)

def make_backend(url: str | None = REDIS_URL):
    if url:
        try: return RedisBackend(url)
        except Exception as e: log.error("REDIS_URL set but redis backend failed (%s) — using in-memory limiter", e)
    return MemoryBackend()

limiter = make_backend()
SlidingWindowLimiter = MemoryBackend  # backwards-compatible name

# ---------- auth buckets: identifier + IP, 15-minute window ----------
WINDOW = 15 * 60
LIMITS = {"otp_request": 5, "otp_verify": 10, "login": 10, "register": 5, "mfa_verify": 8, "export": 3, "appeal": 5, "hiring": 30, "device_code": 30, "handle_check": 30, "sound_clip": 30,
          "refresh": 30,   # renewing a sign-in: per session; the code can't be guessed
          "session_end": 60, "session_end_one": 6}   # many phones share one address; a refused one is tried again later
# The same 15 minutes for one network address. Indian mobile networks put thousands of people behind one, so these only stop a flood;
# guessing is stopped by the limit per account above, by the tries per code and by ato.py.
NET_LIMITS = {"otp_request": 100, "otp_verify": 300, "login": 300, "refresh": 6000, "register": 100, "mfa_verify": 300, "export": 100, "appeal": 100,
              "handle_check": 1000, "session_end": 1000,
              "recovery": 20, "pow": 100, "password": 300}      # only per address: an own count each

def _deny(retry: int):
    raise HTTPException(429, "Too many attempts — try again later", headers={"Retry-After": str(retry)})

# Daily caps on top of the 15-minute buckets (#137: OTP sends per phone/email/IP per day).
DAILY = {"otp_send": 20, "contact_match": 5, "chosen_number": 30, "contact_match_ip": 2000, "contact_search": 30}      # per IP high: mobile networks put many people behind one
NET_DAILY = {"otp_send_sms": 20000, "otp_send_email": 50000}      # a day; only a guard against a flood of paid SMS. A carrier puts thousands of people behind one address,
DAILY.update({"otp_send_sms": 10, "otp_send_email": 20})      # so the real cap is per phone number or address of mail (owner 19 Dec)
def net(ip: str) -> str:
    """The address that is counted. IPv6: the /64, because one phone can take any address inside its own."""
    try: a = ipaddress.ip_address(ip)
    except ValueError: return ip
    if a.version == 4: return ip
    return str(a.ipv4_mapped) if a.ipv4_mapped else str(ipaddress.ip_network((a, 64), strict=False))

def enforce_daily(bucket: str, *keys: str, ip: str = "", cap: int | None = None):
    """keys: people, numbers, addresses of mail. cap: the admin's own number instead of the one above. ip: the network address, with its own higher limit."""
    for k in keys:
        if k and (retry := limiter.hit(f"{bucket}:day:{k}", cap or DAILY[bucket], 86_400)): _deny(retry)
    if ip and (retry := limiter.hit(f"net:{bucket}:day:{net(ip)}", NET_DAILY[bucket], 86_400)): _deny(retry)

def enforce(bucket: str, *keys: str, ip: str = ""):
    """The bucket's limit for each key (an account, a number, a code), and its higher one for the network address. Raises 429 with Retry-After."""
    for k in keys:
        if k and (retry := limiter.hit(f"{bucket}:{k}", LIMITS[bucket], WINDOW)): _deny(retry)
    if ip and (retry := limiter.hit(f"net:{bucket}:{net(ip)}", NET_LIMITS[bucket], WINDOW)): _deny(retry)

# ---------- write buckets: (per-user limit, per-IP limit, window seconds) ----------
# Per-IP limits are higher because many users can share one IP (carrier NAT, offices).
WRITE_LIMITS = {
    "plan_give":      (10, 200, 3600),   # offering one's plan to somebody
    "work":           (60, 6000, 600),   # an employee: taps, leave, expenses. Per address high: a whole kitchen or office taps at once
    "shop_link":      (30, 300, 3600),   # products of other stores: each one asks another site for a page
    "shop_case":      (20, 200, 3600),   # "my side" in the shop, and brand papers
    "licence_price":  (30, 300, 3600),   # an author sets the price for reuse of a post
    "licence_ask":    (20, 200, 3600),   # asks to use a post, and answers
    "message":        (60, 600, 60),     # chat messages / town messages
    "secret_got":     (60, 600, 60),     # a phone says which messages of a secret chat it has
    "shop":           (120, 1200, 60),   # the shop: cart, orders, a store's own changes
    "shop_many":      (10, 60, 600),     # a store adds up to 200 products in one call
    "gameRounds":     (60, 600, 3600),   # a question round inside a game (game_rounds.draw)
    "conv_create":    (20, 200, 600),
    "live_location":  (10, 100, 3600),   # starting a share of one's place in a chat
    "shared_board": (40, 900, 60),      # lines on a shared board
    "live_location_move": (12, 600, 60), # the sharer's phone while it runs
    "my_places": (10, 60, 60),           # Home, Work and others: a person keeps a place
    "walk_beat": (60, 900, 60),          # Walk me home: the walker's phone every few seconds, and at once when a finger lets go
    "lift":           (60, 600, 3600),   # lifts: ask, answer, steps, own-way drops
    "lift_search":    (30, 300, 3600),
    "shop_driver":    (120, 1200, 3600), # a driver's steps, papers and costs; the buyer's wishes
    "shop_place":     (20, 2000, 60),    # a driver's phone while a job runs, and the list of jobs
    "play_verify":    (20, 2000, 600),   # a phone asks us to look at a Google Play purchase
    "upi_request":    (10, 100, 3600),   # payment requests in a chat (chat_upi.ask)
    "post":           (30, 300, 600),
    "trust_write":    (10, 100, 3600),   # R123 vault documents, files and checks (vibeloop2)
    "comment":        (30, 300, 600),
    "edge":           (300, 30000, 600),   # follow / like / save / block toggles (scale suite: were unlimited)
    "react":          (300, 30000, 600),   # post reactions, comment likes. Per IP high: a college/office NAT or mobile CGNAT is many people
    "game_tick":      (1200, 12000, 60),  # R77 real-time games: ~20 ticks a second per player, never stored
    "game_move":      (80, 800, 60),      # R77 turn moves (vs computer: each one costs a search)
    "game_match":     (30, 300, 600),     # R77 matchmaking requests
    "search_click":   (30, 300, 86400),   # R71 search clicks: 30 a day per person count at most
    "report_repeat":  (120, 1200, 3600),  # the same report sent again (POST /speakup with an id): not a new one, still not an open door
    "report":         (20, 200, 3600),
    "ad_estimate":    (10, 100, 600),     # R113: a reach estimate can count many accounts (vibeloop2 MED); cached 10 min per targeting
    "assistant":      (60, 6000, 3600),      # per address: accounts older than a day (many real people share one on mobile networks); newer ones together: NEW_PER_IP
    "rji_voice":      (40, 400, 3600),      # R192: each call runs whisper or Piper on our CPU (per hour, per person and per address)
    "party_join":     (20, 200, 3600),     # party codes: too few tries to guess one
    "party_invite":   (30, 300, 3600),     # invites by number always answer "sent"
    "sound_try":      (40, 400, 3600),     # clear sound: each one runs FFmpeg for seconds
    "studio_write":   (20, 200, 3600),   # R132 writing help: each one keeps the text model busy for seconds
    "insights":       (120, 600, 3600),   # creator insights / growth / audience reads (R53)   # Saathi questions (R44 item 10): its own bucket, no longer the reports one   # /reports + /speakup (speakup also has a daily cap)
    "friend_request": (30, 300, 3600),
    "upload_init":    (60, 600, 3600),   # /uploads (resumable start) + /media
    "status":         (30, 300, 3600),
    "ownlook":        (30, 300, 3600),      # own looks of the smart filters
    "ping":           (60, 600, 3600),
    "orbit_share":    (20, 200, 3600),   # Orbit Map share starts (each notifies friends)
    "search":         (120, 3000, 60),     # search v3 queries per minute (typing-as-you-search included)
    "search_page":    (60, 1500, 60),      # R187: "show more" pages of one search kind per minute (a late page reads more rows)
    "photo_sticker":  (10, 60, 600),      # cutting a sticker out of an own photo (social_more)
    "duo":            (20, 200, 3600),    # asking a friend for a video feed for two
    "message_key":    (10, 60, 3600),     # a stranger's key for a first message
    "listen_together": (60, 600, 60),     # play, pause, next in a song heard together
    "friend_photo":   (10, 100, 3600),    # a photo for a friend's post
    "code_post":      (30, 200, 3600),    # locking a post with a secret code
    "unlock":         (30, 120, 3600),    # trying a post's secret code
    "chosen":         (30, 300, 60),       # changing who a Drop is for, and saved groups, per minute
    "private_link":   (30, 300, 60),       # L744: making or opening a private share link, per minute
    "lead_reveal":    (30, 300, 60),       # L1452: revealing a lead's masked phone/email, per minute
    "chatmove":       (130, 1300, 600),    # pieces of a chat history moving to a new phone (two full moves)
    "handoff":        (30, 300, 60),       # owner 12 Dec (e): sending text/files to your own devices, per minute
    "reelsuggest":    (30, 300, 60),       # owner 12 Dec (c): reel hashtag/caption suggestions, per minute
    "pref":           (120, 1200, 3600),   # content preferences (Not interested, mute, hide)
    "promo_event":    (300, 30000, 3600),
    "coupon":         (20, 400, 3600),    # trying coupon codes
    "fee_quote":      (60, 600, 3600),     # GET /money/fee-quote: rates may be per creator; no bulk reading of every creator's rate  # POST /promos/events batches + announcement acks (automatic while browsing; many people share one IP)
    "link_preview":   (30, 300, 60),       # GET /link-preview: each miss fetches a page (cached a day after)
    "sealed_keys":    (20, 200, 3600),     # R23 (b): POST /keys/upload (device keys, one-time keys): a phone tops up a few times an hour
    "sealed_query":   (120, 1200, 600),    # R23 (b): POST /keys/query (device lists of people one shares a chat with)
    "sealed_claim":   (120, 1200, 3600),   # R23 (b): POST /keys/claim (plus the per-device 5 an hour inside)
    "sealed_send":    (120, 1200, 60),     # R23 (b): PUT /sendToDevice (key shares to group members' devices)
    "call_summary":   (20, 200, 3600),   # a call summary as PDF or Word, or its link
    "chat_export":    (3, 30, 3600),     # R21 chat PDF export: 3 per person per hour  # POST /promos/events batches + announcement acks (automatic while browsing; many people share one IP)
    "invite_item":    (30, 200, 3600),   # shared items: inviting people to a shared list or item (was added at request time, so the admin settings missed it)
}

def client_ip(req: Request) -> str:
    """X-Forwarded-For can be written by the caller: honoured only with TRUST_PROXY=1, and then counted from the RIGHT. Each proxy adds the address it saw at the end,
    so only the last ones (TRUST_PROXY_HOPS) are ours to believe; whatever stands before them would let one person look like thousands and dodge every limit."""
    if TRUST_PROXY:
        seen = [x for part in req.headers.getlist("x-forwarded-for") for v in part.split(",") if (x := v.strip())]
        if seen: return seen[-min(TRUST_PROXY_HOPS, len(seen))][:64]
    return req.client.host if req.client else ""

ADMIN_KEYS = {"react": ("limits.reactRatePerUser10m", "limits.reactRatePerIp10m"), "edge": ("limits.edgeRatePerUser10m", "limits.edgeRatePerIp10m")}   # R96: admin keys win


_REGISTERED = dict(WRITE_LIMITS)   # the values the admin keys were registered with (user_app.SETTINGS defaults), taken once at import


def rate_keys(bucket: str) -> tuple[str, str]:
    """R96 write-rate table: every bucket's admin keys (edge/react keep their earlier names)."""
    return ADMIN_KEYS.get(bucket) or (f"limits.rate.{bucket}.perUser", f"limits.rate.{bucket}.perIp")


def rate_range(bucket: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """Security floor and ceiling around the code default, so an admin can tune but never switch a limit off or lock people out:
    per person d/10 .. d*10, per IP d/10 .. d*100 (shared IPs). Reports and game ticks never go below the default: reporting harm is never made harder, and live games need their tick rate."""
    if bucket == "react" or bucket == "edge": return (10, 100_000), (100, 10_000_000)      # as set when these keys were made (vibeloop8)
    pu, pi, _ = WRITE_LIMITS[bucket]
    keep = bucket in ("report", "report_repeat", "game_tick")      # never below the default: reporting harm; live games need ~20 ticks a second (vibeloop5)
    return ((pu if keep else max(1, pu // 10), pu * 10), (pi if keep else max(1, pi // 10), pi * 100))


def admin_limits(db, bucket: str, u=None) -> tuple[int, int] | None:
    """(per person, per IP) from the admin keys of this bucket, clamped to rate_range; the code value when unset or unreadable."""
    if bucket not in WRITE_LIMITS: return None
    from .user_app import setting
    pu, pi, _ = WRITE_LIMITS[bucket]; ku, ki = rate_keys(bucket); (ul, uh), (il, ih) = rate_range(bucket); ru, ri, _ = _REGISTERED.get(bucket, (None, None, None))
    def get(k, d, reg, lo, hi):
        try:
            v = setting(db, k, None)   # base layer only: no per-person config resolve (a follower count) on every like, and no zone a person could move into
            if v is None or v == reg: return d   # nothing set by an admin (the registered default): the code's WRITE_LIMITS, read live (one source)
            return max(lo, min(int(v) or d, hi))
        except (TypeError, ValueError): return d
    return get(ku, pu, ru, ul, uh), get(ki, pi, ri, il, ih)


DEVICE_TIMES = 3      # L64: one phone may write as much as 3 accounts (a family's shared phone), not as much as a farm of accounts on one phone


NEW_PER_IP = {"assistant": 600}      # questions to RAJI from all accounts younger than NEW_MS behind one address, together: a farm of fresh accounts gets no more than before
NEW_MS = 86_400_000

def new_key(bucket: str) -> str: return f"limits.rate.{bucket}.perIpNew"

def new_range(bucket: str) -> tuple[int, int]: return max(1, NEW_PER_IP[bucket] // 10), NEW_PER_IP[bucket] * 10

def _new_limit(db, bucket: str) -> int:
    from .user_app import setting
    (lo, hi), d = new_range(bucket), NEW_PER_IP[bucket]
    try: v = setting(db, new_key(bucket), None); return d if v is None else max(lo, min(int(v), hi))
    except (TypeError, ValueError): return d


# How often an address limit was reached: a number a day and bucket, never an address or a person. Counted in memory and written now and then, so a flood isn't a flood of writes.
_reached: dict[str, int] = {}; _reached_at = [0.0]; _reached_lock = threading.Lock(); REACHED_NS, REACHED_EVERY = "ipLimitReached", 5.0

def note_reached(bucket: str, flush: bool = False) -> None:
    from datetime import datetime, timedelta, timezone
    with _reached_lock:
        if bucket: k = f"{datetime.now(timezone(timedelta(hours=5, minutes=30))):%Y-%m-%d}:{bucket}"; _reached[k] = _reached.get(k, 0) + 1
        if not _reached or not flush and time.monotonic() - _reached_at[0] < REACHED_EVERY: return
        out = dict(_reached); _reached.clear(); _reached_at[0] = time.monotonic()
    try:
        from sqlalchemy import text
        from .db import SessionLocal
        with SessionLocal() as db:
            for k, n in sorted(out.items()):
                db.execute(text("""INSERT INTO kv (ns, key, value) VALUES (:s, :k, json_build_object('n', CAST(:n AS bigint)))
                                   ON CONFLICT (ns, key) DO UPDATE SET value = json_build_object('n', COALESCE((kv.value->>'n')::bigint, 0) + :n)"""), {"s": REACHED_NS, "k": k, "n": n})
            db.commit()
    except Exception:
        with _reached_lock:
            for k, n in out.items(): _reached[k] = _reached.get(k, 0) + n      # tried again later; counting never stands in the way

def reached(db, bucket: str, days: int = 7) -> list[dict]:
    """The last days with their count, for staff."""
    from sqlalchemy import select
    from . import models as M
    note_reached("", flush=True)
    rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == REACHED_NS, M.KV.key.endswith(":" + bucket, autoescape=True)).order_by(M.KV.key.desc()).limit(days)).all()
    return [{"day": k.split(":")[0], "times": int((v or {}).get("n") or 0)} for k, v in rows]


def enforce_write(bucket: str, user_id: str, ip: str, db=None, u=None, device: str = ""):
    per_user, per_ip, window = WRITE_LIMITS[bucket]
    if db is not None and (a := admin_limits(db, bucket, u)): per_user, per_ip = a
    if user_id and (retry := limiter.hit(f"w:{bucket}:u:{user_id}", per_user, window)): _deny(retry)
    if ip and db is not None and u is not None and bucket in NEW_PER_IP and int(time.time() * 1000) - (u.created_at or 0) < NEW_MS:
        if retry := limiter.hit(f"w:{bucket}:ipnew:{ip}", _new_limit(db, bucket), window): note_reached(bucket); _deny(retry)
    if ip and (retry := limiter.hit(f"w:{bucket}:ip:{ip}", per_ip, window)):
        if bucket in NEW_PER_IP: note_reached(bucket)
        _deny(retry)
    if device and db is not None and _device_on(db, u) and (retry := limiter.hit(f"w:{bucket}:d:{device[:64]}", per_user * DEVICE_TIMES, window)): _deny(retry)


def _device_on(db, u) -> bool:
    """features.deviceRateLimit (OFF): also count writes per phone (the app's x-device-id). A header can be changed, so this only slows
    many accounts on one unchanged phone; the per-account and per-IP limits stay the real fence."""
    from .realtime import feature
    return feature(db, u, "deviceRateLimit")

# ---------- public reads: per client IP only (security O3, denial of service; generous because many people share one IP) ----------
IP_LIMITS = {                     # (requests per IP, window seconds)
    "theme_preview": (120, 60),
    "site_form":     (30, 3600),    # POST /_site/s/{slug}/form: a LoopVib Sites contact form, thirty an hour from one address (the shared floor of every public bucket)
    "promo_link":    (300, 60),     # GET /l/{code}: many people behind one address open the same poster
    "passkey":       (120, 60),     # POST /auth/passkey/*: nothing to guess, and many people share one IP
    "trust_catalogue": (120, 60),   # GET /trust/seals/catalogue (R123, public)     # GET /themes/{code}: a shared theme's preview; codes can't be guessed in bulk (vibeloop5)
    "own_events": (1200, 60),       # POST /own-apps/events/{id}: signed messages of our own apps' servers
    "partner_feed": (120, 60),      # POST /partner-api/compare/feed (signed by the partner; 500 products a call)
    "help_vote":    (60, 3600),     # POST /public/help/ask/vote: Ask LoopVib "was this helpful", per IP
    "help_search":  (300, 60),      # GET /support/help/search (300: a college or office NAT searching at once, vibeloop2)
    "geo":          (300, 60),      # GET /geo/pin/{pin}, /geo/zones-of (forms look up as people type)
    "measure":      (3000, 60),     # POST /measure/conversions, GET /measure/px.gif (an advertiser's server or many visitors behind one IP)
    "sandbox_pay":  (30, 60),
    "story3d_guest": (60, 3600),    # POST /invitation/{token}/reply and /report: guests of one house or hall behind one address
    "web_promo":    (120, 60),      # GET /public/promos/web: the public site asks once a page load
    "public_festival": (60, 60),    # GET /public/festival: the day's line of the website's home page, asked once per opening
    "public_legal": (60, 60),       # GET /public/legal: the registered business name, cached; a page load asks once (R111a)
    "track_link":   (60, 60),       # GET/POST /t/{token}: an order's tracking link (track_links.py); passwords can't be tried in bulk
    "cert_verify":  (60, 60),       # GET /certificates/{no}: no guessing numbers in bulk       # GET/POST /sandbox/pay/{oid} (staging test checkout)
}

def ip_limit(bucket: str):
    """FastAPI dependency for a public route: refuses with 429 + Retry-After past IP_LIMITS[bucket] from one client IP."""
    IP_LIMITS[bucket]   # an unknown bucket fails at import, not on the first request
    def dep(req: Request):
        per_ip, window = IP_LIMITS[bucket]; ip = client_ip(req)
        if ip and (retry := limiter.hit(f"ip:{bucket}:{ip}", per_ip, window)): _deny(retry)
    return dep

def write_limit(bucket: str):
    """FastAPI dependency: authenticated write endpoint limited per user and per IP. Returns the current user."""
    from .security import current_user
    from .db import get_db
    WRITE_LIMITS[bucket]   # an unknown bucket fails at import
    def dep(req: Request, u=Depends(current_user), db=Depends(get_db)):
        enforce_write(bucket, u.id, client_ip(req), db, u, req.headers.get("x-device-id") or "")   # R96: the admin's value for this bucket (clamped), else the code's
        if bucket != "report" and (u.profile or {}).get("teen"):  # DPDP s9: under-18 writes wait for guardian consent (switch on); reporting harm never waits
            from .db import SessionLocal
            from .routes_trust import consent_block
            db = SessionLocal()
            try: consent_block(db, u)
            finally: db.close()
        return u
    dep.__name__ = f"write_limit_{bucket}"
    return dep
