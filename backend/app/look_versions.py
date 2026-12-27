"""Versions of a website's look (features.lookVersions, OFF; the RAJI 1.0 package's "design versions", 27 Dec). Per website (= per brand: pages, webapp, landing, adsPortal).

The live look stays where it is (site_look, KV ns "site_look"): that save is version 1, nothing is stored twice. This file keeps the OTHER versions
(drafts and earlier ones) in KV ns "site_look_v", one row per website: {"next": n, "live": n, "versions": [{n, by, at, note, state, from, look}]}
(the live version's row has look None: its look is the live save).
  GET  /admin/site-look/{site}/versions                 the list, newest first: who, when, note, state (live | draft | old), from (staff | raji)
  GET  /admin/site-look/{site}/versions/{n}             one version with its look
  POST /admin/site-look/{site}/versions {look, note}    a draft typed by staff
  POST /admin/site-look/{site}/versions/ask {wish, note} a draft from RAJI: the live look with the wish applied to the website's own words (RAJI's own server model,
                                                        nothing paid; when no model answers, the draft is the live look and says so: staff edit it by hand)
  POST /admin/site-look/{site}/versions/{n}/live {reason}  go live with that version, also an earlier one (go back); the live look of before stays as a version
Nothing changes what visitors see until somebody with config.write says "go live"; every go-live is audited like a save."""
import json, re, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit
from . import site_look as SL

router = APIRouter(tags=["site"]); NS = "site_look_v"; KEEP = 40


def on(db: Session) -> bool:
    from .public_discover import on as _on
    return _on(db, "lookVersions")


def _must(db: Session, site: str) -> None:
    if not on(db): raise HTTPException(404, "Look versions are turned off")
    if site not in SL.SITES: raise HTTPException(404, "Unknown website")


def _row(db: Session, site: str, lock: bool = False) -> tuple:
    from .kvutil import kv_lock
    r = kv_lock(db, NS, site, {}) if lock else db.get(M.KV, (NS, site))
    v = dict((r.value if r else None) or {})
    if not v.get("versions"):      # the first time: the live save is version 1
        v = {"next": 2, "live": 1, "versions": [{"n": 1, "by": "", "at": 0, "note": "The look as it was saved before versions were kept", "state": "live", "from": "staff", "look": None}]}
    return r, v


def _live_look(db: Session, site: str) -> dict: return SL.looks(db)[site]


def _public(v: dict, live_look: dict | None = None, full: bool = False) -> list[dict]:
    out = []
    for x in sorted(v["versions"], key=lambda x: -x["n"]):
        y = {k: x[k] for k in ("n", "by", "at", "note", "state", "from")}
        if "wish" in x: y["wish"] = x["wish"]; y["drafted"] = x.get("drafted", False)
        if full: y["look"] = live_look if x["state"] == "live" else x["look"]
        out.append(y)
    return out


class DraftIn(BaseModel): look: SL.Look; note: str = Field(min_length=3, max_length=200)
class WishIn(BaseModel): wish: str = Field(min_length=5, max_length=500); note: str = Field(default="", max_length=200)
class LiveIn(BaseModel): reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/site-look/{site}/versions")
def list_versions(site: str, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    _must(db, site); _, v = _row(db, site)
    return {"site": site, "live": v["live"], "versions": _public(v)}


@router.get("/admin/site-look/{site}/versions/{n}")
def one_version(site: str, n: int, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    _must(db, site); _, v = _row(db, site)
    x = next((x for x in v["versions"] if x["n"] == n), None)
    if not x: raise HTTPException(404, "No such version")
    return {**x, "look": _live_look(db, site) if x["state"] == "live" else x["look"]}


def _add(db: Session, site: str, a: M.User, look: dict, note: str, src: str, **more) -> dict:
    r, v = _row(db, site, lock=True); n = v["next"]
    x = {"n": n, "by": a.handle, "at": M.now_ms(), "note": note, "state": "draft", "from": src, "look": look, **more}
    live = [y for y in v["versions"] if y["state"] == "live"]; rest = [y for y in v["versions"] if y["state"] != "live"] + [x]
    v["versions"] = live + rest[-(KEEP - 1):]; v["next"] = n + 1      # the oldest drafts and old versions fall away, the live one never
    r.value = v; db.commit(); return x


@router.post("/admin/site-look/{site}/versions")
def draft(site: str, b: DraftIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    _must(db, site); SL.check_site(site, b.look)
    x = _add(db, site, a, b.look.model_dump(), b.note, "staff"); audit(db, a.handle, "site.look.draft", f"{site} v{x['n']}: {b.note}"); db.commit()
    return {k: x[k] for k in ("n", "by", "at", "note", "state", "from")}


_PROMPT = ("You change the words of a website for its owner. Answer with ONE JSON object only: the keys you change, each with its new plain text. "
           "Allowed keys: {keys}. No other keys, no HTML, no names of other companies, no prices or figures that were not in the wish. Current words: {now}. Wish: {wish}")


def raji_draft(db: Session, site: str, live: dict, wish: str) -> tuple[dict, bool]:
    """The live look with the wish applied to the website's own words by RAJI's server model. (look, True) when RAJI drafted, (live look, False) when no model answered."""
    from . import rji_models as RM
    keys = ["banner.text", "note", "title", "description", *(SL.COPY_KEYS if site == "landing" else ())]
    now = {"banner.text": live["banner"]["text"], "note": live["note"], "title": live["title"], "description": live["description"], **({k: t for k, t in live["texts"].items() if k in SL.COPY_KEYS} if site == "landing" else {})}
    try: text = RM.server_reply(RM.config(db), [{"role": "user", "content": _PROMPT.format(keys=", ".join(keys), now=json.dumps(now, ensure_ascii=False)[:3000], wish=wish[:500])}])
    except Exception: text = None
    m = re.search(r"\{.*\}", text or "", re.S)
    try: got = json.loads(m[0]) if m else None
    except Exception: got = None
    if not isinstance(got, dict): return live, False
    look = json.loads(json.dumps(live)); changed = False
    for k, t in got.items():
        if k not in keys or not isinstance(t, str): continue
        t = re.sub(r"<[^>]*>", "", t).strip()
        if k == "banner.text": look["banner"]["text"] = t[:160]
        elif k in ("note", "title", "description"): look[k] = t[:{"note": 200, "title": 70, "description": 300}[k]]
        else: look["texts"][k] = t[:400]
        changed = True
    try: SL.Look(**look)
    except Exception: return live, False
    return look, changed


@router.post("/admin/site-look/{site}/versions/ask")
def ask(site: str, b: WishIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    _must(db, site); live = _live_look(db, site); look, drafted = raji_draft(db, site, live, b.wish)
    note = b.note or ("RAJI's draft for: " + b.wish[:120] if drafted else "RAJI could not draft this (no model answered); the live look, edit it by hand")
    x = _add(db, site, a, look, note, "raji", wish=b.wish, drafted=drafted); audit(db, a.handle, "site.look.draft", f"{site} v{x['n']} by RAJI ({'drafted' if drafted else 'not drafted'}): {b.wish[:160]}"); db.commit()
    return {**{k: x[k] for k in ("n", "by", "at", "note", "state", "from")}, "wish": b.wish, "drafted": drafted}


@router.post("/admin/site-look/{site}/versions/{n}/live")
def go_live(site: str, n: int, b: LiveIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _must(db, site); r, v = _row(db, site, lock=True)
    x = next((x for x in v["versions"] if x["n"] == n), None)
    if not x: raise HTTPException(404, "No such version")
    if x["state"] == "live": raise HTTPException(409, "This version is live already")
    look = SL.Look(**x["look"]); SL.check_site(site, look)
    was = _live_look(db, site); live = next(y for y in v["versions"] if y["state"] == "live")
    live["state"] = "old"; live["look"] = was      # the look of before stays, so one can go back to it
    x["state"] = "live"; x["look"] = None; v["live"] = n; r.value = v
    s = kv_lock(db, NS[:-2], site, {}); new = look.model_dump(); s.value = new
    changed = [k for k in new if new[k] != was[k]]
    audit(db, a.handle, "site.look", f"{site} ({b.reason}; version {n} live, was {live['n']}): " + "; ".join(f"{k}: {str(was[k])[:300]} → {str(new[k])[:300]}" for k in changed))
    db.commit(); cache.delete(SL.CACHE_KEY)
    return {"site": site, "live": n, "versions": _public(v)}


from .config_resolver import BASE as _BASE      # noqa: E402
from .feature_registry import META as _META      # noqa: E402
_BASE["features"].setdefault("lookVersions", False); _META["lookVersions"] = ("website", "vibeloop4b", "normal", [])      # 27 Dec: versions of a website's look, drafts, go live and go back; OFF
