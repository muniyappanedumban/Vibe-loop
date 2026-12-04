"""The other app's server, as VibeLoop sees it. NotConnected unless staff connected the partner in Admin -> Plugs (see connector). Nothing here invents an order, a price or a state.
A real one is written when a partner gives a connection; it must be idempotent on `key` and able to say what became of one."""
from dataclasses import dataclass

APPS = {"food": "Food partner", "ride": "Ride partner"}   # ids; the names people see are admin settings (onetap.partners.<id>.name), these are the defaults


from . import config_resolver as _CR
_CR.BASE.setdefault("onetap", {"partners": {a: {"name": ""} for a in APPS}})   # admin: onetap.partners.<id>.name ("" = the default above)
_CR.TOP_KEYS.setdefault("onetap", dict)


def name_of(db, app: str) -> str:
    """The partner's name as the admin typed it (R111/R114: no outside brand in code)."""
    v = None
    if db is not None:      # not one of user_app's settings, so read from the layers themselves
        p = (_CR.resolve(db, None).get("onetap") or {}).get("partners"); p = p.get(app) if isinstance(p, dict) else None
        v = p.get("name") if isinstance(p, dict) else None
    return v.strip()[:40] if isinstance(v, str) and v.strip() else APPS[app]

class NotConnectedError(Exception):
    def __init__(self, app: str): self.app = app; super().__init__(f"{APPS[app]} isn't connected yet.")
class Refused(Exception):
    """The other app said no, in words for the person. Nothing was placed."""
class Changed(Exception):
    """The total isn't what the person agreed to. Nothing was placed."""
    def __init__(self, total_minor: int, currency: str): self.total_minor, self.currency = total_minor, currency; super().__init__("The total has changed. Please look at it again.")

@dataclass(frozen=True)
class Answer:
    ref: str; state: str; total_minor: int; currency: str; text: str

class NotConnected:
    connected = False
    def __init__(self, app: str): self.app = app
    def catalog(self, *_a, **_k): raise NotConnectedError(self.app)
    def quote(self, *_a, **_k): raise NotConnectedError(self.app)
    def place(self, *_a, **_k): raise NotConnectedError(self.app)
    def ask(self, *_a, **_k): raise NotConnectedError(self.app)
    def event(self, *_a, **_k): raise NotConnectedError(self.app)

# ---- The real connection (owner 4 Dec: the owner's own food and ride apps). It is used ONLY when staff have, in Admin -> Plugs,
# filled in that partner's address (https) and key AND switched it on. Otherwise: NotConnected, and nothing is called.
# Plugs entry per app: food -> "foodOrders", ride -> "cabs" (routes_integrations.PARTNERS). The key is stored encrypted there.
# The partner's side of the contract (written for the partner, VibeLoop's own protocol):
#   every request carries X-Client: vibeloop, X-Key-Id: <apiKey>, X-Timestamp: <unix seconds>,
#   X-Signature: hex HMAC-SHA256(<apiSecret, or apiKey when there is none>, "<timestamp>.<METHOD>.<path>.<body>")
#   GET  /v1/catalog?zone=                     -> {"items": [...]}
#   POST /v1/quote   {"from":{lat,lng},"to":{lat,lng}} -> {"options":[{product, etaMin, priceMinor, currency, asOf}]}
#   POST /v1/orders  Idempotency-Key: <key>  {"user","items","agreedTotal","currency"} -> 200 {ref, state, totalMinor, currency, text}
#                    409 {"code":"refused","message"} | {"code":"changed","totalMinor","currency"}
#   GET  /v1/orders/<key>                       -> 200 as above | 404 (doesn't know it)
import hashlib as _hl, hmac as _hm, ipaddress as _ip, json as _js, time as _t
from urllib.parse import urlsplit as _us

PLUG = {"food": "foodOrders", "ride": "cabs"}
STATES = ("placed", "accepted", "on_the_way", "done", "delivered", "cancelled", "refused")
TIMEOUT = 8.0
_transport = None          # tests put a fake partner here (httpx.MockTransport); never set in the app

def safe_url(url) -> str | None:
    """https only, a real host name: no IP address, no localhost, no user:password, no query. Else None (= not connected)."""
    if not isinstance(url, str) or not url.strip(): return None
    try: u = _us(url.strip())
    except ValueError: return None
    h = (u.hostname or "").lower()
    if u.scheme != "https" or not h or "." not in h or u.username or u.password or u.query or u.fragment: return None
    if h == "localhost" or h.endswith(".localhost") or h.endswith(".local") or h.endswith(".internal"): return None
    try: _ip.ip_address(h.strip("[]")); return None
    except ValueError: pass
    return url.strip().rstrip("/")

class Partner:
    """A partner server, spoken to only over the contract above. Every failure is an exception: nothing is ever made up."""
    connected = True
    def __init__(self, app: str, base: str, key: str, secret: str):
        import httpx
        self.app, self.base, self.key, self.secret = app, base, key, (secret or key).encode()
        self.http = httpx.Client(base_url=base, timeout=TIMEOUT, follow_redirects=False, transport=_transport)
    def _call(self, method: str, path: str, body=None, headers=None):
        raw = "" if body is None else _js.dumps(body, separators=(",", ":"), ensure_ascii=False)
        ts = str(int(_t.time())); full = _us(self.base).path.rstrip("/") + path.split("?")[0]
        sig = _hm.new(self.secret, f"{ts}.{method}.{full}.{raw}".encode(), _hl.sha256).hexdigest()
        h = {"X-Client": "vibeloop", "X-Key-Id": self.key, "X-Timestamp": ts, "X-Signature": sig, **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})}
        return self.http.request(method, self.base + path, content=raw.encode() if body is not None else None, headers=h)
    @staticmethod
    def _answer(j: dict) -> Answer:
        st = j.get("state")
        if st not in STATES: raise ValueError("unknown state from the partner")
        tot = j.get("totalMinor"); cur = j.get("currency")
        if not isinstance(tot, int) or isinstance(tot, bool) or tot < 0 or not (isinstance(cur, str) and len(cur) == 3): raise ValueError("bad total from the partner")
        return Answer(str(j.get("ref") or "")[:80], st, tot, cur.upper(), str(j.get("text") or "")[:4000])
    def catalog(self, zone: str | None = None):
        r = self._call("GET", "/v1/catalog" + (f"?zone={zone}" if zone else "")); r.raise_for_status(); return r.json().get("items") or []
    def quote(self, start, to):
        r = self._call("POST", "/v1/quote", {"from": {"lat": start[0], "lng": start[1]}, "to": {"lat": to[0], "lng": to[1]}})
        if r.status_code == 409: raise Refused(str((r.json() or {}).get("message") or "Not available here")[:200])
        r.raise_for_status(); rows = r.json().get("options") or []
        out = []
        for o in rows:
            if not (isinstance(o.get("priceMinor"), int) and isinstance(o.get("currency"), str) and o.get("product")): continue      # a price we can't read is not shown
            out.append({"product": str(o["product"])[:60], "etaMin": o.get("etaMin"), "priceMinor": o["priceMinor"], "currency": o["currency"][:3].upper(), "asOf": o.get("asOf")})
        return out
    def place(self, key: str, user: str, items: list, agreed_total: int, currency: str) -> Answer:
        r = self._call("POST", "/v1/orders", {"user": user, "items": items, "agreedTotal": agreed_total, "currency": currency}, {"Idempotency-Key": key})
        if r.status_code == 409:
            j = r.json() or {}
            if j.get("code") == "changed" and isinstance(j.get("totalMinor"), int): raise Changed(j["totalMinor"], str(j.get("currency") or currency)[:3])
            raise Refused(str(j.get("message") or "The partner said no")[:200])
        r.raise_for_status(); return self._answer(r.json())
    def ask(self, key: str) -> Answer | None:
        r = self._call("GET", f"/v1/orders/{key}")
        if r.status_code == 404: return None
        r.raise_for_status(); return self._answer(r.json())
    def event(self, *_a, **_k): raise NotConnectedError(self.app)      # partners don't push to us yet: "ask" is how a state is learnt

def connector(app: str, db=None):
    """NotConnected unless staff filled in the address and key for this partner AND switched it on (Admin -> Plugs)."""
    if app not in PLUG: return NotConnected(app)
    from .routes_integrations import get_config
    own = db is None
    if own:
        from .db import SessionLocal
        db = SessionLocal()
    try: cfg = get_config(db, PLUG[app])
    except Exception: cfg = None
    finally:
        if own: db.close()
    if not cfg or cfg.get("enabled") is not True: return NotConnected(app)
    base = safe_url(cfg.get("apiUrl"))
    if not base or not cfg.get("apiKey"): return NotConnected(app)
    return Partner(app, base, cfg["apiKey"], cfg.get("apiSecret") or "")
