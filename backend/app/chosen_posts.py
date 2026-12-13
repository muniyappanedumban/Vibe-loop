"""A Drop or Flick for chosen people (owner, 13 Dec; .coord/PRIVATE_SHARE_13DEC.md). Post.audience "chosen" + KV ("chosenPost", <post id>) = {"mode", "ids"}:
  only    the people picked, nobody else        except   everybody who could see it otherwise, without the people picked
Never public: every list, page, boost, duet, repost, website or search that asks for "public" leaves it out, its files open by viewer links only (media_scope), and can_see()
asks may_see() here each time, so taking somebody off the list closes the post and its files to them at once. Blocks, private accounts, schedules and leaving still count.
Nobody but the author learns who was picked or how many; nobody is told they were left out.
  POST /me/chosen/number {phone}       somebody who lets people find them by number (contact_match); no account and "not findable" answer the same; the number is kept nowhere
  GET/PUT /posts/{pid}/chosen          the author's own list           GET/PUT /me/share-groups      saved groups of people (the author's only)
Switches (OFF): features.chosenPosts (Drops), features.chosenFlicks (videos), features.chosenPickNumber (picking by phone number, with contactMatch). Switched off: nothing new is
shared this way; what exists stays with the people it was chosen for, never wider. How many: limits.chosenPeopleMax."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, and_, cast, exists, literal, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

for _k, _need in (("chosenPosts", []), ("chosenFlicks", []), ("chosenPickNumber", ["contactMatch"])): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop6", "privacy", _need)
NS, GROUPS, AUD = "chosenPost", "shareGroups", "chosen"
router = APIRouter()
WHO = "Somebody you picked can't be added. Take them out and try again"      # the same words for a block, an age rule and no such account

class ChosenIn(BaseModel): mode: str = Field(default="only", pattern="^(only|except)$"); ids: list[str] = Field(min_length=1, max_length=500)
class NumberIn(BaseModel): phone: str = Field(min_length=8, max_length=30)
class GroupIn(BaseModel): name: str = Field(min_length=1, max_length=40); ids: list[str] = Field(min_length=1, max_length=500)
class GroupsIn(BaseModel): items: list[GroupIn] = Field(max_length=20)

def open_for(db: Session, u: M.User, video: bool) -> bool:
    from .realtime import feature
    return (feature(db, u, "chosenFlicks") if video else feature(db, u, "chosenPosts")) is True

def _most(db: Session, u: M.User) -> int:
    from .user_app import setting
    v = setting(db, "limits.chosenPeopleMax", u); return 200 if v is None else int(v)

def picked(db: Session, u: M.User, ids: list[str], strict: bool = True) -> list[str]:
    """People who exist, aren't blocked either way and whom the age rule lets meet the author. strict: one who isn't is refused in words that don't say why; else left out."""
    from .adult import may_meet
    from .leaving import gone_for
    ids = list(dict.fromkeys(i for i in ids if i and i != u.id)); rows = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    ok = [i for i in ids if (x := rows.get(i)) and not gone_for(u, x) and not _blocked(db, u.id, i) and may_meet(db, u, x)]
    if strict and len(ok) < len(ids): raise HTTPException(400, WHO)
    return ok

def _blocked(db, a, b) -> bool:
    from .v2common import blocked_between
    return blocked_between(db, a, b)

def check(db: Session, u: M.User, c: ChosenIn | None, video: bool) -> dict:
    if not open_for(db, u, video): raise HTTPException(403, "Sharing with chosen people isn't available")
    if not c: raise HTTPException(400, "Pick at least one person")
    ids = picked(db, u, c.ids, c.mode == "only")
    if c.mode == "except":      # leaving out somebody who is blocked or can't meet you anyway is fine: they stay left out, also if that changes
        known = set(db.scalars(select(M.User.id).where(M.User.id.in_(c.ids)))); ids = [i for i in dict.fromkeys(c.ids) if i in known and i != u.id]
    if not ids: raise HTTPException(400, "Pick at least one person")
    if len(ids) > (mx := _most(db, u)): raise HTTPException(400, f"Up to {mx} people")
    return {"mode": c.mode, "ids": ids}

def remember(db: Session, p: M.Post, v: dict | None):
    r = db.get(M.KV, (NS, p.id))
    if p.audience == AUD and v:
        if r: r.value = v
        else: db.add(M.KV(ns=NS, key=p.id, value=v))
    elif p.audience != AUD and r and not (p.audience == "quiet" and _answered(db, p)): db.delete(r)      # "Only me" keeps the list while others' words are there, so stays_closed() still knows where they come from

def _answered(db: Session, p: M.Post) -> bool:
    return any(db.scalar(select(X.id).where(X.post_id == p.id, X.by != p.author_id).limit(1)) for X in (M.Comment, M.Echo))

def stays_closed(db: Session, p: M.Post, to: str | None):
    """The chosen wrote for the author alone: once somebody has, the post never opens to others (it would show their words and that they were chosen). Also not by way of "Only me"."""
    if to in (None, AUD, "quiet") or not (p.audience == AUD or (p.audience == "quiet" and db.get(M.KV, (NS, p.id)))): return
    if _answered(db, p): raise HTTPException(409, "People you chose have answered here. Post it again to share it with others")

def may_see(db: Session, p: M.Post, me: M.User) -> bool:
    """No list: nobody (a post whose list was lost never opens)."""
    if p.author_id == me.id: return True
    r = db.get(M.KV, (NS, p.id)); v = r.value if r and isinstance(r.value, dict) else {}; ids = v.get("ids")
    if not isinstance(ids, list) or v.get("mode") not in ("only", "except"): return False
    return ((me.id in ids) == (v["mode"] == "only")) and not _blocked(db, p.author_id, me.id)

def sql(me_id: str):
    """For a list's LIMIT: posts chosen for others don't use up its room. can_see() still decides."""
    v = cast(M.KV.value, JSONB); inside = v["ids"].contains(cast(literal(f'["{me_id}"]', String), JSONB))
    return or_(M.Post.audience != AUD, M.Post.author_id == me_id,
               exists().where(M.KV.ns == NS, M.KV.key == M.Post.id, or_(and_(v["mode"].astext == "only", inside), and_(v["mode"].astext == "except", ~inside))).correlate(M.Post))

def tell(db: Session, p: M.Post, by: M.User, ids: list[str] | None = None):
    """Those of the chosen who know the author (friends, or they follow) hear of it when it is up: picking strangers sends them nothing. "except" tells nobody."""
    if p.audience != AUD or p.hidden or p.publish_at is not None: return
    r = db.get(M.KV, (NS, p.id)); v = r.value if r else {}
    if v.get("mode") != "only": return
    from .routes_feed import can_see
    from .social_notify import activity
    from .v2common import are_friends
    for x in db.scalars(select(M.User).where(M.User.id.in_(ids if ids is not None else v["ids"]))):
        if can_see(db, p, x) and (db.get(M.Edge, (x.id, "follow", by.id)) or are_friends(db, x.id, by.id)): activity(db, x.id, by, "shared", "shared a Drop with you", "PostDetail", {"id": p.id}, "")

def forget_person(db: Session, uid: str):
    """Erasure: taken off everybody's lists and groups."""
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, cast(M.KV.value, JSONB)["ids"].contains(cast(literal(f'["{uid}"]', String), JSONB)))): r.value = {**r.value, "ids": [i for i in r.value["ids"] if i != uid]}
    for r in db.scalars(select(M.KV).where(M.KV.ns == GROUPS, cast(M.KV.value, String).contains(f'"{uid}"', autoescape=True))):
        r.value = {"items": [g for x in r.value.get("items", []) if (g := {**x, "ids": [i for i in x["ids"] if i != uid]})["ids"]]}

def _people(db: Session, u: M.User, ids: list[str]) -> list[dict]:
    """Somebody who is leaving, erased or suspended isn't named, also not to the author who picked them."""
    from .leaving import gone_for
    from .v2common import user_json
    rows = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}; return [user_json(rows[i]) for i in ids if i in rows and not gone_for(u, rows[i])]

def _mine(db: Session, u: M.User, pid: str, lock: bool = False) -> M.Post:
    p = db.get(M.Post, pid[:40], **({"with_for_update": {"key_share": True}, "populate_existing": True} if lock else {}))
    if not p or p.hidden or p.author_id != u.id or p.audience != AUD: raise HTTPException(404, "Post not found")
    return p

@router.get("/posts/{pid}/chosen")
def get_list(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, u, pid); r = db.get(M.KV, (NS, p.id)); v = r.value if r else {"mode": "only", "ids": []}
    return {"mode": v["mode"], "people": _people(db, u, v["ids"])}

@router.put("/posts/{pid}/chosen")
def put_list(pid: str, b: ChosenIn, u: M.User = Depends(write_limit("chosen")), db: Session = Depends(get_db)):
    """Works while the switch is off too, but then only to take people off a list ("only"), never to add."""
    from .leaving import gone_for
    p = _mine(db, u, pid, lock=True); r = db.get(M.KV, (NS, p.id), populate_existing=True); was = r.value if r else {"mode": "only", "ids": []}
    if not open_for(db, u, p.kind == "motion" or p.media_kind == "video"):
        if b.mode != "only" or was["mode"] != "only" or not set(b.ids) <= set(was["ids"]): raise HTTPException(403, "Sharing with chosen people isn't available. You can still take people off")
        v = {"mode": "only", "ids": [i for i in was["ids"] if i in b.ids]}
    else:
        keep = [i for i in b.ids if b.mode == was["mode"] and i in was["ids"]]; new = [i for i in b.ids if i not in keep]      # somebody on it already is never a reason to refuse taking another off
        v = check(db, u, ChosenIn(mode=b.mode, ids=new), p.kind == "motion" or p.media_kind == "video") if new else {"mode": b.mode, "ids": []}
        away = [i for i in was["ids"] if i not in b.ids and gone_for(u, db.get(M.User, i))] if b.mode == was["mode"] == "except" else []      # left out, but not named to the author now: they stay left out should they come back
        v["ids"] = list(dict.fromkeys([*keep, *v["ids"], *away]))
        if len(v["ids"]) > max(_most(db, u), len(was["ids"])): raise HTTPException(400, f"Up to {_most(db, u)} people")
    remember(db, p, v); db.flush()
    tell(db, p, u, [i for i in v["ids"] if was["mode"] != v["mode"] or i not in was["ids"]]); db.commit(); return {"mode": v["mode"], "people": _people(db, u, v["ids"])}

def _any(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "chosenPosts") is True or feature(db, u, "chosenFlicks") is True

@router.post("/me/chosen/number")
def by_number(b: NumberIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not _any(db, u) or feature(db, u, "chosenPickNumber") is not True: raise HTTPException(404, "Not available")
    from .contact_match import found
    r = found(db, u, [b.phone], req, "chosen_number"); ok = set(picked(db, u, [x["id"] for x in r["items"]], strict=False)); return {"items": [x for x in r["items"] if x["id"] in ok]}

@router.get("/me/share-groups")
def groups(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _any(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (GROUPS, u.id)); return {"items": [{"name": g["name"], "people": _people(db, u, picked(db, u, g["ids"], strict=False))} for g in ((r.value if r else None) or {}).get("items", [])]}

@router.put("/me/share-groups")
def put_groups(b: GroupsIn, u: M.User = Depends(write_limit("chosen")), db: Session = Depends(get_db)):
    if not _any(db, u): raise HTTPException(404, "Not available")
    mx = _most(db, u); items = [{"name": " ".join(g.name.split()) or "Group", "ids": picked(db, u, g.ids)} for g in b.items]
    if any(len(g["ids"]) > mx for g in items): raise HTTPException(400, f"Up to {mx} people")
    from .kvutil import kv_put
    kv_put(db, GROUPS, u.id, {"items": items}); db.commit(); return groups(u, db)
