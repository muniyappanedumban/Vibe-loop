"""Signed links to files that aren't published, for an answer that has ALREADY checked who reads it. Nothing here asks who the reader is.
A link opens the file for whoever has it until it ends (routes_media.signed_attachment: up to two windows of MEDIA_LINK_TTL_SEC), so it is never stored: stored is the plain link."""
import re
from sqlalchemy.orm import Session
from . import models as M

PRIVATE_TTL_SEC = 300      # 5 minutes: enough for a phone to load a screen; a list kept open longer asks again


def plain(url):
    """What a client sends back: our own signature taken off exactly (?exp=<n>&sig=<hex>), nothing else changed. Anything else with a query stays as it is (and is refused where only /media/<name> fits)."""
    if isinstance(url, str) and (m := re.fullmatch(r"(/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5})\?exp=\d{1,12}&(?:sig=[0-9a-f]{1,64}|gc=[A-Za-z0-9_]{1,40}&gv=[A-Za-z0-9_]{1,40}&gsig=[0-9a-f]{1,64})", url)): return m.group(1)
    return url


def _file(db: Session, url) -> M.MediaFile | None:
    from .routes_media import NAME_RE
    mt = NAME_RE.match(url[7:]) if isinstance(url, str) and url.startswith("/media/") else None
    return db.get(M.MediaFile, mt.group(1)) if mt else None


def link(db: Session, url, owner: str | None):
    """The link to show. Signed only for a clean file of `owner` (the person who put it there) that was given to nobody in private: not a Zap, not sent in a chat, not evidence or a proof
    (media_publish.private_use; those have their own ways). Anything else comes back as it is and opens nothing, also from an old row. A public file needs no signature."""
    f = _file(db, url)
    if f is None or f.public or f.scan_status != "clean" or owner is None or f.owner_id != owner: return url
    from .media_publish import private_use
    if private_use(db, f): return url
    import time
    from .routes_media import _media_sig
    name = url[7:]; exp = int(time.time()) + PRIVATE_TTL_SEC      # one window, no grace: access that ends ends within this time
    return f"{url}?exp={exp}&sig={_media_sig(name, exp)}"


def links(db: Session, urls, owner: str | None) -> list:
    return [link(db, x, owner) for x in urls] if isinstance(urls, list) else []


def view(db: Session, urls, owner: str | None) -> dict:
    """{plain link: link that opens} for an answer to the owner: the plain one stays where it was (the app sends it back when it saves), this is only for showing."""
    out = {}
    def walk(x):
        if isinstance(x, str):
            if x.startswith("/media/") and x not in out and (s := link(db, x, owner)) != x: out[x] = s
        elif isinstance(x, list):
            for y in x: walk(y)
        elif isinstance(x, dict):
            for y in x.values(): walk(y)
    walk(urls); return out
