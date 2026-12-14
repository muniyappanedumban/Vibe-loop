"""How often a Drop was opened on the public website (the app's Insights show "… app · … web"; features["publicSite.views"], OFF: nothing is counted).
Kept apart from Post.views: ranking and creator numbers use that one, and anybody can open a web page with made-up browsers.
One visitor counts once in 24 hours. Who it was isn't stored: the limiter holds a keyed hash of address and browser for that time."""
import hashlib, hmac, logging, re
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()
log = logging.getLogger("vibeloop.web_views")
KEY, NS, DAY = "publicSite.views", "webviews", 86_400; PER_IP = 1000      # opens of one address a day (a mobile network puts many people behind one) · KV key: the Drop's id
BOT = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|telegram|curl|wget|python|headless", re.I)


def count(req: Request, db: Session, pid: str) -> None:
    """Called when the page is ready. It never stops the page."""
    try:
        from .public_discover import on
        agent = req.headers.get("user-agent", "")
        if not on(db, KEY) or not agent or BOT.search(agent): return
        from .hmac_keys import subkey
        from .kvutil import kv_lock
        from .ratelimit import client_ip, limiter
        mac = lambda x: hmac.new(subkey("webviews"), x.encode(), hashlib.sha256).hexdigest()[:24]      # noqa: E731
        ip = client_ip(req)
        if limiter.hit(f"webview:ip:{mac(ip)}", PER_IP, DAY) or limiter.hit(f"webview:{mac(f'{pid}|{ip}|{agent}')}", 1, DAY): return      # the address first: made-up browsers fill nothing
        r = kv_lock(db, NS, pid, {"total": 0}); r.value = {"total": int(r.value.get("total") or 0) + 1}; db.commit()
    except Exception as e: db.rollback(); log.warning("web view not counted (%s)", type(e).__name__)


@router.get("/posts/{pid}/web-views")
def web_views(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The author's own Drop only."""
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    r = db.get(M.KV, (NS, p.id))
    from .public_discover import on
    return {"postId": p.id, "on": on(db, KEY), "appViews": p.views or 0, "webViews": int((r.value if r else {}).get("total") or 0)}
