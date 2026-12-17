"""Check my website (Growth Suite 10, owner yes 16 Dec 2026; features.siteCheck, OFF). Only a site whose owner proved it is theirs, a few times a day, through link_preview's safe way of opening a page.

  GET    /business/sites                    {items: [{host, token, tag, file, proved, at, report}], most, left}
  POST   /business/sites {url}              adds one and gives the words to put on it
  POST   /business/sites/{host}/prove       looks for them: in the first page, or in /loopvib-check.txt
  POST   /business/sites/{host}/check       the report; the proof is looked for again each time
  DELETE /business/sites/{host}

The report says only what was seen in the page: good, fix, or not known. Nothing is run, nothing is guessed, nothing about the person is sent to the site.
KV "sitecheck" <person> = {sites: {host: {token, proved, days: [ms], at, report}}}."""
import re, secrets, threading, time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import link_preview as LP, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("siteCheck", False); META.setdefault("siteCheck", ("glow", "vibeloop4", "normal", []))
router = APIRouter(tags=["business"]); NS, DAY, META_NAME, FILE = "sitecheck", 86_400_000, "loopvib-site", "/loopvib-check.txt"; WRITE = write_limit("link_preview")
LIMITS = {"siteMost": 3, "siteChecksADay": 3, "siteLinks": 8, "siteSeconds": 15}      # user_app.SETTINGS: the admin changes them
_few = threading.BoundedSemaphore(2)      # at most two sites are read at once on one server
TAGS = {"Google Analytics or Google tag": r"googletagmanager\.com|google-analytics\.com|\bgtag\(", "Meta Pixel": r"connect\.facebook\.net|\bfbq\(", "Microsoft Clarity": r"clarity\.ms", "Hotjar": r"hotjar\.com", "LinkedIn Insight": r"snap\.licdn\.com", "Cloudflare analytics": r"cloudflareinsights\.com"}


def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "siteCheck") is not True: raise HTTPException(404, "Not available")
def _limit(db: Session, k: str) -> int:
    from .user_app import limit
    return limit(db, f"limits.{k}", LIMITS[k], 1, 60)
def _host(url: str) -> str: return (urlparse(url).hostname or "").lower().removeprefix("www.")
def _sites(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid), populate_existing=True); return dict((r.value or {}).get("sites") or {}) if r else {}
def _site(db: Session, u: M.User, host: str, proved: bool = False) -> dict:
    s = _sites(db, u.id).get(host)
    if not s: raise HTTPException(404, "Not found")
    if proved and not s.get("proved"): raise HTTPException(409, "Show us first that this website is yours")
    return s
def _set(db: Session, uid: str, host: str, **v) -> None:
    """One short lock; a site taken away meanwhile stays away."""
    r = kv_lock(db, NS, uid); ss = dict((r.value or {}).get("sites") or {})
    if host in ss: ss[host] = {**ss[host], **v}; r.value = {"sites": ss}
def _today(s: dict) -> list[int]: return [x for x in s.get("days") or [] if x > M.now_ms() - DAY]
def _list(db: Session, u: M.User) -> dict:
    ss = _sites(db, u.id); left = max(0, _limit(db, "siteChecksADay") - sum(len(_today(s)) for s in ss.values()))
    return {"most": _limit(db, "siteMost"), "items": [{"host": h, "tag": f'<meta name="{META_NAME}" content="{s["token"]}">', "file": FILE, "token": s["token"], "proved": bool(s.get("proved")), "at": s.get("at"), "report": s.get("report")} for h, s in ss.items()], "left": left}

def _open(db: Session, host: str, url: str, types=("text/html",)) -> dict:
    """link_preview.fetch, kept inside this one website also when it sends us on."""
    def same(db_: Session, x: str) -> str:
        x = LP.checked(db_, x)
        if _host(x) != host: raise HTTPException(422, "This page sends us to another website")
        return x
    return LP.fetch(db, url, check=same, types=types, raw=True)


def _home(db: Session, host: str) -> dict:
    """The first page; some websites answer only with www."""
    try: return _open(db, host, f"https://{host}/")
    except HTTPException as e:
        try: return _open(db, host, f"https://www.{host}/")
        except HTTPException: raise e


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.meta, self.title, self.lang, self.h1, self.pics, self.bare, self.links, self.plain, self._t = {}, "", "", 0, 0, 0, [], 0, False
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta": self.meta.setdefault((a.get("name") or a.get("property") or "").lower(), a.get("content", ""))
        elif tag == "title" and not self.title: self._t = True
        elif tag == "html": self.lang = a.get("lang", "")
        elif tag == "h1": self.h1 += 1
        elif tag == "img": self.pics += 1; self.bare += "alt" not in a
        elif tag == "a" and a.get("href"): self.links.append(a["href"].strip())
        if tag in ("img", "script", "iframe", "source", "video", "audio") and a.get("src", "").lower().startswith("http://") or tag == "link" and "stylesheet" in a.get("rel", "").lower() and a.get("href", "").lower().startswith("http://"): self.plain += 1
    def handle_endtag(self, tag): self._t = self._t and tag != "title"
    def handle_data(self, data):
        if self._t and len(self.title) < 300: self.title += data
def _read(got: dict) -> tuple[_Page, str]:
    p = _Page(); text = got["body"].decode(LP._charset(got["type"]), "replace")
    try: p.feed(text); p.close()
    except Exception: pass      # a page that isn't written well: what was read counts
    p.title = " ".join(p.title.split()); return p, text
def _there(db: Session, host: str, token: str, page: _Page, home: str) -> bool:
    if secrets.compare_digest(page.meta.get(META_NAME, "").strip().encode(), token.encode()): return True
    try: return secrets.compare_digest(_open(db, host, urljoin(home, FILE), ("text/plain",))["body"].strip()[:200], token.encode())
    except HTTPException: return False

def _report(db: Session, host: str, got: dict, page: _Page, text: str, ms: int) -> list[dict]:
    out: list[dict] = []
    def say(key: str, name: str, state: str, words: str, **more) -> None: out.append({"key": key, "name": name, "state": state, "say": words, **more})
    say("https", "Safe address", "good", "The page opens with https."); n = len(got["body"]); cut = not got["full"]
    say("speed", "Speed", "good" if ms < 1500 else "fix", f"The first page came in {ms / 1000:.1f} seconds, measured from our server. From a phone it can differ.")
    say("size", "Size of the page", "fix" if cut else "good", "The page itself is bigger than 512 KB. We read only the first part." if cut else f"{max(1, n // 1024)} KB, without pictures.")
    wide = "width=device-width" in page.meta.get("viewport", "").replace(" ", "").lower(); say("phone", "On a phone", "good" if wide else "fix", "The page says that it fits a phone's screen. Look at it on your own phone too." if wide else "The page doesn't say that it fits a phone's screen (viewport).")
    t, d = page.title, " ".join(page.meta.get("description", "").split())
    say("title", "Title", "good" if 10 <= len(t) <= 65 else "fix", f"“{t[:80]}”" + ("" if 10 <= len(t) <= 65 else ": best is 10 to 65 letters") if t else "The page has no title.")
    say("words", "Short text for searches", "good" if 50 <= len(d) <= 170 else "fix", (f"{len(d)} letters" + ("" if 50 <= len(d) <= 170 else ": best is 50 to 170")) if d else "The page has no short text (description).")
    say("heading", "Main heading", "good" if page.h1 == 1 else "unknown" if cut and not page.h1 else "fix", "One main heading." if page.h1 == 1 else "We read only the first part and saw none." if cut and not page.h1 else "No main heading (h1)." if not page.h1 else f"{page.h1} main headings. One is best.")
    say("lang", "Language", "good" if page.lang else "fix", f"The page says: {page.lang[:20]}" if page.lang else "The page doesn't say its language.")
    if page.pics: say("alt", "Words for pictures", "fix" if page.bare else "good", f"{page.bare} of {page.pics} pictures have no words for people who can't see them." if page.bare else f"All {page.pics} pictures have the field for words.")
    if page.plain: say("plain", "Parts without https", "fix", f"{page.plain} parts of the page come without https. Browsers may block them.")
    if "noindex" in page.meta.get("robots", "").lower(): say("hidden", "Hidden from searches", "fix", "The page asks search engines not to show it (noindex).")
    seen = [k for k, w in TAGS.items() if re.search(w, text)]; say("tags", "Counting tags seen", "good" if seen else "unknown", ", ".join(seen) + ". We saw the tag, not if it counts right." if seen else "None that we know in the first page. One can be added later by a script.")
    urls = list(dict.fromkeys(x for h in page.links if not h.startswith(("#", "mailto:", "tel:", "javascript:", "whatsapp:", "data:")) and _host(x := urljoin(got["url"], h).split("#")[0]) == host and x.startswith("https://") and x.rstrip("/") != got["url"].rstrip("/")))
    most = _limit(db, "siteLinks"); end = time.monotonic() + _limit(db, "siteSeconds"); broken, unknown, ok = [], 0, 0
    for x in urls[:most]:
        if time.monotonic() > end: unknown += 1; continue
        try: _open(db, host, x, ("",)); ok += 1      # any kind of file: only whether it is there
        except LP.Gone: broken.append(urlparse(x).path[:80])
        except HTTPException: unknown += 1
    rest = max(0, len(urls) - most) + unknown
    if urls: say("links", "Links on the page", "fix" if broken else "good" if ok else "unknown", (f"{len(broken)} lead nowhere: {', '.join(broken[:5])}. " if broken else "") + f"{ok} work." + (f" {rest} not known." if rest else ""))
    else: say("links", "Links on the page", "unknown", "We saw no links to your own pages in the first page.")
    return sorted(out, key=lambda x: {"fix": 0, "unknown": 1, "good": 2}[x["state"]])


# ---------------------------------------------------------------- addresses
@router.get("/business/sites")
def sites(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _need(db, u); return _list(db, u)

class SiteIn(BaseModel): url: str = Field(min_length=4, max_length=300)
@router.post("/business/sites")
def add(b: SiteIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    _need(db, u); my_adv(db, u); raw = b.url.strip(); url = LP.checked(db, raw if "://" in raw else f"https://{raw}"); host = _host(url)
    r = kv_lock(db, NS, u.id); ss = dict((r.value or {}).get("sites") or {})
    if host not in ss:
        if len(ss) >= (most := _limit(db, "siteMost")): raise HTTPException(409, f"At most {most} websites. Take one away first")
        r.value = {"sites": {**ss, host: {"token": "lv-" + secrets.token_hex(12), "proved": None, "days": []}}}; audit(db, u.handle, "site.add", host)
    db.commit(); return _list(db, u)

def _turn():
    if not _few.acquire(timeout=10): raise HTTPException(503, "Other websites are being read. Please try again in a moment")
@router.post("/business/sites/{host}/prove")
def prove(host: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); s = _site(db, u, host); db.commit(); _turn()
    try: got = _home(db, host); page, _ = _read(got); ok = _there(db, host, s["token"], page, got["url"])
    finally: _few.release()
    if not ok: raise HTTPException(409, "We don't see it yet. Put the line into the head of your first page, or the words into the file, and try again")
    _set(db, u.id, host, proved=M.now_ms()); audit(db, u.handle, "site.proved", host); db.commit(); return _list(db, u)

@router.post("/business/sites/{host}/check")
def check(host: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); _site(db, u, host, True); r = kv_lock(db, NS, u.id); ss = dict(r.value.get("sites") or {}); s = ss.get(host); most = _limit(db, "siteChecksADay")
    if not s: raise HTTPException(404, "Not found")
    if sum(len(_today(x)) for x in ss.values()) >= most: raise HTTPException(429, f"At most {most} checks a day. Please come back tomorrow")      # all sites of one person together
    ss[host] = {**s, "days": [*_today(s), M.now_ms()]}; r.value = {"sites": ss}; db.commit(); _turn()
    try:
        t = time.monotonic(); got = _home(db, host); ms = round((time.monotonic() - t) * 1000); page, text = _read(got); still = _there(db, host, s["token"], page, got["url"])
        rep = _report(db, host, got, page, text, ms) if still else None
    finally: _few.release()
    if rep is None: _set(db, u.id, host, proved=None); db.commit(); raise HTTPException(409, "The proof isn't on your website any more. Put it back and show us again")
    _set(db, u.id, host, at=M.now_ms(), report=rep); db.commit(); return _list(db, u)

@router.delete("/business/sites/{host}")
def drop(host: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, u.id); ss = dict((r.value or {}).get("sites") or {}); ss.pop(host, None)
    if ss: r.value = {"sites": ss}
    else: db.delete(r)
    db.commit(); return _list(db, u)
