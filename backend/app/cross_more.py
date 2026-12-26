"""More of the person's own outside accounts (page 99; extends cross_post.py). Every part has its own switch, all OFF, and works only through each app's official way with the person's own link.
  crossNumbers   GET  /me/cross/numbers                      views, likes, comments, shares and saves of the posts LoopVib sent, and followers. What an app does not give is empty, never a zero.
  crossRivals    GET|PUT /me/cross/rivals {items: [{svc, name}]}   the public numbers of a named business account or channel, where the app gives them (Instagram business accounts, YouTube channels)
  crossHide      POST /me/cross/inbox/hide {svc, acc, id, postId, hide, sure}   a comment under the person's own post, out of sight or back; only after their yes
  crossMentions  GET  /me/cross/mentions                     posts that name or tag the person's account, as the app itself hands them out; no reading of the whole app
Everything is read when the page is opened and not stored. Only the names to look at and the ids of comments hidden here are kept, on the link itself (crossLink: rivals, hidden), and go with it.
WAITS FOR: the app ids and secrets in Admin, Other apps, and each app's review of the extra rights (cross_net.MORE). Somebody who linked before links again once. NOT TRIED AGAINST THE REAL SERVICES."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import cross_net as X, cross_post as P, models as M, near_base as N
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["cross-post"]); log = logging.getLogger("vibeloop")
PARTS = {"crossAccounts": ["crossPost"], "crossNumbers": ["crossPost"], "crossRivals": ["crossPost"], "crossHide": ["crossPost", "crossInbox"], "crossMentions": ["crossPost", "crossInbox"]}
for _k, _n in PARTS.items(): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop15", "high", _n))
MOST = 10


@router.get("/me/cross/numbers")
def numbers(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    P._need(db, u); N.need(db, u, "crossNumbers"); uid = u.id; links = P.live(db, u, skip=())
    def read(l, tok):
        try: many = X.followers(l["svc"], l["cfg"], tok, l["to"])
        except X.Refused as e:
            if e.relink: raise
            many = None
        rows, why = [], None
        for pid, rid in l["posts"]:
            try: rows.append({"postId": pid, **X.numbers(l["svc"], l["cfg"], tok, l["to"], rid)})
            except X.Refused as e:
                if e.relink: raise
                why = e.why      # one post that was deleted there does not take the others away
        return many, rows, why
    got, bad = P.ask_all(db, uid, links, read); ids = {r["postId"] for _, (_, rows, _) in got for r in rows}; names = {i: " ".join((p.text or "").split())[:80] for i in ids if (p := db.get(M.Post, i)) and p.author_id == uid}
    out = [{"app": l["svc"], "appName": X.NAMES[l["svc"]], "acc": l["acc"], "account": l["name"], "followers": many, "posts": [{**r, "text": names.get(r["postId"], "")} for r in rows], "why": why, "gives": l["svc"] != "telegram"} for l, (many, rows, why) in got]
    total = {k: sum(v) if (v := [r[k] for a in out for r in a["posts"] if r[k] is not None]) else None for k in X.KINDS}
    return {"accounts": out, "total": total, "notRead": [{**b, "appName": X.NAMES[b["app"]]} for b in bad], "at": M.now_ms(), "note": "The newest five posts that LoopVib sent to each account. A line means that the app does not give that number. Numbers of different apps are counted in different ways."}


class RivalIn(BaseModel): svc: Literal["instagram", "youtube"]; name: str = Field(pattern=r"^@?[A-Za-z0-9_.\-]{2,60}$")
class RivalsIn(BaseModel): items: list[RivalIn] = Field(max_length=MOST)

def _rivals(db: Session, u: M.User) -> tuple[list[dict], list[dict]]:
    """One account of each app asks (the first that is linked); the names may stand on any of them."""
    links: dict = {}
    for l in P.live(db, u, skip=("telegram", "facebook", "threads"), posts=0): x = links.setdefault(l["svc"], l); x["rivals"] = list(dict.fromkeys([*x["rivals"], *l["rivals"]]))[:MOST]
    return list(links.values()), [{"svc": l["svc"], "name": n} for l in links.values() for n in l["rivals"]]

@router.get("/me/cross/rivals")
def rivals(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    P._need(db, u); N.need(db, u, "crossRivals"); uid = u.id; links, items = _rivals(db, u)
    def read(l, tok):
        rows = []
        for n in l["rivals"]:
            try: rows.append({"svc": l["svc"], "asked": n, **X.rival(l["svc"], l["cfg"], tok, l["to"], n), "why": None})
            except X.Refused as e:
                if e.relink: raise
                rows.append({"svc": l["svc"], "asked": n, "name": "@" + n, "followers": None, "posts": None, "likes": None, "comments": None, "why": e.why})
        return rows
    got, bad = P.ask_all(db, uid, [l for l in links if l["rivals"]], read)
    return {"items": [{**r, "appName": X.NAMES[r["svc"]]} for _, rows in got for r in rows], "names": items, "apps": [{"id": l["svc"], "name": X.NAMES[l["svc"]]} for l in links], "most": MOST, "notRead": [{**b, "appName": X.NAMES[b["app"]]} for b in bad],
            "note": "Only public numbers that the app itself gives. Likes and comments are the middle of the newest posts. Personal and private accounts are never shown, and the other account is not told by us."}

@router.put("/me/cross/rivals")
def put_rivals(b: RivalsIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    P._need(db, u); N.need(db, u, "crossRivals"); links, _ = _rivals(db, u); have = {l["svc"] for l in links}
    if any(i.svc not in have for i in b.items): raise HTTPException(409, "Link that app first")
    for l in links:
        for acc, _ in P._all(db, u.id, l["svc"]):
            r = db.get(M.KV, (P.LINK, f"{u.id}:{P._tail(l['svc'], acc)}"), with_for_update=True)
            if r: r.value = {**r.value, "rivals": list(dict.fromkeys(i.name.lstrip("@").lower() for i in b.items if i.svc == l["svc"])) if acc == l["acc"] else []}
    db.commit(); return {"names": _rivals(db, u)[1]}


class HideIn(BaseModel): svc: P.Svc; acc: str = Field("", pattern=P.ACC); id: str = Field(pattern=r"^[A-Za-z0-9_.\-]{1,120}$"); postId: str = Field(max_length=40); hide: bool; sure: bool = False

@router.post("/me/cross/inbox/hide")
def hide(b: HideIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """Only a comment that stands under a post LoopVib sent for this person (asked again now), so an id from somewhere else can't hide anything. Showing again: only what was hidden here."""
    P._need(db, u, b.svc, P.INBOX); N.need(db, u, "crossHide"); P._need_acc(db, u, b.acc); v = P._link(db, u.id, b.svc, b.acc); tail = P._tail(b.svc, b.acc)
    if not b.sure: raise HTTPException(409, "Say yes first: the comment goes out of sight for everybody there" if b.hide else "Say yes first: everybody there sees the comment again")
    if b.svc == "telegram": raise HTTPException(409, "Hide this one in the app itself")
    if not v or not v.get("to") or v.get("ended"): raise HTTPException(409, f"Link {X.NAMES[b.svc]} first")
    j = N.get(db, P.JOB, P._job_key(b.postId, b.svc, v))
    if j.get("by") != u.id or j.get("state") != "sent": raise HTTPException(404, "That comment is not under a post of yours")
    if not b.hide and b.id not in (v.get("hidden") or []): raise HTTPException(404, "That comment was not hidden here")
    c = P._cfg(db, b.svc); tok, to = P._open_link(v); secret = P.decrypt(c["secret"]); uid, handle = u.id, u.handle; db.commit()
    try:
        tok = X.fresh(b.svc, c, secret, tok)
        if b.hide and b.id not in {x["id"] for x in X.comments(b.svc, c, tok, to, j["id"])}: raise HTTPException(404, "That comment is not under a post of yours")
        X.hide(b.svc, c, tok, to, b.id, b.hide)
    except X.Refused as e: raise HTTPException(502 if e.again else 409, e.why)
    if r := db.get(M.KV, (P.LINK, f"{uid}:{tail}"), with_for_update=True):
        r.value = {**r.value, "hidden": [x for x in r.value.get("hidden") or [] if x != b.id][-199:] + ([b.id] if b.hide else [])}
    audit(db, handle, "cross.hide" if b.hide else "cross.show", b.svc); db.commit(); return {"hidden": b.hide}


@router.get("/me/cross/mentions")
def mentions(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    P._need(db, u, None, P.INBOX); N.need(db, u, "crossMentions"); links = P.live(db, u, skip=tuple(s for s in X.NAMES if s not in X.MENTIONS), posts=0)
    got, bad = P.ask_all(db, u.id, links, lambda l, tok: X.mentions(l["svc"], l["cfg"], tok, l["to"]))
    return {"items": sorted(({**x, "app": l["svc"], "appName": X.NAMES[l["svc"]], **({"account": l["name"]} if l["acc"] else {})} for l, o in got for x in o), key=lambda x: -x["at"])[:100], "notRead": [{**b, "appName": X.NAMES[b["app"]]} for b in bad],
            "apps": [X.NAMES[l["svc"]] for l in links], "note": "Only posts that name or tag your linked account, as those apps hand them out. Nothing else is searched, and nothing is kept here."}


WAITS = {"crossAccounts": {}, "crossHide": {"facebook": "pages_manage_engagement", "instagram": "instagram_manage_comments", "threads": "threads_manage_replies", "youtube": "youtube.force-ssl"},
         "crossNumbers": {**X.MORE["crossNumbers"], "youtube": "youtube.readonly"}, "crossRivals": {**X.MORE["crossRivals"], "youtube": "youtube.readonly"},
         "crossMentions": {"facebook": "pages_read_user_content", "instagram": "instagram_manage_comments", **X.MORE["crossMentions"]}}

@router.get("/admin/cross/more")
def waits(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """What each part still waits for, app by app: the keys, then the right that the app's own review has to give."""
    from .config_resolver import resolve
    f = resolve(db, None)["features"]
    return {"parts": [{"key": k, "on": f.get(k) is True, "apps": [{"id": s, "name": X.NAMES[s], "keys": P._open(db, s), "on": f.get(P.KEY[s]) is True, "right": w} for s, w in WAITS[k].items()]} for k in PARTS],
            "say": "Keys: Other apps, above. Rights: ask for each one in the app's own developer page; until its review says yes, only people who work on our app there can use it. None of this was tried with real accounts yet."}
