"""LoopVib Sites: website manager (vl9, 21 Dec; owner growth spec via vibeloop1: LoopVib-only, no third party). Extends sites.py; nothing here
reaches another company's service. Every part has its own switch, OFF; the admin turns it on for everyone, some people or some states.

  sitesVersions   each save keeps the last 10 versions; restore one (the current one is kept as a version first). Backup = a JSON file
                  of the site; restore from it (same kind only).
  sitesDomains    the LoopVib link name (subdomain-style slug) and a custom domain the maker owns. The check reads
                  https://<domain>/.well-known/loopvib-site.txt through the existing safe fetcher (link_preview: public addresses only,
                  every redirect checked); finding the token over HTTPS proves both the domain and a working certificate. Staff then
                  connect it on the server (GET /admin/sites/domains): nothing is pointed automatically.
  sitesSeo        per-site search title and description (shown in the page head); search on/off stays the maker's own choice.
  sitesAnalytics  the LoopVib pixel, only on pages made in LoopVib: a count of page opens per day, counted on our server when the page is
                  served. No cookie, no address, no device is kept. Only real counts are shown; none is ever made up.
  sitesForms      a contact form block on the site; answers go to the maker only (rate-limited per address, kept 180 days, never sold).
                  A sent form counts as a conversion in the maker's numbers.
  health          GET /me/sites/{sid}/health: published, not hidden, kind switched on, the page renders, missing contact, domain state."""
import json, re, secrets, time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, sites as SI
from .db import get_db
from .security import current_user
from .perms import perm
from .ratelimit import ip_limit

router = APIRouter(tags=["sites"])
site = APIRouter(prefix="/_site")
KEEP = 10
FORM_DAYS = 180
DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


def _kv(db: Session, ns: str, key: str, default):
    r = db.get(M.KV, (ns, key)); return r.value if r is not None and r.value is not None else default


def _set(db: Session, ns: str, key: str, v):
    r = db.get(M.KV, (ns, key))
    if r is None: db.add(M.KV(ns=ns, key=key, value=v))
    else: r.value = v


def own(db: Session, u: M.User, sid: str, key: str) -> dict:
    s = SI.mine(db, u, sid); SI.need(db, u, key); return s


# ---------------- versions and backup
def keep_version(db: Session, s: dict, why: str):
    """Called by sites.update before a change, and before a restore. The last KEEP versions."""
    v = list(_kv(db, "siteversions", s["id"], []))
    v.insert(0, {"at": int(time.time()), "why": why, "site": {k: s.get(k) for k in ("title", "look", "design", "fields", "pages", "links", "search", "seo")}})
    _set(db, "siteversions", s["id"], v[:KEEP])


@router.get("/me/sites/{sid}/versions")
def versions(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own(db, u, sid, "sitesVersions")
    return {"versions": [{"n": i, "at": x["at"], "why": x["why"], "title": x["site"]["title"]} for i, x in enumerate(_kv(db, "siteversions", sid, []))]}


@router.post("/me/sites/{sid}/versions/{n}/restore")
def restore(sid: str, n: int, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesVersions"); v = _kv(db, "siteversions", sid, [])
    if not 0 <= n < len(v): raise HTTPException(404, "Not found")
    back = v[n]["site"]; keep_version(db, s, "before restore"); s.update(back); SI._put(db, s); db.commit(); return SI.view(db, s, req)


@router.get("/me/sites/{sid}/backup")
def backup(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesVersions")
    data = {"loopvibSite": 1, "kind": s["kind"], **{k: s.get(k) for k in ("title", "look", "design", "fields", "pages", "links", "search", "seo")}}
    return Response(json.dumps(data, ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{s["slug"]}-backup.json"'})


class BackupIn(BaseModel):
    data: dict


@router.post("/me/sites/{sid}/backup")
def from_backup(sid: str, b: BackupIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesVersions"); d = b.data
    if d.get("loopvibSite") != 1 or d.get("kind") != s["kind"]: raise HTTPException(400, "That backup is not for this kind of site")
    try: clean = SI._clean(SI.SiteIn(kind=s["kind"], title=d.get("title") or s["title"], look=d.get("look") or "blue", design=d.get("design"),
                                     fields=d.get("fields") or {}, pages=d.get("pages") or [], links=d.get("links") or [], search=bool(d.get("search"))))
    except Exception: raise HTTPException(400, "That backup could not be read")
    keep_version(db, s, "before backup restore"); s.update(clean); s["seo"] = _seo_clean(d.get("seo") or {}); SI._put(db, s); db.commit(); return SI.view(db, s, req)


# ---------------- SEO manager
class SeoIn(BaseModel):
    title: str = Field(default="", max_length=70)
    description: str = Field(default="", max_length=170)


def _seo_clean(d: dict) -> dict: return {"title": str(d.get("title") or "")[:70], "description": str(d.get("description") or "")[:170]}


@router.put("/me/sites/{sid}/seo")
def put_seo(sid: str, b: SeoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesSeo"); keep_version(db, s, "search text"); s["seo"] = _seo_clean(b.model_dump()); SI._put(db, s); db.commit(); return s["seo"]


def seo_of(db: Session, s: dict) -> dict:
    """What sites.public puts in the page head: the maker's own search text while sitesSeo is on for them."""
    o = db.get(M.User, s["owner"]); x = s.get("seo") or {}
    return x if x and o and SI.may(db, o, "sitesSeo") else {}


# ---------------- domains
class DomainIn(BaseModel):
    domain: str = Field(max_length=253)


@router.put("/me/sites/{sid}/domain")
def put_domain(sid: str, b: DomainIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesDomains"); d = b.domain.strip().lower().removeprefix("https://").removeprefix("http://").rstrip("/")
    if not DOMAIN.match(d) or d.endswith(("loopvib.app", "vibeloop.app")): raise HTTPException(400, "Type a domain you own, like www.myshop.in")
    holder = _kv(db, "sitedomain", d, None)
    if holder and holder != sid: raise HTTPException(409, "That domain is already linked to another site")
    old = (s.get("domain") or {}).get("name")
    if old and old != d: r = db.get(M.KV, ("sitedomain", old)); db.delete(r) if r is not None else None
    s["domain"] = {"name": d, "token": secrets.token_hex(12), "state": "waiting", "checked": None}
    _set(db, "sitedomain", d, sid); SI._put(db, s); db.commit()
    return {**s["domain"], "file": "/.well-known/loopvib-site.txt", "say": "Put a file at that address on your domain with only the token in it, over HTTPS, then press Check."}


@router.post("/me/sites/{sid}/domain/check")
def check_domain(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesDomains"); d = s.get("domain")
    if not d: raise HTTPException(400, "Add a domain first")
    from . import link_preview as LP
    try:
        r = LP.fetch(db, f"https://{d['name']}/.well-known/loopvib-site.txt", types=("text/plain", "application/octet-stream"), most=200, raw=True)
        ok = r["body"].decode("utf-8", "replace").strip() == d["token"]; why = None if ok else "The file was found, but the token in it is different"
    except HTTPException as e: ok, why = False, f"Not reached over HTTPS: {e.detail}"
    s = SI._get(db, sid); s["domain"] = {**d, "state": "verified" if ok else "waiting", "checked": int(time.time())}; SI._put(db, s); db.commit()
    return {**s["domain"], "why": why}


@router.delete("/me/sites/{sid}/domain")
def drop_domain(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = own(db, u, sid, "sitesDomains"); d = (s.pop("domain", None) or {}).get("name")
    if d: r = db.get(M.KV, ("sitedomain", d)); db.delete(r) if r is not None else None
    SI._put(db, s); db.commit(); return {"ok": True}


@router.get("/admin/sites/domains")
def admin_domains(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == "sitedomain").limit(5000)).all()
    out = []
    for r in rows:
        s = SI._get(db, r.value) if isinstance(r.value, str) else None
        if s and s.get("domain"): out.append({"domain": r.key, "site": s["id"], "slug": s["slug"], "owner": s["owner"], "state": s["domain"]["state"], "checked": s["domain"]["checked"]})
    return {"domains": out}


# ---------------- the LoopVib pixel (counts on our server when a LoopVib page is served) and forms
def today() -> str: return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def count_open(db: Session, s: dict):
    """Called by sites.public. Opens per day for 90 days; nothing about the visitor is kept."""
    o = db.get(M.User, s["owner"])
    if not o or not SI.may(db, o, "sitesAnalytics"): return
    v = dict(_kv(db, "sitestats", s["id"], {})); d = today(); v[d] = int(v.get(d, 0)) + 1
    _set(db, "sitestats", s["id"], {k: v[k] for k in sorted(v)[-90:]}); db.commit()


@router.get("/me/sites/{sid}/stats")
def stats(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own(db, u, sid, "sitesAnalytics"); v = _kv(db, "sitestats", sid, {}); forms = _kv(db, "siteforms", sid, [])
    return {"days": [{"day": k, "opens": v[k]} for k in sorted(v)], "opens": sum(v.values()), "forms": len(forms),
            "note": "Counted on LoopVib when your page is opened; nothing about the visitor is kept."}


class FormIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    contact: str = Field(min_length=3, max_length=120)
    message: str = Field(default="", max_length=1000)


@site.post("/s/{slug}/form", dependencies=[Depends(ip_limit("site_form"))])
def send_form(slug: str, b: FormIn, db: Session = Depends(get_db)):
    sid = SI._slug_owner(db, slug[:40]); s = SI._get(db, sid) if sid else None; o = db.get(M.User, s["owner"]) if s else None
    if not s or not s.get("published") or s.get("hidden") or not o or o.suspended or not SI.may(db, o, "sitesForms"): raise HTTPException(404, "Not found")
    now = int(time.time()); keep = [x for x in _kv(db, "siteforms", sid, []) if x["at"] > now - FORM_DAYS * 86400][-499:]
    keep.append({"at": now, "name": b.name.strip(), "contact": b.contact.strip(), "message": b.message.strip()})
    _set(db, "siteforms", sid, keep)
    db.add(M.Notice(user_id=o.id, module="social", kind="site_form", title="Someone wrote on your site", body=f"{b.name.strip()[:40]} sent a message on {s['title'][:40]}"[:200], route="Sites", params={"id": sid}))
    db.commit(); return {"ok": True}


@router.get("/me/sites/{sid}/forms")
def forms(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own(db, u, sid, "sitesForms"); return {"answers": list(reversed(_kv(db, "siteforms", sid, [])))}


def form_html(db: Session, s: dict) -> str:
    o = db.get(M.User, s["owner"])
    if s["kind"] not in ("business", "portfolio", "resume") or not o or not SI.may(db, o, "sitesForms"): return ""
    return (f'<form class="b sf" method="post" onsubmit="event.preventDefault();var f=new FormData(this);fetch(location.pathname.replace(/\\/$/,\'\')+\'/form\','
            f'{{method:\'POST\',headers:{{\'Content-Type\':\'application/json\'}},body:JSON.stringify(Object.fromEntries(f))}}).then(function(r){{this.innerHTML=r.ok?\'<p>Sent. Thank you.</p>\':\'<p>Not sent. Try again later.</p>\'}}.bind(this))">'
            '<h2>Write to us</h2><input name="name" required maxlength="80" placeholder="Your name" aria-label="Your name">'
            '<input name="contact" required maxlength="120" placeholder="Phone or e-mail" aria-label="Phone or e-mail">'
            '<textarea name="message" maxlength="1000" placeholder="Message" aria-label="Message"></textarea><button>Send</button></form>'
            '<style>.sf{display:grid;gap:8px;max-width:520px}.sf input,.sf textarea,.sf button{font:inherit;padding:10px;border-radius:10px;border:1px solid #8886}'
            '.sf button{background:var(--a);color:#fff;border:0;font-weight:700}</style>')


@router.get("/me/sites/{sid}/health")
def health(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = SI.mine(db, u, sid); f = s["fields"]; items = []
    items.append(("published", bool(s.get("published")), "Publish it so people can open the link"))
    items.append(("not hidden", not s.get("hidden"), "LoopVib staff hid this site; open Help to ask why"))
    try: SI.page_html(s); ok = True
    except Exception: ok = False
    items.append(("page builds", ok, "The page could not be built; edit and save it again"))
    items.append(("contact", bool(f.get("phone") or f.get("email") or s["links"]) or s["kind"] == "idcard", "Add a phone, e-mail or link"))
    d = s.get("domain")
    if d: items.append(("domain", d["state"] == "verified", "Your domain is not checked yet"))
    return {"checks": [{"name": n, "ok": o, **({} if o else {"fix": why})} for n, o, why in items], "ok": all(o for _, o, _w in items)}
