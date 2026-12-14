"""EM-13-008 Question posts and EM-13-009 Link posts (Glow).
Both are ordinary Drops created through the normal create path (moderation, rate limits, audiences, scheduling, mentions)
and then tagged; the extra data lives in the post's existing `canvas` JSON, so there is no migration and no serializer change.
  POST /posts/question {text, ...}  → kind "question"; answers are comments; the author pins one as the best answer (existing pin)
  POST /posts/link {url, text, ...} → kind "link", canvas.link = {url, domain}
Link safety: https only, no IP-literal / local / internal hosts, no credentials in the URL, admin blocked-domain list
(KV postlinks/blocked). The server never fetches the URL (no SSRF, no tracking); the app shows the domain and opens it
outside LoopVib. Switches features.questionPosts / features.linkPosts — both off by default."""
import ipaddress
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .config_resolver import BASE

router = APIRouter()
BASE["features"].setdefault("questionPosts", False)
BASE["features"].setdefault("linkPosts", False)
BAD_SUFFIX = (".local", ".internal", ".localhost", ".lan", ".home", ".corp", ".onion")


def _on(db: Session, u: M.User, flag: str, what: str):
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(403, f"{what} are turned off")


def blocked_domains(db: Session) -> list[str]:
    r = db.get(M.KV, ("postlinks", "blocked")); return list((r.value or {}).get("domains") or []) if r else []


def clean_link(db: Session, url: str) -> dict:
    url = (url or "").strip()
    if len(url) > 500: raise HTTPException(400, "That link is too long")
    try: p = urlparse(url)
    except ValueError: raise HTTPException(400, "That doesn't look like a link")
    host = (p.hostname or "").lower().rstrip(".")
    if p.scheme != "https" or not host: raise HTTPException(400, "Links must start with https://")
    if p.username or p.password: raise HTTPException(400, "Links can't contain a username or password")
    try: ipaddress.ip_address(host); raise HTTPException(400, "Use a website address, not an IP address")
    except ValueError: pass
    if "." not in host or host == "localhost" or host.endswith(BAD_SUFFIX): raise HTTPException(400, "That link can't be shared")
    if any(host == d or host.endswith("." + d) for d in blocked_domains(db)): raise HTTPException(400, "Links to this site can't be shared on Glow")
    return {"url": url, "domain": host.removeprefix("www.")}


class KindIn(BaseModel):
    text: str = Field(min_length=1, max_length=2200)
    interest: str = Field(default="Life", max_length=30)
    audience: str = Field(default="public", max_length=12)
    tags: list[str] = Field(default_factory=list, max_length=20)
    bg: str | None = Field(default=None, max_length=20)
    publishAt: int | None = Field(default=None, ge=0)

class LinkIn(KindIn):
    text: str = Field(default="", max_length=2200)      # the link is the content: words are optional
    url: str = Field(max_length=500)


def _create(db: Session, u: M.User, b: KindIn, kind: str, canvas: dict):
    from .main import PostIn, create_post
    from .serial import post_json
    pin = PostIn(kind="thought", text=b.text, interest=b.interest, audience=b.audience, tags=b.tags, bg=b.bg, publishAt=b.publishAt)
    pin._content = kind == "link"
    out = create_post(pin, u, db)
    p = db.get(M.Post, out["id"]); p.kind = kind; p.canvas = {**(p.canvas or {}), **canvas}
    db.commit(); return post_json(db, p, u)


@router.post("/posts/question")
def create_question(b: KindIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u, "questionPosts", "Question posts")
    if b.audience == "chosen": raise HTTPException(400, "Questions can't be for chosen people")
    if b.audience == "members": raise HTTPException(400, "Questions can't be members-only")
    return _create(db, u, b, "question", {"question": True})


@router.post("/posts/link")
def create_link(b: LinkIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u, "linkPosts", "Link posts")
    if b.audience == "chosen": raise HTTPException(400, "Link posts can't be for chosen people")
    if b.audience == "members": raise HTTPException(400, "Link posts can't be members-only")
    return _create(db, u, b, "link", {"link": clean_link(db, b.url)})


from .perms import perm
STAFF = perm("content")

@router.get("/admin/post-links/blocked")
def get_blocked(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"domains": blocked_domains(db)}

@router.put("/admin/post-links/blocked")
def put_blocked(domains: list[str] = Body(..., embed=True), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    ds = sorted({d.strip().lower().removeprefix("www.") for d in domains if d.strip()})[:2000]
    from .kvutil import kv_put
    kv_put(db, "postlinks", "blocked", {"domains": ds}); audit(db, a.handle, "postlinks.blocked", str(len(ds))); db.commit()
    return {"domains": ds}
