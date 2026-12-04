"""C/79: the banner, extra menu and footer links, footer note and search details of each website. Empty = exactly as built.

  GET /admin/site-look → {site: look}      PUT /admin/site-look/{site} {…, was, reason}     `was` = the look the page showed: 409 when somebody changed it since
Sites: "pages" (the pages this server makes: /@handle, /p/…, help) and the websites of web_properties. Those three read theirs from GET /web-properties → look.
Nothing here can remove what is built in: the menu, the legal links and the credit stay."""
import re, time
from fastapi import APIRouter, Depends, HTTPException
from typing import Literal
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit
from .web_properties import PROPS, HOST_RE

router = APIRouter(tags=["site"])
SITES = {"pages": "Public profile, post and help pages", **PROPS}; NS, CACHE_KEY = "site_look", "site:look"
PATH = re.compile(r"/(?![/\\])[A-Za-z0-9@._~/%?=&#-]{0,200}")

def _link(v: str) -> str:
    """A page of the same website (/help) or an https address. Never a script, a login or a port."""
    v = v.strip()
    if PATH.fullmatch(v): return v
    if m := re.fullmatch(r"https://([a-z0-9.-]+)(/[A-Za-z0-9@._~/%?=&#-]{0,250})?", v):
        if HOST_RE.match(m[1]): return v
    raise ValueError("A link is a page of this website (/help) or an https address")

class Link(BaseModel):
    text: str = Field(min_length=1, max_length=30); link: str = Field(max_length=300)
    _l = field_validator("link")(classmethod(lambda cls, v: _link(v)))
class Banner(BaseModel):
    text: str = Field(default="", max_length=160); link: str = Field(default="", max_length=300); until: int | None = Field(default=None, ge=0)      # ms; None = until it is taken away
    _l = field_validator("link")(classmethod(lambda cls, v: _link(v) if v.strip() else ""))
class Look(BaseModel):
    banner: Banner = Banner(); header: list[Link] = Field(default_factory=list, max_length=4); footer: list[Link] = Field(default_factory=list, max_length=8)
    note: str = Field(default="", max_length=200); title: str = Field(default="", max_length=70); description: str = Field(default="", max_length=300)
    hideFromSearch: bool = False
    hidePages: list[Literal["features", "products", "creators", "business", "advertisers", "about"]] = Field(default_factory=list, max_length=6)   # R160: landing only; legal, safety, help, contact and sign-in pages always stay
EMPTY = Look().model_dump()

def looks(db: Session) -> dict[str, dict]:
    rows = {k.key: k.value for k in db.query(M.KV).filter(M.KV.ns == NS)}
    return {s: {**EMPTY, **(rows.get(s) or {})} for s in SITES}

def shown(db: Session, site: str) -> dict | None:
    """What visitors get; None while nothing was set. A banner whose time is over is gone."""
    v = cache.get_or_set(CACHE_KEY, 30, lambda: looks(db))[site]
    if (u := v["banner"]["until"]) and u <= time.time() * 1000: v = {**v, "banner": EMPTY["banner"]}
    return v if v != EMPTY else None

class LookIn(Look): was: Look; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/site-look")
def get_looks(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return looks(db)

@router.put("/admin/site-look/{site}")
def put_look(site: str, b: LookIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if site not in SITES: raise HTTPException(404, "Unknown website")
    if b.hidePages and site != "landing": raise HTTPException(422, "Only the landing website has pages that can be hidden")
    r = kv_lock(db, NS, site, {}); new = b.model_dump(exclude={"was", "reason"})
    if {**EMPTY, **(r.value or {})} != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this website since. Load it again")
    r.value = new; changed = [k for k in new if new[k] != b.was.model_dump()[k]]
    audit(db, a.handle, "site.look", f"{site} ({b.reason}): " + "; ".join(f"{k}: {str(b.was.model_dump()[k])[:300]} → {str(new[k])[:300]}" for k in changed)); db.commit(); cache.delete(CACHE_KEY)
    return new
