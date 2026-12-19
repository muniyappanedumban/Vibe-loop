"""Link previews (ONE LIST 191): GET /link-preview?url=https://… → {url, domain, title, description, image, siteName}.

OFF by default (features.linkPreviews). The server fetches the page itself, with no paid service, so it must never be
turned into a way of reaching inside our own network (SSRF):
  - https only, no user:pass, no IP-literal hosts, no .local/.internal…, and admin-blocked domains refused (clean_link,
    shared with link posts);
  - every connection is checked at connect time: the host is resolved, and the connection goes to the checked address
    itself, so a DNS answer that changes between the check and the connect can't slip in. Any address that isn't public
    (private, loopback, link-local, multicast, reserved, carrier-grade NAT, IPv4-mapped, unspecified) refuses the whole
    preview;
  - redirects are followed by hand, at most 3, and each new URL passes clean_link again;
  - 4 s in all, at most 512 KB read, text/html only; nothing is executed; the image URL is only returned, never fetched;
  - only ports 80/443 (also after redirects, and again at connect time), so nobody can probe other ports through us;
  - results are cached for a day per URL (fragment dropped, host lower-cased), refusals for 10 min, slow pages for 60 s;
  - the og:image address is returned, not proxied: a viewer's phone that shows it loads it from that site, which then sees the
    viewer's IP. That's why the feature is OFF by default; proxying it through the media pipeline is a later step (LK4).
Words only, nothing about the person asking is sent (no cookies, a plain User-Agent).
"""
import hashlib, html, ipaddress, re, socket, time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpcore
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("linkPreviews", False)
NS = "linkpreview"
TIMEOUT_S, MAX_BYTES, MAX_REDIRECTS = 4.0, 512 * 1024, 3
OK_TTL_MS, FAIL_TTL_MS, SLOW_TTL_MS = 86_400_000, 600_000, 60_000
PORTS = (None, 80, 443)          # no port scanning through us (vibeloop3 LK1): only the web's own ports, on every hop
KEEP_ROWS = 5000                 # cached previews kept; older ones are removed as new ones are written (LK2)
UA = "VibeLoopLinkPreview/1.0 (+https://vibeloop.app)"
CGNAT = ipaddress.ip_network("100.64.0.0/10")


class Gone(HTTPException):
    """The site itself said the page isn't there any more (404 or 410)."""


class Answered(HTTPException):
    """The site is there and said no (a sign-in, a robot check): not a dead link."""
    status = 0

class Refused(Exception):
    """The address isn't public: no preview."""


def public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped: a = a.ipv4_mapped
    if isinstance(a, ipaddress.IPv4Address) and a in CGNAT: return False
    return a.is_global and not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved or a.is_unspecified)


def resolve(host: str, port: int) -> list[str]:
    try: infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror: raise Refused("no such host")
    ips = list(dict.fromkeys(i[4][0] for i in infos))
    if not ips or not all(public_ip(ip) for ip in ips): raise Refused("not a public address")   # one bad answer is enough to refuse
    return ips


class CheckedBackend(httpcore.SyncBackend):
    """Connects only to an address that was checked a moment ago, by number, so DNS can't change between check and connect.
    TLS still verifies the certificate for the real host name (httpcore passes it as server_hostname)."""
    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        if port not in (80, 443): raise Refused("port")
        return super().connect_tcp(resolve(host, port)[0], port, timeout, local_address, socket_options)


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.meta: dict[str, str] = {}; self.title = ""; self._in_title = False
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            k = (a.get("property") or a.get("name") or "").lower()
            if k in ("og:title", "og:description", "og:image", "og:site_name", "twitter:title", "twitter:description", "twitter:image", "description") and k not in self.meta:
                self.meta[k] = a.get("content", "")
        elif tag == "title": self._in_title = True
    def handle_endtag(self, tag):
        if tag == "title": self._in_title = False
    def handle_data(self, data):
        if self._in_title and len(self.title) < 300: self.title += data


def _text(s: str, n: int) -> str | None:
    s = re.sub(r"\s+", " ", html.unescape(s or "")).strip(); return s[:n] or None


def parse(body: bytes, base_url: str, charset: str = "utf-8") -> dict:
    p = _Meta()
    try: p.feed(body.decode(charset, "replace")); p.close()
    except Exception: pass
    m = p.meta
    img = m.get("og:image") or m.get("twitter:image") or ""
    img = urljoin(base_url, img) if img else ""
    if urlparse(img).scheme != "https": img = ""          # only https images, and only their address
    return {"title": _text(m.get("og:title") or m.get("twitter:title") or p.title, 200), "description": _text(m.get("og:description") or m.get("twitter:description") or m.get("description"), 400),
            "image": img[:500] or None, "siteName": _text(m.get("og:site_name"), 80)}


def norm(url: str) -> str:
    """The cache key's form: no fragment, host lower-cased (LK3)."""
    p = urlparse(url.strip()); return p._replace(fragment="", netloc=p.netloc.lower()).geturl()


def checked(db: Session, url: str) -> str:
    from .routes_post_kinds import clean_link
    out = clean_link(db, url)["url"]
    try: port = urlparse(out).port
    except ValueError: port = -1
    if port not in PORTS: raise HTTPException(400, "That link can't be previewed")
    return out


def _charset(ctype: str) -> str:
    m = re.search(r"charset=([\w.:-]+)", ctype)
    try: return (__import__("codecs").lookup(m.group(1)).name) if m else "utf-8"
    except LookupError: return "utf-8"


def fetch(db: Session, url: str, pool=None, *, check=None, types=("text/html",), most: int = MAX_BYTES, raw: bool = False) -> dict:
    """The page's preview, or raises HTTPException(400/422). pool: injectable for tests.
    For the shop (shop_links.py): check = a stricter rule asked at every hop, types and most = what may be read, raw = the bytes come back as they are ("body", "type")."""
    start = time.monotonic(); checked = check or globals()["checked"]; cur = checked(db, url)
    own = pool is None
    pool = pool or httpcore.ConnectionPool(network_backend=CheckedBackend(), retries=0, max_connections=2)
    try:
        for _ in range(MAX_REDIRECTS + 1):
            left = TIMEOUT_S - (time.monotonic() - start)
            if left <= 0: raise HTTPException(422, "That page took too long")
            db.commit()      # nothing is held while the page is fetched
            t = {"connect": left, "read": left, "write": left, "pool": left}
            try:
                with pool.stream("GET", cur, headers=[(b"User-Agent", UA.encode()), (b"Accept", ", ".join(types).encode())], extensions={"timeout": t}) as r:
                    if r.status in (301, 302, 303, 307, 308):
                        loc = dict((k.lower(), v) for k, v in r.headers).get(b"location", b"").decode("latin-1")
                        if not loc: raise HTTPException(422, "That page couldn't be read")
                        cur = checked(db, urljoin(cur, loc)); continue       # every hop is checked like the first
                    if r.status in (404, 410): raise Gone(422, "That page isn't there any more")
                    if r.status != 200: e = Answered(422, "That page couldn't be read"); e.status = r.status; raise e
                    ctype = dict((k.lower(), v) for k, v in r.headers).get(b"content-type", b"").decode("latin-1").lower()
                    if not any(t in ctype for t in types): raise HTTPException(422, "That link isn't a web page")
                    body = bytearray()
                    for chunk in r.iter_stream():
                        body += chunk
                        if len(body) >= most: break
                        if time.monotonic() - start > TIMEOUT_S: raise HTTPException(422, "That page took too long")
                    if raw: return {"body": bytes(body[:most]), "type": ctype, "url": cur, "full": len(body) < most}
                    return {**parse(bytes(body[:MAX_BYTES]), cur, _charset(ctype)), "url": cur, "domain": (urlparse(cur).hostname or "").removeprefix("www.")}
            except Refused: raise HTTPException(400, "That link can't be previewed")
            except HTTPException: raise
            except Exception: raise HTTPException(422, "That page couldn't be read")
        raise HTTPException(422, "Too many redirects")
    finally:
        if own: pool.close()


def prune(db: Session, now: int):
    """Keeps the cache bounded (LK2): when there are more than KEEP_ROWS, expired ones go first, a batch at a time."""
    from sqlalchemy import func, select
    if (db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS)) or 0) <= KEEP_ROWS: return
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(500)).all():
        if (r.value or {}).get("until", 0) <= now: db.delete(r)


@router.get("/link-preview")
def link_preview(req: Request, url: str = Query(..., max_length=500), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .ratelimit import enforce_write, client_ip
    if not feature(db, u, "linkPreviews"): raise HTTPException(403, "Link previews are turned off")
    enforce_write("link_preview", u.id, client_ip(req))
    key = hashlib.sha256(norm(url).encode()).hexdigest()[:40]; now = M.now_ms()
    row = db.get(M.KV, (NS, key))
    if row and (row.value or {}).get("until", 0) > now:
        v = row.value
        if v.get("error"): raise HTTPException(v.get("status", 422), v["error"])
        return v["preview"]
    try: out = fetch(db, url); val = {"preview": out, "until": now + OK_TTL_MS}
    except HTTPException as e:
        out = None; err = e; slow = e.status_code == 422 and "too long" in str(e.detail)
        val = {"error": str(e.detail), "status": e.status_code, "until": now + (SLOW_TTL_MS if slow else FAIL_TTL_MS)}
    if row: row.value = val
    else: db.add(M.KV(ns=NS, key=key, value=val)); prune(db, now)
    db.commit()
    if out is None: raise err
    return out
