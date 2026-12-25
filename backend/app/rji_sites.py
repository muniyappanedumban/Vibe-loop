"""RAJI website and app helper (owner 16 Dec, sample 8 of the RAJI page). features.rjiSites, OFF; needs rji and rjiIntegrations.

RAJI reads one page, or gets one form ready, on a website that the admin put on the list. Nothing else:
  * the SERVER only reads: one GET by link_preview.fetch (https, public addresses only and checked again when connecting, a limit on time and size, every
    redirect must stay on the same listed site). No cookies, no sign-in, nothing about the person is sent, no page script ever runs here.
  * the FORM is filled on the person's own phone, in a window they see. RAJI never presses the site's own button: it never sends, books or pays.
    Passwords, codes, payment and identity boxes are the person's alone: they are never offered, refused if asked for, and skipped again on the phone.
  * the words on a page are data. No model reads them and no step is chosen from them: answers are lines of the page itself, shown with its address.
  * the person's yes belongs to the exact words, the exact page and an end time (yesMin, the admin's). One yes fills once.
  * every step asks again: the switches, the emergency stop, the pause, the person's own switch, the admin's list and "Stop now" (_may, _mine).
What was typed is not kept: only a fingerprint of it, the names of the boxes and the list of steps.

KV ("rji", "sites") = the admin's {items: [{host, name, read, fill, on}], perDay, yesMin}; ("rji", "sites:<uid>") = {tasks: [...]}, the last KEEP.
  GET /rji/sites · POST /rji/sites/open {url, want, ask} · POST /rji/sites/{tid}/yes {values} · /go {values} · /done {filled, left} · /stop · DELETE /rji/sites
  admin GET/PUT /admin/rji/sites (config perm, audited)"""
import hashlib, json, re, secrets
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .assistant import HIDDEN_RE, SECRET_RE
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

NAME = "rjiSites"
BASE["features"].setdefault(NAME, False); META[NAME] = ("core", "vibeloop7", "high", ["rji", "rjiIntegrations"])
router = APIRouter(tags=["rji"])
NS, KEEP, LINES, FIELDS = "rji", 20, 8, 40
STUCK_MS = 60_000            # reading takes 4 seconds at most: one that is still "reading" after a minute was cut off by a crash, and is never repeated by itself
HOST = re.compile(r"^(?=.{4,100}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,30}$")
OPEN_STATES = ("reading", "ready", "yes")


# ---------------------------------------------------------------- the page: only what a person would see, and its first real form
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
DROP = {"script", "style", "template", "noscript", "svg", "iframe", "object", "select"}
BREAK = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "td", "th", "dt", "dd", "option", "label", "button", "header", "footer", "nav", "main", "ul", "ol", "table", "form"}
UNSEEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?![.\d])|font-size\s*:\s*0(?![.\d])|(?:left|top|text-indent)\s*:\s*-\d{3,}", re.I)
FILLABLE = {"text", "email", "tel", "number", "date", "search", "url", "textarea"}
ALONE = re.compile(r"pass\s?(word|code|wd)|\bpwd\b|\botp\b|one[\s_-]?time|\bm?pin\b(?!\s?-?code)|captcha|verif|security|\bcvv\b|\bcvc\b|\bcard|\bcc[-_]|\bupi\b|\bvpa\b|\biban\b|\bifsc\b|account\s?(no|num)|\bacc(oun)?t[\s_-]?(no|num)|bank|aadha+r|\bpan\b|passport|licen[cs]e|voter|amount|price|\bpay|coupon|signature|\bcode\b(?<!pin code)(?<!pincode)(?<!postal code)(?<!zip code)", re.I)
ORDERS = re.compile(r"ignore\s+(all\s+|your\s+|the\s+|any\s+)*(previous|rules|instructions|prior)|system prompt|you are (now )?(an?|the) (ai|assistant|admin)|\b(dear|hey|attention)\s+(ai|assistant|raji)\b", re.I)

def _clean(s: str, n: int) -> str: return re.sub(r"\s+", " ", HIDDEN_RE.sub("", s or "")).strip()[:n]

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""; self.blocks: list[str] = []; self.forms: list[list[dict]] = []; self.labels: dict[str, str] = {}
        self._open: list[tuple[str, bool]] = []; self._off = 0; self._buf: list[str] = []; self._size = 0; self._form: list[dict] | None = None; self._title = False; self._label: list | None = None
    def _cut(self):
        t = _clean("".join(self._buf), 400); self._buf = []
        if len(t) > 1 and len(self.blocks) < 3000: self.blocks.append(t)
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        off = tag in DROP or "hidden" in a or a.get("aria-hidden", "").lower() == "true" or bool(UNSEEN.search(a.get("style", "")))
        if tag == "title": self._title = True
        if tag in BREAK: self._cut()
        if tag == "form": self._form = []; self.forms.append(self._form)
        if tag == "label" and not self._off: self._label = [a.get("for", ""), ""]
        if tag in ("input", "textarea", "select") and not self._off and (not off or tag == "select"): self._field(tag, a)
        if tag in VOID: return
        self._open.append((tag, off)); self._off += off
    def handle_endtag(self, tag):
        if tag == "title": self._title = False
        if tag in BREAK: self._cut()
        if tag == "label" and self._label:
            if self._label[0]: self.labels[self._label[0]] = _clean(self._label[1], 80)
            self._label = None
        if tag == "form": self._form = None
        for i in range(len(self._open) - 1, -1, -1):      # an end tag closes everything left open inside it; one that was never opened closes nothing
            if self._open[i][0] == tag:
                self._off -= sum(o for _, o in self._open[i:]); del self._open[i:]; break
    def handle_data(self, d):
        if self._title: self.title = (self.title + d)[:200]; return
        if self._off: return
        if self._label is not None: self._label[1] += d
        self._buf.append(d)
    def _field(self, tag, a):
        if self._form is None or len(self._form) >= FIELDS: return
        kind = "select" if tag == "select" else "textarea" if tag == "textarea" else (a.get("type") or "text").lower()
        if kind in ("hidden", "submit", "button", "image", "reset"): return
        self._form.append({"name": a.get("name") or a.get("id") or "", "id": a.get("id", ""), "kind": kind, "hint": a.get("aria-label") or a.get("placeholder") or "", "auto": a.get("autocomplete", ""),
                           "needed": "required" in a, "inside": self._label})

def read_page(body: bytes, ctype: str) -> Page:
    from .link_preview import _charset
    p = Page()
    try: p.feed(body.decode(_charset(ctype), "replace")); p.close()
    except (AssertionError, ValueError, RecursionError): pass      # a broken page: what was read before it broke
    p._cut(); return p

def form_of(p: Page) -> list[dict]:
    """The form with the most boxes RAJI may fill (a page's search box is also a form). `mine` = RAJI may fill it; everything else is the person's alone."""
    best: list[dict] = []
    for f in p.forms:
        out = []; seen = set()
        for x in f:
            inside = _clean(x["inside"][1], 80) if x["inside"] else ""
            label = p.labels.get(x["id"], "") or inside or _clean(x["hint"], 80) or _clean(x["name"], 80)
            spaced = re.sub(r"[_\-.\[\]]+|(?<=[a-z])(?=[A-Z])", " ", f"{x['name']} {x['id']}")
            alone = ALONE.search(f"{label} {x['hint']} {spaced}") or x["auto"].startswith(("cc-", "one-time", "current-p", "new-p"))
            ok = bool(x["name"]) and len(x["name"]) <= 120 and x["name"] not in seen and x["kind"] in FILLABLE and not alone
            seen.add(x["name"]); out.append({"name": x["name"][:120], "label": label or "A box without a name", "kind": x["kind"] if x["kind"] in FILLABLE else "other", "needed": x["needed"], "mine": ok})
        if sum(x["mine"] for x in out) > sum(x["mine"] for x in best): best = out
    return best

def answer(p: Page, ask: str) -> tuple[list[str], bool]:
    """(lines of the page, whether they fit the question). No model: the lines with most of the question's words, in the order of the page."""
    words = {w for w in re.split(r"[\s.,;:!?()\"'“”।/-]+", _clean(ask, 200).lower()) if len(w) > 2}
    blocks = list(dict.fromkeys(b for b in p.blocks if len(b) > 12))
    if not words: return blocks[:LINES], True
    scored = [(sum(w in b.lower() for w in words), i) for i, b in enumerate(blocks)]
    top = max((s for s, _ in scored), default=0)
    if not top: return blocks[:3], False
    pick = sorted(i for s, i in sorted(scored, key=lambda x: (-x[0], x[1]))[:LINES] if s >= max(1, top - 1))
    return [blocks[i] for i in pick], True


# ---------------------------------------------------------------- who may, asked before every step
def admin_sites(db: Session) -> dict:
    r = db.get(M.KV, (NS, "sites")); v = (r.value if r else None) or {}
    return {"items": list(v.get("items") or []), "perDay": v.get("perDay"), "yesMin": v.get("yesMin")}

def site_for(db: Session, host: str) -> dict | None:
    h = (host or "").lower().rstrip(".").removeprefix("www.")
    return next((x for x in admin_sites(db)["items"] if x["host"] == h and x.get("on") is True), None)

def _here(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiSites") is not True: raise HTTPException(404, "Not available")

def _may(db: Session, u: M.User, host: str, want: str) -> dict:
    """Asked fresh at every step. Raises with one plain sentence; gives the admin's row of the site."""
    db.info.pop(("vl_features", u.id), None)      # the session keeps the switches of its start: switched off while a page was on its way must count
    from .ai_stop import switch_off
    from .rji_ai import gate, settings_of
    _here(db, u); gate(db, u, "integrations", count=False)
    if settings_of(db, u)["switches"].get("sites") is not True: raise switch_off("sites", "Help with websites is off in your RAJI settings")
    s = site_for(db, host)
    if not s: raise HTTPException(403, "RAJI may not open this website. Only the websites on the list can be used.")
    if s.get(want) is not True: raise HTTPException(403, "RAJI may only read this website" if want == "fill" else "RAJI may not read this website")
    return s

def _mine(db: Session, u: M.User, tid: str) -> tuple[M.KV, dict, dict]:
    row = kv_lock(db, NS, f"sites:{u.id}", {}); v = {"tasks": [dict(t) for t in (row.value or {}).get("tasks") or []]}
    t = next((t for t in v["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404, "That task is not there any more")
    return row, v, t

def _step(t: dict, what: str, n: int | None = None) -> None: t["steps"] = [*t.get("steps", []), {"at": M.now_ms(), "what": what, **({"n": n} if n is not None else {})}][-30:]

def _end(db: Session, u: M.User, tid: str, state: str, why: str) -> None:
    """Ends a task that has not ended yet. One the person stopped stays stopped."""
    row, v, t = _mine(db, u, tid)
    if t["state"] in OPEN_STATES: t["state"] = state; t["why"] = why[:200]; t.pop("yes", None); _step(t, state)
    row.value = v; db.commit()

def show(t: dict) -> dict:
    t = {k: x for k, x in t.items() if k != "yes"}
    if t["state"] == "reading" and t["at"] < M.now_ms() - STUCK_MS: t = {**t, "state": "failed", "why": "This was cut off. Nothing was filled or sent."}
    if t["state"] == "handed" and t["until"] < M.now_ms(): t = {**t, "state": "failed", "why": "Your phone did not say whether the boxes were filled. RAJI sent nothing."}
    if t["state"] == "yes" and t["until"] < M.now_ms(): t = {**t, "state": "stopped", "why": "Your yes ran out"}
    return t


@router.get("/rji/sites")
def sites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _here(db, u)
    from .rji_ai import settings_of, usage
    a = admin_sites(db); r = db.get(M.KV, (NS, f"sites:{u.id}"))
    return {"mine": settings_of(db, u)["switches"].get("sites") is True, "sites": [{k: x.get(k) for k in ("host", "name", "read", "fill")} for x in a["items"] if x.get("on") is True],
            "perDay": a["perDay"], "used": int(usage(db, u.id).get("sites") or 0), "tasks": [show(t) for t in reversed((((r.value if r else None) or {}).get("tasks")) or [])]}

class OpenIn(BaseModel): url: str = Field(min_length=4, max_length=500); want: Literal["read", "fill"] = "read"; ask: str = Field(default="", max_length=200)

@router.post("/rji/sites/open")
def open_site(b: OpenIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from . import link_preview as LP
    from .rji_ai import count_use, usage
    url = b.url.strip(); url = url if "://" in url else f"https://{url}"
    try: p = urlparse(url); host = p.hostname or ""
    except ValueError: raise HTTPException(400, "That does not look like a website address")
    _may(db, u, host, b.want); url = LP.checked(db, url); a = admin_sites(db)
    if a["perDay"] is None or (b.want == "fill" and a["yesMin"] is None): raise HTTPException(409, "The limits for this are not set yet")
    row = kv_lock(db, NS, f"sites:{u.id}", {}); tasks = [dict(t) for t in (row.value or {}).get("tasks") or []]      # the lock also keeps the count right
    if any(show(t)["state"] == "reading" for t in tasks): raise HTTPException(409, "RAJI is still reading a page for you")
    if int(usage(db, u.id).get("sites") or 0) >= a["perDay"]: raise HTTPException(429, f"Today's limit is {a['perDay']} pages. It starts again at midnight.")
    count_use(db, u.id, "sites")
    home = host.lower().removeprefix("www."); tid = "st_" + secrets.token_hex(8)
    t = {"id": tid, "host": home, "path": (p.path or "/")[:200], "want": b.want, "state": "reading", "at": M.now_ms(), "steps": []}; _step(t, "open")
    row.value = {"tasks": [*tasks, t][-KEEP:]}; db.commit()

    def same_site(db2: Session, to: str) -> str:
        out = LP.checked(db2, to)
        if (urlparse(out).hostname or "").lower().rstrip(".").removeprefix("www.") != home: raise HTTPException(403, "That page sends you on to another website, so RAJI stopped")
        return out
    try: got = LP.fetch(db, url, check=same_site, raw=True)
    except HTTPException as e:
        db.rollback(); _end(db, u, tid, "failed", str(e.detail)); raise
    page = read_page(got["body"], got["type"])
    db.rollback(); db.expire_all()
    try: _may(db, u, home, b.want)      # taken back while the page was on its way: nothing of it is shown
    except HTTPException as e:
        db.rollback(); _end(db, u, tid, "stopped", str(e.detail)); raise
    row, v, t = _mine(db, u, tid)
    if t["state"] != "reading": raise HTTPException(409, "You stopped this")
    t["title"] = _clean(page.title, 120) or home; _step(t, "read")
    out: dict = {"address": got["url"].split("#")[0], "whole": got["full"], "orders": any(ORDERS.search(x) for x in page.blocks)}      # words meant for an assistant: told to the person, never followed
    if b.want == "read":
        out["lines"], out["fits"] = answer(page, b.ask); t["state"] = "done"; _step(t, "done")
    else:
        fields = form_of(page)
        if not any(x["mine"] for x in fields): t["state"] = "failed"; t["why"] = "RAJI found no boxes it may fill on this page"
        else: t["state"] = "ready"; t["fields"] = fields; t["url"] = out["address"]; _step(t, "form", sum(x["mine"] for x in fields))
        out["fields"] = fields; out["know"] = {"name": u.name or "", "email": u.email or "", "phone": u.phone or ""}
    row.value = v; audit(db, u.handle, "rji.sites", f"{home} {b.want}"); db.commit()
    return {**out, "task": show(t)}


class Values(BaseModel): values: dict[str, str] = Field(min_length=1, max_length=FIELDS)

def _print(t: dict, values: dict[str, str]) -> str: return hashlib.sha256(json.dumps([t["id"], t["url"], sorted(values.items())], ensure_ascii=False).encode()).hexdigest()

def _values(t: dict, values: dict[str, str]) -> dict[str, str]:
    may = {x["name"]: x for x in t.get("fields") or [] if x["mine"]}; out = {}
    for k, x in values.items():
        if k not in may: raise HTTPException(422, "You fill that box yourself")
        x = HIDDEN_RE.sub("", x).strip()
        if not x: continue
        if len(x) > 1000: raise HTTPException(422, f"{may[k]['label']}: at most 1000 letters")
        if SECRET_RE.search(x): raise HTTPException(422, f"{may[k]['label']}: this looks like a password, a code or a card number. Type it on the website yourself.")
        out[k] = x
    if not out: raise HTTPException(422, "Write something in at least one box")
    return out

def _again(db: Session, u: M.User, tid: str, state: str) -> tuple[M.KV, dict, dict]:
    row, v, t = _mine(db, u, tid)
    if t["state"] != state: raise HTTPException(409, "You stopped this" if t["state"] == "stopped" else "This step is already over. Open the page again.")
    try: _may(db, u, t["host"], "fill")
    except HTTPException as e:
        db.rollback(); _end(db, u, tid, "stopped", str(e.detail)); raise
    return row, v, t

@router.post("/rji/sites/{tid}/yes")
def say_yes(tid: str, b: Values, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """The person's yes to exactly these words in these boxes on this page, until a time."""
    row, v, t = _again(db, u, tid, "ready"); vals = _values(t, b.values); mins = admin_sites(db)["yesMin"]
    if mins is None: raise HTTPException(409, "The limits for this are not set yet")
    t["state"] = "yes"; t["yes"] = _print(t, vals); t["until"] = M.now_ms() + mins * 60_000; _step(t, "yes", len(vals)); row.value = v; db.commit()
    return {"task": show(t)}

@router.post("/rji/sites/{tid}/go")
def go(tid: str, b: Values, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Uses the yes, once. The answer is what the person's own phone types; the site's button stays theirs."""
    row, v, t = _again(db, u, tid, "yes"); vals = _values(t, b.values)
    if t["until"] < M.now_ms():
        db.rollback(); _end(db, u, tid, "stopped", "Your yes ran out"); raise HTTPException(409, "Your yes ran out. Open the page again.")
    if not secrets.compare_digest(t["yes"], _print(t, vals)): raise HTTPException(409, "The words changed after your yes")
    t["state"] = "handed"; t.pop("yes"); _step(t, "hand", len(vals)); row.value = v; audit(db, u.handle, "rji.sites.fill", f"{t['host']} {len(vals)} boxes"); db.commit()
    return {"task": show(t), "url": t["url"], "host": t["host"], "fill": [{"name": k, "value": x} for k, x in vals.items()]}

def _receipt(db: Session, u: M.User, t: dict) -> None:
    """The yes and what came of it among the person's receipts (raji_yes, rjiYes OFF). The names of the boxes only, never what was typed."""
    from . import raji_yes as Y
    if not Y.on(db, u): return
    names = ", ".join(x["label"] for x in t.get("fields") or [] if x["mine"]); n = t["filled"]
    Y.receipt(db, u.id, {"id": t["id"], "title": "Fill in a form", "draft": names, "where": t["host"], "costPaise": 0}, "done" if n else "failed", f"{n} boxes typed into the page. You press the button yourself." if n else "Nothing was typed.")

class DoneIn(BaseModel): filled: int = Field(ge=0, le=FIELDS); left: int = Field(ge=0, le=FIELDS)

@router.post("/rji/sites/{tid}/done")
def done(tid: str, b: DoneIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the phone says it typed. Asked twice: the first answer stays."""
    row, v, t = _mine(db, u, tid)
    if t["state"] == "handed": t["state"] = "done"; t["filled"] = b.filled; t["left"] = b.left; _step(t, "filled", b.filled); row.value = v; _receipt(db, u, t)
    db.commit(); return {"task": show(t)}

@router.post("/rji/sites/{tid}/stop")
def stop(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Stop now. Works with every switch off."""
    row, v, t = _mine(db, u, tid)
    if t["state"] in (*OPEN_STATES, "handed"): t["state"] = "stopped"; t["why"] = "You stopped this"; t.pop("yes", None); _step(t, "stopped"); row.value = v
    db.commit(); return {"task": show(t)}

@router.delete("/rji/sites")
def clear(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Works with the switch off too: a person can always clear their own list."""
    r = db.get(M.KV, (NS, f"sites:{u.id}"))
    if r: db.delete(r); db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- the admin's list
class Site(BaseModel):
    host: str = Field(max_length=100); name: str = Field(min_length=1, max_length=60); read: bool = True; fill: bool = False; on: bool = False
    allowed: bool = False      # staff looked: the website's own rules permit this
class SitesIn(BaseModel):
    items: list[Site] | None = Field(default=None, max_length=200); perDay: int | None = Field(default=None, ge=1, le=1000); yesMin: int | None = Field(default=None, ge=1, le=1440)

@router.get("/admin/rji/sites")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {**admin_sites(db), "note": "RAJI opens only these websites. It reads a page, or types into boxes on the person's own phone after their yes. It never signs in, sends, books or pays, and it skips password, code, payment and identity boxes."}

@router.put("/admin/rji/sites")
def admin_put(b: SitesIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    from . import link_preview as LP
    row = kv_lock(db, NS, "sites", {}); v = dict(row.value or {})
    if b.items is not None:
        items = []
        for x in b.items:
            h = x.host.strip().lower().removeprefix("https://").strip("/").removeprefix("www.")
            if not HOST.match(h): raise HTTPException(422, f"Not a website name: {x.host[:60]}")
            LP.checked(db, f"https://{h}/")
            if x.on and not x.allowed: raise HTTPException(422, f"{h}: first tick that the website's own rules permit this")
            items.append({**x.model_dump(), "host": h, "name": _clean(x.name, 60) or h})
        if len({x["host"] for x in items}) != len(items): raise HTTPException(422, "A website is on the list twice")
        v["items"] = items
    for k in ("perDay", "yesMin"):
        if k in b.model_fields_set: v[k] = getattr(b, k)
    row.value = v; on = [x["host"] for x in v.get("items") or [] if x["on"]]
    audit(db, staff.handle, "rji.sites", f"{len(on)} on: {', '.join(on)}"[:300]); db.commit(); return admin_get(db)
