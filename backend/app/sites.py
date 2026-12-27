"""LoopVib Sites (vl9, 21 Dec; owner "OK START DEVELOPMENT" on preview 9BrP4bqq). Resume websites, one- or many-page business and
portfolio sites, link-in-bio pages, visiting cards (front and back) and staff/event ID card designs. Each one has its own share link and QR
(the app draws the QR from the link). Downloads (PDF, Word, PNG, JPG, whole website as a zip) open from a link or QR only after payment;
the amount of each format is a price-book line the admin sets (section "sites", per state and time by the existing price rules).

Extends, never repeats:
  design maker      resume and visiting-card looks come from design_templates.json (sets "resume", "visiting"); the admin hides them there
  price book        prices, GST, per-state rules, two-person publish; price_book.on_paid calls grant() from the verified webhook only
  Xerox and print   the PDF link goes into the existing print order (shop_print); check() here only looks at size and margins
  Ads Manager       "Promote" opens the existing Ads Manager with the site link
  feature center    every switch below is OFF; the admin turns it on for everyone, some people or some states

Switches: sites (main) · sitesResume · sitesBusiness (business + portfolio) · sitesBio · sitesCards · sitesIdCards · sitesDownloads ·
sitesPrint · sitesRaji. Settings: KV settings/sites {"free": [formats the admin gives free], "max": sites per person (default 20)}.
An ID card design is never a government ID: those words are refused and every card says so on its back."""
import hashlib, hmac, html, io, re, secrets, time, zipfile
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, current_user
from .perms import perm

router = APIRouter(tags=["sites"])
site = APIRouter(prefix="/_site")
E = lambda s: html.escape(str(s or ""), quote=True)      # noqa: E731
NS, OWN = "site", "sites"
KINDS = {"resume": "sitesResume", "business": "sitesBusiness", "portfolio": "sitesBusiness", "bio": "sitesBio", "card": "sitesCards", "idcard": "sitesIdCards"}
DESIGN_SET = {"resume": "resume", "card": "visiting"}
LOOKS = {"blue": ("#2a62f0", "#1b2a7a"), "sun": ("#ffb21e", "#7a4b00"), "leaf": ("#14a05a", "#0b4d2c"), "rose": ("#e0364a", "#6b1020"),
         "ink": ("#141634", "#000000"), "plum": ("#7c5cff", "#2e1f7a")}
BLOCKS = ("hero", "about", "services", "gallery", "prices", "contact", "map", "experience", "skills", "education", "links")
FORMATS = {"pdf": "Site download PDF", "docx": "Site download Word", "png": "Site download PNG", "jpg": "Site download JPG", "zip": "Full website download"}
GOVT = re.compile(r"aadhaar|aadhar|\bpan card\b|voter id|passport|driving licen[cs]e|government|govt|election commission|ration card", re.I)
TOKEN_S = 24 * 3600


def code(fmt: str) -> str:
    from .price_book import code_of
    return code_of("sites", FORMATS[fmt])


def two(look: str) -> tuple[str, str]:
    """The two colours of a look: one of ours, or a pair from the owner's own photo (photoColours); anything else is blue."""
    from .photo_colours import read_pair
    from .user_themes import _mix
    p = read_pair(look); return (p[0], _mix(p[1], "#000000", 0.35)) if p else LOOKS.get(look, LOOKS["blue"])


def _look_ok(db: Session, u: M.User, look: str, was: str | None = None) -> None:
    from .photo_colours import pair_ok
    if look not in LOOKS and look != was and not pair_ok(db, u, look, "sites"): raise HTTPException(403, "Not available")


# ---------------- switches and storage
def may(db: Session, u: M.User | None, key: str | None = None) -> bool:
    from .feature_center import may as m
    return m(db, u, "sites") and (key is None or m(db, u, key))


def need(db: Session, u: M.User, key: str | None = None):
    if not may(db, u, key): raise HTTPException(404, "Not available")


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "sites")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {"free": [f for f in (v.get("free") or []) if f in FORMATS], "max": int(v.get("max") or 20)}


def _get(db: Session, sid: str) -> dict | None:
    r = db.get(M.KV, (NS, sid[:24])); return dict(r.value) if r is not None and isinstance(r.value, dict) else None


def _put(db: Session, s: dict):
    r = db.get(M.KV, (NS, s["id"]))
    if r is None: db.add(M.KV(ns=NS, key=s["id"], value=s))
    else: r.value = s


def _list(db: Session, uid: str) -> list[str]:
    r = db.get(M.KV, (OWN, uid)); return list(r.value) if r is not None and isinstance(r.value, list) else []


def _set_list(db: Session, uid: str, ids: list[str]):
    r = db.get(M.KV, (OWN, uid))
    if r is None: db.add(M.KV(ns=OWN, key=uid, value=ids))
    else: r.value = ids


def _slug_owner(db: Session, slug: str) -> str | None:
    r = db.get(M.KV, ("siteslug", slug)); return r.value if r is not None and isinstance(r.value, str) else None


def mine(db: Session, u: M.User, sid: str) -> dict:
    s = _get(db, sid)
    if not s or s["owner"] != u.id: raise HTTPException(404, "Not found")
    need(db, u, KINDS[s["kind"]]); return s


# ---------------- input
class Page(BaseModel):
    name: str = Field(default="Home", max_length=30)
    blocks: list[dict] = Field(default_factory=list, max_length=20)


class SiteIn(BaseModel):
    kind: str = Field(pattern="^(resume|business|portfolio|bio|card|idcard)$")
    title: str = Field(min_length=1, max_length=80)
    look: str = Field(default="blue", pattern="^(blue|sun|leaf|rose|ink|plum|photo:#[0-9A-Fa-f]{6}-#[0-9A-Fa-f]{6})$")
    design: str | None = Field(default=None, max_length=40)
    fields: dict = Field(default_factory=dict)
    pages: list[Page] = Field(default_factory=list, max_length=8)
    links: list[dict] = Field(default_factory=list, max_length=20)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9-]{3,30}$")
    search: bool = False      # SEO: the maker chooses to show it in search engines; off by default, never for an ID card


def _clean(b: SiteIn) -> dict:
    f = {str(k)[:30]: str(v)[:600] for k, v in list(b.fields.items())[:30] if isinstance(v, (str, int, float))}
    pages = [{"name": p.name, "blocks": [{"type": x.get("type") if x.get("type") in BLOCKS else "about", "title": str(x.get("title") or "")[:80],
              "text": str(x.get("text") or "")[:2000]} for x in p.blocks]} for p in b.pages] or [{"name": "Home", "blocks": []}]
    links = [{"label": str(x.get("label") or "")[:40], "url": str(x.get("url") or "")[:300]} for x in b.links
             if re.match(r"^(https://|mailto:|tel:)", str(x.get("url") or ""))]
    if b.kind == "idcard" and GOVT.search(" ".join([b.title, *f.values()])): raise HTTPException(400, "An ID card here is a staff or event card, never a government ID")
    return {"kind": b.kind, "title": b.title.strip(), "look": b.look, "design": b.design, "fields": f, "pages": pages if b.kind in ("business", "portfolio") else pages[:1], "links": links, "search": bool(b.search) and b.kind != "idcard"}


def _design_ok(db: Session, kind: str, d: str | None) -> bool:
    if not d: return True
    from . import design_library as D
    t = next((x for x in D.ALL if x["id"] == d), None)
    return bool(t) and DESIGN_SET.get(kind) == t["set"] and d not in D.hidden(db) and t["set"] not in D.sets_off(db)


def _slug(db: Session, want: str | None, title: str, sid: str) -> str:
    base = want or (re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:24] or "site")
    s = base if len(base) >= 3 else base + "-site"
    owner = _slug_owner(db, s)
    if owner and owner != sid:
        if want: raise HTTPException(409, "That link name is taken")
        s = f"{s[:24]}-{secrets.token_hex(2)}"
    return s


def view(db: Session, s: dict, req: Request | None = None) -> dict:
    base = _base(req) if req else ""
    return {**{k: s.get(k) for k in ("id", "kind", "title", "look", "design", "fields", "pages", "links", "slug", "published", "search")},
            "hidden": bool(s.get("hidden")), "link": f"{base}/s/{s['slug']}" if base and s.get("published") and not s.get("hidden") else None}


def _base(req: Request) -> str:
    from .public_site import cfg
    return cfg(req)["base"]


# ---------------- the person's own sites
@router.get("/me/sites")
def my_sites(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    rows = [s for s in (_get(db, i) for i in _list(db, u.id)) if s]
    kinds = {k: may(db, u, v) for k, v in KINDS.items()}
    return {"sites": [view(db, s, req) for s in rows], "kinds": kinds, "looks": list(LOOKS), "blocks": list(BLOCKS), "max": settings(db)["max"],
            "downloads": may(db, u, "sitesDownloads"), "print": may(db, u, "sitesPrint"), "raji": may(db, u, "sitesRaji"), "manage": {k: may(db, u, "sites" + k.title()) for k in ("versions", "domains", "seo", "analytics", "forms")},
            "designs": {k: v for k, v in DESIGN_SET.items() if kinds.get(k)}}


@router.post("/me/sites")
def create(b: SiteIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, KINDS[b.kind]); ids = _list(db, u.id)
    if len(ids) >= settings(db)["max"]: raise HTTPException(400, "You have made as many as your plan allows")
    if not _design_ok(db, b.kind, b.design): raise HTTPException(400, "That design is not available")
    _look_ok(db, u, b.look); sid = secrets.token_hex(8); s = {"id": sid, "owner": u.id, **_clean(b), "published": False, "created": int(time.time()), "paid": {}}
    s["slug"] = _slug(db, b.slug, s["title"], sid)
    _put(db, s); _set_list(db, u.id, [*ids, sid]); db.merge(M.KV(ns="siteslug", key=s["slug"], value=sid)); db.commit()
    return view(db, s, req)


@router.put("/me/sites/{sid}")
def update(sid: str, b: SiteIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = mine(db, u, sid)
    if b.kind != s["kind"]: raise HTTPException(400, "The kind can't change")
    _look_ok(db, u, b.look, s["look"])
    from . import sites_manager as SM; SM.keep_version(db, s, "edit")      # website manager: the last 10 versions
    if not _design_ok(db, b.kind, b.design): raise HTTPException(400, "That design is not available")
    new = _slug(db, b.slug, b.title, sid) if b.slug and b.slug != s["slug"] else s["slug"]
    if new != s["slug"]:
        old = db.get(M.KV, ("siteslug", s["slug"])); db.delete(old) if old is not None else None
        db.merge(M.KV(ns="siteslug", key=new, value=sid))
    s.update(_clean(b)); s["slug"] = new; _put(db, s); db.commit(); return view(db, s, req)


@router.post("/me/sites/{sid}/publish")
def publish(sid: str, req: Request, on: bool = True, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = mine(db, u, sid); s["published"] = bool(on); _put(db, s); db.commit(); return view(db, s, req)


@router.delete("/me/sites/{sid}")
def remove(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = mine(db, u, sid); forget_site(db, s)
    _set_list(db, u.id, [i for i in _list(db, u.id) if i != sid]); db.commit(); return {"ok": True}


def forget_site(db: Session, s: dict) -> None:
    """One site with all that was kept beside it: its address, its own domain, its ten earlier versions (each a whole copy of the person's words),
    its visitors' messages and its day counts. An address or domain that points at another site by now stays."""
    keys = [(NS, s["id"]), ("siteversions", s["id"]), ("siteforms", s["id"]), ("sitestats", s["id"])]
    for ns, key in (("siteslug", s.get("slug")), ("sitedomain", (s.get("domain") or {}).get("name"))):
        r = db.get(M.KV, (ns, key)) if key else None
        if r is not None and r.value == s["id"]: db.delete(r)
    for k in keys:
        r = db.get(M.KV, k); db.delete(r) if r is not None else None


def erase(db: Session, uid: str) -> None:
    """Account erasure (erase_extra.run): every site of the person goes, published or not, with what forget_site names. Safe to run again."""
    for sid in _list(db, uid):
        s = _get(db, sid)
        if s and s.get("owner") == uid: forget_site(db, s)
    r = db.get(M.KV, (OWN, uid)); db.delete(r) if r is not None else None


def owner_gone(o: M.User | None) -> bool:
    """A site is shown only while its maker is here: not suspended, not erased, and not on the way out (leaving.gone_for, the one question)."""
    from .leaving import gone_for
    return gone_for(None, o)


@router.get("/me/sites/{sid}/share")
def share(sid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The share link; the app draws its QR. Promote opens the existing Ads Manager with this link."""
    s = mine(db, u, sid)
    if not s.get("published") or s.get("hidden"): raise HTTPException(400, "Publish it first")
    link = f"{_base(req)}/s/{s['slug']}"
    return {"link": link, "qr": link, "promote": {"route": "BusinessCampaignNew", "params": {"url": link}}}


# ---------------- paid downloads
def paid(db: Session, s: dict, fmt: str) -> bool:
    return fmt in settings(db)["free"] or bool((s.get("paid") or {}).get(fmt))


def for_sale(db: Session, u: M.User, ref: str, item_code: str) -> bool:
    """Quote-time check from the price book: the person's own site, downloads on, the line matches the format, not owned yet."""
    m = re.match(r"^([a-f0-9]{16})\.(pdf|docx|png|jpg|zip)$", ref or "")
    if not m: return False
    s = _get(db, m[1])
    return bool(s) and s["owner"] == u.id and may(db, u, "sitesDownloads") and may(db, u, KINDS[s["kind"]]) and code(m[2]) == item_code and not paid(db, s, m[2])


def grant(db: Session, uid: str, ref: str, order_id: str):
    """Called only from price_book.on_paid (verified provider webhook). Idempotent per order."""
    m = re.match(r"^([a-f0-9]{16})\.(pdf|docx|png|jpg|zip)$", ref or ""); s = _get(db, m[1]) if m else None
    if not s or s["owner"] != uid: return
    p = dict(s.get("paid") or {}); p.setdefault(m[2], order_id); s["paid"] = p; _put(db, s)


def revoke(db: Session, uid: str, ref: str, order_id: str):
    """A refund of that order closes the download again."""
    m = re.match(r"^([a-f0-9]{16})\.(pdf|docx|png|jpg|zip)$", ref or ""); s = _get(db, m[1]) if m else None
    if s and s["owner"] == uid and (s.get("paid") or {}).get(m[2]) == order_id:
        p = dict(s["paid"]); p.pop(m[2]); s["paid"] = p; _put(db, s)


def _key() -> bytes:
    from . import config as _c
    return _c.MEDIA_LINK_KEY.encode()


def sig(sid: str, fmt: str, exp: int) -> str: return hmac.new(_key(), f"site:{sid}:{fmt}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


@router.get("/me/sites/{sid}/download/{fmt}")
def download(sid: str, fmt: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """After payment: a link (and the same link as a QR) that opens the file for 24 hours. Before: the price line to pay."""
    if fmt not in FORMATS: raise HTTPException(404, "Not found")
    s = mine(db, u, sid); need(db, u, "sitesDownloads")
    if not paid(db, s, fmt):
        from .price_book import PriceItem
        i = db.get(PriceItem, code(fmt))
        if not i or not i.active or i.price <= 0: raise HTTPException(409, "This download is not on sale yet")
        raise HTTPException(402, {"pay": {"code": i.code, "site": f"{sid}.{fmt}", "price": i.price}})
    exp = int(time.time()) + TOKEN_S
    link = f"{str(req.base_url).rstrip('/')}/_site/s/{s['slug']}/file/{fmt}?e={exp}&t={sig(sid, fmt, exp)}"
    return {"link": link, "qr": link, "expires": exp}


@site.get("/s/{slug}/file/{fmt}")
def file(slug: str, fmt: str, e: int, t: str, db: Session = Depends(get_db)):
    sid = _slug_owner(db, slug[:40]); s = _get(db, sid) if sid else None
    if fmt not in FORMATS or not s or e < time.time() or not hmac.compare_digest(t, sig(s["id"], fmt, e)) or not paid(db, s, fmt):
        raise HTTPException(404, "This link has ended")
    data, mime = render(s, fmt)
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{s["slug"]}.{fmt}"', "Cache-Control": "private, no-store"})


# ---------------- RAJI help (free, on the server: tidy, shorter, checks; it never publishes or pays)
COMMON = {"teh": "the", "recieve": "receive", "experiance": "experience", "managment": "management", "responsibilty": "responsibility",
          "acheive": "achieve", "adress": "address", "buisness": "business", "proffesional": "professional", "sucessful": "successful"}


class AskIn(BaseModel):
    text: str = Field(max_length=2000)
    ask: str = Field(default="tidy", pattern="^(tidy|shorter|formal)$")


def tidy(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\b(\w+)\b", lambda m: COMMON.get(m[1].lower(), m[1]), t)
    t = re.sub(r" ([,.!?])", r"\1", t)      # single spaces here (CodeQL polynomial-redos)
    t = re.sub(r"([.!?] )([a-z])", lambda m: m[1] + m[2].upper(), t)      # spaces are single here; no \s+ (CodeQL polynomial-redos)
    return t[:1].upper() + t[1:]


@router.post("/me/sites/raji")
def raji(b: AskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "sitesRaji"); t = tidy(b.text)
    if b.ask == "shorter": t = " ".join(re.split(r"(?<=[.!?])\s+", t)[:2])[:240]
    if b.ask == "formal": t = re.sub(r"\b(gonna|wanna|u|ur|pls|thx)\b", lambda m: {"gonna": "going to", "wanna": "want to", "u": "you", "ur": "your", "pls": "please", "thx": "thank you"}[m[1].lower()], t, flags=re.I)
    return {"text": t, "note": "A suggestion: change it or keep yours."}


@router.get("/me/sites/{sid}/check")
def check(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """RAJI's check before sharing or printing: what is missing, lines too long, card text that would not fit. Never a judgement of the person."""
    s = mine(db, u, sid); f = s["fields"]; notes = []
    if s["kind"] in ("resume", "card", "business") and not (f.get("phone") or f.get("email")): notes.append("Add a phone number or e-mail so people can reach you")
    if s["kind"] == "resume" and not f.get("experience"): notes.append("Add your experience")
    if s["kind"] in ("card", "idcard") and any(len(v) > 60 for v in f.values()): notes.append("Some lines are too long for a card; keep each under 60 letters")
    if s["kind"] == "card" and len(f) > 8: notes.append("A card reads best with 8 lines or fewer")
    if s["kind"] == "bio" and not s["links"]: notes.append("Add at least one link")
    printing = {"size": SIZE_MM.get(s["kind"], (210, 297)), "safeMarginMm": 3, "dpi": 300, "ok": not notes}
    return {"notes": notes, "print": printing if may(db, u, "sitesPrint") else None}


# ---------------- the public page
def _blocks(bs: list) -> str:
    return "".join(f'<section class="b {E(x["type"])}"><h2>{E(x["title"] or x["type"].title())}</h2><p>{E(x["text"]).replace(chr(10), "<br>")}</p></section>' for x in bs)


def on_accent(a: str) -> str:
    """Text on the look's accent colour: white on a deep one, near-black on a light one (sun), so a name or link reads (WCAG AA)."""
    try: r, g, b = (int(a.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError: return "#fff"
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4      # noqa: E731
    return "#141634" if 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b) > 0.3 else "#fff"


def page_html(s: dict, part: int = 0) -> str:
    a, d = two(s["look"]); f = s["fields"]; k = s["kind"]
    if k == "resume":
        body = (f'<div class="res"><aside><div class="av">{E(s["title"][:1])}</div><h1>{E(s["title"])}</h1><p>{E(f.get("role"))}</p>'
                f'<p>{E(f.get("email"))}<br>{E(f.get("phone"))}<br>{E(f.get("place"))}</p></aside><main>'
                + "".join(f'<h2>{n}</h2><p>{E(f.get(x)).replace(chr(10), "<br>")}</p>' for x, n in (("summary", "About"), ("experience", "Experience"), ("education", "Education"), ("skills", "Skills")) if f.get(x))
                + "</main></div>")
    elif k == "bio":
        body = f'<div class="bio"><div class="av">{E(s["title"][:1])}</div><h1>{E(s["title"])}</h1><p>{E(f.get("about"))}</p>' + "".join(f'<a class="lk" href="{E(x["url"])}" rel="nofollow noopener">{E(x["label"] or x["url"])}</a>' for x in s["links"]) + "</div>"
    elif k in ("card", "idcard"):
        back = "Not a government ID" if k == "idcard" else E(f.get("back") or "")
        body = (f'<div class="card {k}"><div class="front"><h1>{E(s["title"])}</h1><p>{E(f.get("role"))}</p><p>{E(f.get("phone"))} {E(f.get("email"))}</p>'
                f'<p>{E(f.get("org"))}</p></div><div class="back"><p>{back}</p><p>{E(f.get("place"))}</p></div></div>')
    else:
        ps = s["pages"]; part = min(max(part, 0), len(ps) - 1)
        nav = "".join(f'<a href="?page={i}"{" aria-current=page" if i == part else ""}>{E(p["name"])}</a>' for i, p in enumerate(ps)) if len(ps) > 1 else ""
        body = f'<div class="hero"><h1>{E(s["title"])}</h1><p>{E(f.get("tagline"))}</p></div>' + (f"<nav>{nav}</nav>" if nav else "") + _blocks(ps[part]["blocks"])
        if f.get("phone"): body += f'<p class="ct"><a class="lk" href="tel:{E(f["phone"])}">Call</a></p>'
    css = (f":root{{--a:{a};--d:{d};--at:{on_accent(a)}}}body{{margin:0;font:16px/1.55 system-ui,sans-serif;color:#141634;background:#fff}}@media(prefers-color-scheme:dark){{.lvsite{{background:#0b0f1a;color:#eef0ff}}}}"      # dark only inside the site: the page frame keeps its own colours
           "main,.bio,.card{max-width:860px;margin:auto}.hero{background:linear-gradient(135deg,var(--a),var(--d));color:#fff;padding:48px 20px}"
           ".lvsite nav{display:flex;gap:14px;padding:12px 20px;border-bottom:1px solid #8883}.lvsite nav a{color:inherit}.b{padding:16px 20px;max-width:860px;margin:auto}"      # scoped: the page frame has its own nav
           ".res{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);max-width:960px;margin:auto}.res aside{background:var(--d);color:#fff;padding:24px}.res main{padding:24px}"
           ".av{width:64px;height:64px;border-radius:50%;background:var(--a);color:var(--at);display:grid;place-items:center;font-size:28px;font-weight:800}"
           ".bio{text-align:center;padding:30px 16px}.bio .av{margin:auto}.lk{display:block;margin:10px auto;max-width:420px;padding:12px;border-radius:12px;background:var(--a);color:var(--at);text-decoration:none;font-weight:700}"
           ".card{display:grid;gap:16px;padding:20px}.card>div{border-radius:12px;padding:18px;aspect-ratio:89/51;border:1px solid #8885}.card .front{background:var(--d);color:#fff}"
           ".idcard>div{aspect-ratio:54/86;max-width:280px}.ct{padding:0 20px}@media(max-width:640px){.res{grid-template-columns:1fr}}")
    css += ".lvsite>footer{padding:20px;font-size:13px;color:#5f677f}@media(prefers-color-scheme:dark){.lvsite>footer{color:#9aa1b8}}"      # readable in both schemes (WCAG AA), no opacity
    return f'<style>{css}</style><div class="lvsite">{body}<footer>Made with LoopVib Sites</footer></div>'


@site.get("/s/{slug}", response_class=HTMLResponse)
def public(slug: str, req: Request, page: int = 0, db: Session = Depends(get_db)):
    sid = _slug_owner(db, slug[:40]); s = _get(db, sid) if sid else None
    o = db.get(M.User, s["owner"]) if s else None
    if not s or not s.get("published") or s.get("hidden") or owner_gone(o) or not may(db, o, KINDS[s["kind"]]): raise HTTPException(404, "Not found")
    from .public_site import page as P, cfg, site_js
    from . import sites_manager as SM
    SM.count_open(db, s); seo = SM.seo_of(db, s)
    return P(req, seo.get("title") or s["title"], seo.get("description") or (s["fields"].get("summary") or s["fields"].get("tagline") or s["fields"].get("about") or s["title"])[:160], page_html(s, page) + (form + site_js(cfg(req)) if (form := SM.form_html(db, s)) else ""),
             f"/s/{slug}" + (f"?page={page}" if page else ""), index=bool(s.get("search")) and s["kind"] != "idcard", ld=[ld(s, cfg(req)["base"])])


def ld(s: dict, base: str) -> dict:
    """SEO structured data from what the maker typed: a resume or portfolio is a Person, a business a LocalBusiness, a link page a ProfilePage."""
    f = s["fields"]; url = f"{base}/s/{s['slug']}"
    if s["kind"] == "business":
        return {"@context": "https://schema.org", "@type": "LocalBusiness", "name": s["title"], "url": url, **({"description": f["tagline"]} if f.get("tagline") else {}),
                **({"telephone": f["phone"]} if f.get("phone") else {}), **({"address": f["place"]} if f.get("place") else {})}
    person = {"@type": "Person", "name": s["title"], "url": url, **({"jobTitle": f["role"]} if f.get("role") else {}), **({"description": f.get("summary") or f.get("about") or f.get("tagline")} if (f.get("summary") or f.get("about") or f.get("tagline")) else {}),
              "sameAs": [x["url"] for x in s["links"] if x["url"].startswith("https://")][:10]}
    return {"@context": "https://schema.org", "@type": "ProfilePage", "mainEntity": person, "url": url}


def listed(db: Session) -> list[str]:
    """For the sitemap: published sites whose maker chose search, not hidden, kind switched on for everyone. ID cards never."""
    from .feature_center import may as m
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS).limit(20000)).all()
    out = [r.value for r in rows if isinstance(r.value, dict) and r.value.get("published") and r.value.get("search") and not r.value.get("hidden") and r.value.get("kind") != "idcard"]
    on = {k: m(db, None, "sites") and m(db, None, v) for k, v in KINDS.items()}
    out = [x for x in out if on.get(x["kind"])]
    if out:      # a page that answers "not found" (maker suspended, erased or leaving) is not offered to search engines: one question for all makers in hand
        from .leaving import Leaving, gone_ids
        ids = {x.get("owner") for x in out if x.get("owner")}; away = Leaving(db).among(ids)      # asked only about the makers in hand, never the whole list
        here = set(db.scalars(select(M.User.id).where(M.User.id.in_(ids), M.User.id.not_in(gone_ids())).limit(len(ids) or 1))) - away
        out = [x for x in out if x.get("owner") in here]
    return [x["slug"] for x in out][:5000]


# ---------------- files
SIZE_MM = {"card": (89, 51), "idcard": (54, 86)}


def _lines(s: dict) -> list[str]:
    f = s["fields"]; out = [s["title"], *[f"{k.title()}: {v}" for k, v in f.items() if v]]
    for p in s["pages"]:
        for b in p["blocks"]: out += [b["title"] or b["type"].title(), b["text"]]
    out += [f"{x['label']}: {x['url']}" for x in s["links"]]
    if s["kind"] == "idcard": out.append("Not a government ID")
    return [x for x in out if x]


def render(s: dict, fmt: str) -> tuple[bytes, str]:
    lines = _lines(s)
    if fmt == "zip":
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for i, p in enumerate(s["pages"] if s["kind"] in ("business", "portfolio") else [None]):
                name = "index.html" if i == 0 else f"page{i}.html"
                z.writestr(name, f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(s["title"])}</title></head><body>{page_html(s, i)}</body></html>')
        return b.getvalue(), "application/zip"
    if fmt == "docx": return _docx(lines), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if fmt == "pdf":
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas
        w, h = SIZE_MM.get(s["kind"], (210, 297)); b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(w * mm, h * mm)); y = h * mm - 12 * mm
        small = s["kind"] in SIZE_MM
        for i, ln in enumerate(lines):
            for part in [ln[j:j + (40 if small else 95)] for j in range(0, len(ln), 40 if small else 95)] or [""]:
                if y < 10 * mm: c.showPage(); y = h * mm - 12 * mm
                c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", (9 if small else 16) if i == 0 else (6 if small else 10)); c.drawString(4 * mm if small else 15 * mm, y, part); y -= (3.2 if small else 5.5) * mm
        c.save(); return b.getvalue(), "application/pdf"
    from PIL import Image, ImageDraw
    w, h = SIZE_MM.get(s["kind"], (210, 297)); px = lambda v: int(v / 25.4 * 150)      # noqa: E731  150 dpi
    a, d = two(s["look"])
    im = Image.new("RGB", (px(w), px(h)), "white"); g = ImageDraw.Draw(im); g.rectangle([0, 0, px(w), px(12)], fill=d); y = px(16)
    for ln in lines:
        if y > px(h) - 20: break
        g.text((px(4), y), ln[:80], fill="#141634"); y += 16
    b = io.BytesIO(); im.save(b, "PNG" if fmt == "png" else "JPEG", quality=92); return b.getvalue(), "image/png" if fmt == "png" else "image/jpeg"


def _docx(lines: list[str]) -> bytes:
    x = lambda t: html.escape(t, quote=False)      # noqa: E731
    body = "".join(f'<w:p><w:r>{"<w:rPr><w:b/></w:rPr>" if i == 0 else ""}<w:t xml:space="preserve">{x(t)}</w:t></w:r></w:p>' for i, t in enumerate(lines))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    return b.getvalue()


# ---------------- admin
class SettingsIn(BaseModel):
    free: list[str] = Field(default_factory=list, max_length=5)
    max: int = Field(default=20, ge=1, le=500)


@router.get("/admin/sites")
def admin_list(q: str = "", offset: int = 0, a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from sqlalchemy import func
    from .kvutil import kv_ms
    q = q.strip()[:80]; s = select(M.KV).where(M.KV.ns == NS); one = _get(db, sid) if q and (sid := _slug_owner(db, q.lower())) else None      # the exact link first, then the titles
    if q: s = s.where(M.KV.value["title"].as_string().icontains(q, autoescape=True), M.KV.key != (one["id"] if one else ""))
    total = (db.scalar(select(func.count()).select_from(s.subquery())) or 0) + bool(one); skip = max(0, offset)
    rows = db.scalars(s.order_by(kv_ms("created").desc(), M.KV.key).offset(max(0, skip - bool(one))).limit(200 - bool(one and not skip))).all()
    out = [*([one] if one and not skip else []), *(r.value for r in rows if isinstance(r.value, dict))]
    return {"total": total, "sites": [{k: s.get(k) for k in ("id", "owner", "kind", "title", "slug", "published", "hidden", "created")} | {"paid": sorted((s.get("paid") or {}))} for s in out],
            "settings": settings(db), "formats": {f: code(f) for f in FORMATS}}


@router.put("/admin/sites/{sid}/hide")
def admin_hide(sid: str, hide: bool = True, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    s = _get(db, sid)
    if not s: raise HTTPException(404, "Not found")
    s["hidden"] = bool(hide); _put(db, s); audit(db, a.handle, "sites.hide" if hide else "sites.show", sid); db.commit(); return {"ok": True, "hidden": s["hidden"]}


@router.put("/admin/sites/settings")
def admin_settings(b: SettingsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    v = {"free": [f for f in b.free if f in FORMATS], "max": b.max}
    was = (db.get(M.KV, ("settings", "sites")) or M.KV(value=None)).value
    db.merge(M.KV(ns="settings", key="sites", value=v)); audit(db, a.handle, "sites.settings", "", before=was, after=v); db.commit(); return v
