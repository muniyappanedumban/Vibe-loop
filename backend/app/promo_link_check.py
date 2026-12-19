"""Does the page a promotion opens still exist? (owner 17 Dec, brand banners: a tap opens the brand's own page; a dead or bad link is told to staff and can't be tapped.)

Every hour, with the other link checks (ad_link_recheck.recheck_loop), and when staff press "Check the link". Nothing new is stored but one row, KV promotions/link_check:
{promotion: {url, why, fails, at}}. A changed address starts clean. The page is asked through link_preview.fetch: https only, no inside address, few redirects, short wait.
Bad at once: the page is gone (404, 410), or the address is refused (the staff blocklist, an inside address). No answer at all: bad after three hours in a row, so a short fault
of the brand's website doesn't take its banner's link away. A site that answers but doesn't like robots (403, 429) is there."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm

router = APIRouter(tags=["promotions"]); NS, KEY, CACHE = "promotions", "link_check", "promotions:link_check"
FAILS, BATCH, DAY = 3, 200, 86_400_000


def _url(p) -> str: u = str((p.cta or {}).get("url") or ""); return u if u.startswith("https://") else ""

def _row(db: Session) -> dict: r = db.get(M.KV, (NS, KEY)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def bad(db: Session):
    """→ a function: why this promotion's link can't be opened, or None."""
    rows = cache.get_or_set(CACHE, 30, lambda: _row(db))
    def why(p) -> str | None: x = rows.get(p.id); return x["why"] if x and x["fails"] >= FAILS and x["url"] == _url(p) else None
    return why

def ask(db: Session, url: str) -> tuple[str, bool]:
    """(what is wrong, bad at once?). ("", False) = it opens."""
    from .link_preview import Answered, Gone, fetch
    from .safe_links import need
    try: need(db, url); fetch(db, url, types=("text/", "application/"))
    except Gone: return "This page isn't there any more", True
    except Answered as e: return ("The website has a fault", False) if e.status >= 500 else ("", False)
    except HTTPException as e: return str(e.detail), e.status_code == 400
    return "", False

def _note(old: dict | None, url: str, why: str, now_bad: bool) -> dict:
    n = (old["fails"] if old and old["url"] == url else 0) + 1
    return {"url": url, "why": why, "fails": max(n, FAILS) if now_bad else n, "at": M.now_ms()}

def _save(db: Session, seen: dict[str, dict | None]) -> list[str]:
    """Writes what was found and returns the promotions whose link has just become bad."""
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); was = dict(r.value or {}); now = {**was, **{k: v for k, v in seen.items() if v}}
    for k, v in seen.items():
        if v is None: now.pop(k, None)
    if now != was: r.value = now
    isbad = lambda x: bool(x) and x["fails"] >= FAILS      # noqa: E731
    return [k for k, v in seen.items() if isbad(v) and not (isbad(was.get(k)) and was[k]["url"] == v["url"])]

def check_all(db: Session) -> int:
    from .promotions import Promotion, effective
    from .perms import STAFF_ROLES, user_perms
    ps = db.scalars(select(Promotion).where(Promotion.channel == "card", Promotion.status == "live").order_by(Promotion.id).limit(BATCH)).all()
    todo = [(p.id, p.title, _url(p)) for p in ps if _url(p) and effective(p) == "live"]; old = _row(db); seen: dict = {k: None for k in old if k not in {t[0] for t in todo}}
    for pid, _t, url in todo: why, at_once = ask(db, url); seen[pid] = _note(old.get(pid), url, why, at_once) if why else None
    if not seen: return 0
    new = _save(db, seen); names = {t[0]: t[1] for t in todo}
    if new:
        for u in db.scalars(select(M.User).where(M.User.role.in_({"owner", *STAFF_ROLES}), M.User.suspended == False).order_by(M.User.id).limit(500)).all():      # noqa: E712
            if u.role != "owner" and "marketing.write" not in user_perms(db, u): continue
            for k in new: db.add(M.Notice(user_id=u.id, kind="system", title="A banner's link does not open", body=f"{names[k][:80]}: {seen[k]['why']}. People still see the banner but can't tap it. Change the link in the admin console, Promotion Centre.", route="Notifications"))
    db.commit(); cache.delete(CACHE); return len(new)


@router.post("/admin/promotions/{pid}/check-link")
def check_one(pid: str, a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    from .promotions import Promotion
    from .ratelimit import enforce_write
    p = db.get(Promotion, pid)
    if not p: raise HTTPException(404, "Promotion not found")
    enforce_write("report", a.id, ""); url = _url(p)
    if not url: raise HTTPException(400, "This promotion has no https link")
    why, at_once = ask(db, url); _save(db, {pid: _note(_row(db).get(pid), url, why, at_once) if why else None}); db.commit(); cache.delete(CACHE)
    return {"ok": not why, "why": why}
