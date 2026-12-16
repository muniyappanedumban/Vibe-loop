"""A Hood with a sponsor (features.hoodSponsor, OFF; "Community sponsorship" of the plan of 25 Nov). A checked business asks, the Hood's owner says yes,
a person on the team says yes, and the Hood's page then says "Sponsored by …" until the last day. Nothing is paid or promised here.

  GET    /towns/{tid}/sponsor                 {sponsor, asks, owner}: asks only for the Hood's owner
  POST   /towns/{tid}/sponsor/{aid} {accept, at}  the Hood's owner; DELETE ends a running one at once
  GET/POST/DELETE /business/hood-sponsor/{tid} {words, url?, days}    the business's own ask
  GET /admin/hood-sponsors   POST /admin/hood-sponsors/{tid}/{aid} {yes, reason, at}
`at` names the ask that was looked at: taken back and sent again with other words = 409, nobody says yes to words they did not see.

KV hoodsponsor/<tid>:<advertiser id> = {owner, words, url, days, state: asked|accepted|live|no|ended|back, why, at, until, closed}; goes with the business's owner.
Shown only to a known adult who may be shown ads, while ads run at all, the business is still checked and its owner is here."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("hoodSponsor", False); META.setdefault("hoodSponsor", ("hush", "vibeloop8", "normal", []))
NS, DAY = "hoodsponsor", 86_400_000
router = APIRouter(tags=["hoods"]); STAFF = perm("marketing")

def _town(db: Session, tid: str, u: M.User) -> M.Town:
    from .realtime import feature
    from .routes_chat import get_town
    if not feature(db, u, "hoodSponsor"): raise HTTPException(404, "Not available")
    return get_town(db, tid[:40], u)[0]

def _rows(db: Session, tid: str | None = None) -> list[M.KV]:
    q = select(M.KV).where(M.KV.ns == NS)
    if tid: q = q.where(M.KV.key.startswith(tid + ":", autoescape=True))
    return list(db.scalars(q.order_by(M.KV.key)))

def _live(v: dict) -> bool: return v.get("state") == "live" and (v.get("until") or 0) > M.now_ms()
def _state(v: dict) -> str: return "ended" if v.get("state") == "live" and not _live(v) else v.get("state", "no")
def _adv(db: Session, r: M.KV) -> A.Advertiser | None: return db.get(A.Advertiser, r.key.split(":", 1)[1])
def _set(r: M.KV, **kw): r.value = {**r.value, **kw}
def _same(r: M.KV, at: int):
    if r.value.get("at") != at: raise HTTPException(409, "It changed. Look at it again")

def _ads_for(db: Session, u: M.User) -> bool:
    """A sponsor's line is advertising: the same questions as for an ad in Hush (routes_ads slot, campaign_for_slot)."""
    from .adult import is_known_adult
    from .first_release import no_ads
    from .reach_stop import stopped
    from .realtime import feature
    return not no_ads() and not stopped(db) and feature(db, u, "ads") and is_known_adult(u)

def _good(db: Session, a: A.Advertiser | None) -> bool:
    """The business is checked, not stopped, and its owner is still here."""
    from .leaving import gone_for
    return bool(a and a.status == "verified" and not gone_for(None, db.get(M.User, a.owner_id)))

def _tell(db: Session, uid: str, title: str, body: str, tid: str): db.add(M.Notice(user_id=uid, kind="account", title=title[:200], body=body[:300], route="TownRoom", params={"id": tid}))

@router.get("/towns/{tid}/sponsor")
def page(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import Away
    t = _town(db, tid, u); rows = [(r, _adv(db, r)) for r in _rows(db, t.id)]; away = Away(db, u.id); away.load([a.owner_id for _, a in rows if a])
    s = next(((r, a) for r, a in rows if _live(r.value) and _good(db, a) and a.owner_id not in away), None) if _ads_for(db, u) else None; own = t.owner_id == u.id
    return {"sponsor": {"name": s[1].business_name, "words": s[0].value["words"], "url": s[0].value.get("url"), "until": s[0].value["until"]} if s else None, "owner": own, "running": own and any(_live(r.value) for r, _ in rows),      # the owner can end one that is not shown to them
            "asks": [{"id": a.id, "at": r.value["at"], "name": a.business_name, "words": r.value["words"], "url": r.value.get("url"), "days": r.value["days"], "state": r.value["state"]}
                     for r, a in rows if _good(db, a) and a.owner_id not in away and r.value.get("state") in ("asked", "accepted")] if own else []}

class AnswerIn(BaseModel): accept: bool; at: int

def _row(db: Session, tid: str, aid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"{tid}:{aid[:40]}"), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "Not found")
    return r

@router.post("/towns/{tid}/sponsor/{aid}")
def answer(tid: str, aid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u)
    if t.owner_id != u.id: raise HTTPException(403, "Only the Hood's owner can answer")
    r = _row(db, t.id, aid); a = _adv(db, r)
    if r.value.get("state") != "asked" or not _good(db, a): raise HTTPException(409, "This ask is not open any more")
    _same(r, b.at); _set(r, state="accepted" if b.accept else "no", why="" if b.accept else "The Hood's owner said no", closed=None if b.accept else M.now_ms())
    _tell(db, a.owner_id, f"{t.name}: " + ("the owner said yes" if b.accept else "the owner said no"), "Our team looks at it now." if b.accept else "You can ask another Hood.", t.id)
    audit(db, u.handle, "hood.sponsor.answer", f"{t.id} {a.id} {b.accept}"); db.commit(); return page(tid, u, db)

@router.delete("/towns/{tid}/sponsor/{aid}")
def stop(tid: str, aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u)
    if t.owner_id != u.id: raise HTTPException(403, "Only the Hood's owner can end it")
    # the owner ends whichever runs now; "now" needs no id
    r = next((r for r in _rows(db, t.id) if _live(r.value)), None) if aid == "now" else _row(db, t.id, aid)
    if not r or _state(r.value) not in ("accepted", "live"): raise HTTPException(404, "Not found")
    _set(r, state="ended", why="The Hood's owner ended it", closed=M.now_ms()); _tell(db, r.value["owner"], f"{t.name}: the sponsorship has ended", "The Hood's owner ended it.", t.id)
    audit(db, u.handle, "hood.sponsor.stop", r.key); db.commit(); return page(tid, u, db)


# ---------------------------------------------------------------- the business
class AskIn(BaseModel): words: str = Field(min_length=3, max_length=120); url: str | None = Field(default=None, max_length=300, pattern=r"^https://[^\s]+$"); days: int = Field(ge=1, le=3650)

def _biz(db: Session, u: M.User) -> A.Advertiser:
    from .routes_advertisers import my_adv
    return my_adv(db, u)

def _most(db: Session) -> int:
    from .user_app import limit
    return limit(db, "limits.hoodSponsorDays", 90, 1, 3650)

def _again(db: Session, v: dict | None) -> int | None:
    """When this Hood may be asked again after a no, an early end or an ask taken back; None = now."""
    from .user_app import limit
    at = (v or {}).get("closed")
    return t if at and (t := at + limit(db, "limits.hoodSponsorWaitDays", 30, 0, 365) * DAY) > M.now_ms() else None

@router.get("/business/hood-sponsor/{tid}")
def mine(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u); a = _biz(db, u); r = db.get(M.KV, (NS, f"{t.id}:{a.id}")); v = r.value if r else None
    return {"may": a.status == "verified" and t.owner_id != a.owner_id, "maxDays": _most(db), "again": _again(db, v), "mine": {**{k: v.get(k) for k in ("words", "url", "days", "until", "why")}, "state": _state(v)} if v and v.get("state") != "back" else None}

@router.post("/business/hood-sponsor/{tid}")
def ask(tid: str, b: AskIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .adult import need_adult
    from .v2common import blocked_between
    need_adult(u, "Sponsoring is for people aged 18 and over"); t = _town(db, tid, u); a = _biz(db, u); most = _most(db)
    if a.status != "verified": raise HTTPException(403, "Your business needs verification first")
    if t.owner_id == a.owner_id: raise HTTPException(400, "This is your own Hood")
    if blocked_between(db, a.owner_id, t.owner_id): raise HTTPException(404, "Town not found")
    if b.days > most: raise HTTPException(400, f"At most {most} days")
    from .safety_rules import check
    check(db, u, "glow", b.words.strip(), [], "post")
    r = kv_lock(db, NS, f"{t.id}:{a.id}", {})
    if r.value and _state(r.value) in ("asked", "accepted", "live"): raise HTTPException(409, "You already asked this Hood")
    if _again(db, r.value): raise HTTPException(409, "You asked this Hood not long ago. Please wait a while")
    r.value = {"owner": a.owner_id, "words": b.words.strip(), "url": b.url, "days": b.days, "state": "asked", "why": "", "at": M.now_ms(), "until": None}
    _tell(db, t.owner_id, f"{a.business_name} wants to sponsor {t.name}", "Open the Hood to say yes or no.", t.id)
    audit(db, u.handle, "hood.sponsor.ask", r.key); db.commit(); return mine(tid, u, db)

@router.delete("/business/hood-sponsor/{tid}")
def take_back(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u); a = _biz(db, u); r = _row(db, t.id, a.id)
    if _state(r.value) not in ("asked", "accepted", "live"): raise HTTPException(409, "There is nothing to take back")
    _set(r, state="back", words="", url=None, why="", until=None, closed=M.now_ms()); audit(db, u.handle, "hood.sponsor.take_back", r.key); db.commit(); return mine(tid, u, db)


# ---------------------------------------------------------------- staff
class StaffIn(BaseModel): yes: bool; at: int; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/hood-sponsors")
def staff_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    out = []
    for r in _rows(db):
        if _state(r.value) not in ("asked", "accepted", "live"): continue
        t, adv = db.get(M.Town, r.key.split(":", 1)[0]), _adv(db, r)
        if t and adv: out.append({"town": t.id, "hood": t.name, "id": adv.id, "name": adv.business_name, **{k: r.value.get(k) for k in ("words", "url", "days", "at", "until")}, "state": r.value["state"]})
    return {"items": sorted(out, key=lambda x: (x["state"] != "accepted", x["at"]))}

@router.post("/admin/hood-sponsors/{tid}/{aid}")
def decide(tid: str, aid: str, b: StaffIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Yes: only after the Hood's owner said yes, and one sponsor at a time. No: also ends a running one."""
    t = db.get(M.Town, tid[:40], with_for_update=True)
    if not t: raise HTTPException(404, "Not found")
    r = _row(db, t.id, aid); adv = _adv(db, r); s = _state(r.value)
    if a.id in (t.owner_id, r.value.get("owner")): raise HTTPException(403, "Somebody else on the team has to decide this one")
    _same(r, b.at)
    if b.yes:
        if s != "accepted" or not _good(db, adv): raise HTTPException(409, "It can't start: the Hood's owner has to say yes first and the business has to be checked")
        if any(_live(x.value) for x in _rows(db, t.id)): raise HTTPException(409, "This Hood has a sponsor now. Wait until it ends")
        _set(r, state="live", why="", until=M.now_ms() + int(r.value["days"]) * DAY)
    else:
        if s not in ("asked", "accepted", "live"): raise HTTPException(409, "This ask is not open any more")
        _set(r, state="ended" if s == "live" else "no", why=b.reason.strip(), closed=M.now_ms())
    for uid in (t.owner_id, r.value["owner"]): _tell(db, uid, f"{t.name}: the sponsorship " + ("starts now" if b.yes else "is stopped" if s == "live" else "was not approved"), "" if b.yes else b.reason.strip(), t.id)
    audit(db, a.handle, "hood.sponsor.staff", f"{r.key} {'yes' if b.yes else 'no'} {b.reason.strip()[:120]}"); db.commit(); return staff_list(a, db)
