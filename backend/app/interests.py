"""FSI-2 (vlq #185) · Interest catalogue + per-module user interests (owner spec §1, §12).

Replaces the hardcoded onboarding list. Admins manage the catalogue without an app update; Hush and Glow keep separate
interest lists per person (spec §5: no cross-exposure).

Catalogue (interest_catalog): id (slug) · module glow | hush | both · parent (one level: category → subcategory) ·
names {en, ta, hi, …} · icon · order · active · onboarding default · states (location-specific; empty = everywhere) ·
merged_into (a merged interest's people move to the target).
User interests (user_interests): (user, module, interest) · level primary | secondary · until (temporary; null = permanent).

  GET    /interests/catalog?module&lang&state        active tree, names in `lang` (falls back to English)
  GET    /me/interests?module=glow|hush              {interests (names, for older clients), items, catalog, settings}
  PUT    /me/interests  {module?, interests: [name | {id, level?, days?}]}   replace the list (≤ maxPerUser)
  DELETE /me/interests?module                        reset
  GET/POST /admin/interests, PUT /admin/interests/{id}, POST /admin/interests/{id}/merge {into}   config perm, audited
  GET/PUT /admin/interests/settings {minOnboarding, maxPerUser}

Activity-based interests are not stored: ranking derives them from reactions, views and searches at request time
(ranking.user_context), and the person's "activity" personalization switch turns that off. Glow choices are mirrored to
the user's `social.interests` that ads targeting and older code read; Hush interests never are (Hush has no ads)."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, delete
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

router = APIRouter()
ADMIN = perm("config")
SEED = ["Food", "Travel", "Comedy", "Music", "Art", "Finance", "Tech", "Sports", "Fitness", "Fashion", "Gaming", "Movies", "Books", "Education", "Nature", "Life"]
SETTINGS = {"minOnboarding": 0, "maxPerUser": 10}
LANGS = ("en", "ta", "hi", "te", "ml", "kn", "bn", "mr", "gu", "pa", "or", "as", "ur")
DAY = 86_400_000


def for_ads(u: M.User) -> set[str]:
    """What ads may match, in small letters: only interests of the list in the code. One that staff added (it could be an illness, a religion, a caste, a party) never aims an ad at anybody."""
    return {str(x).lower() for x in ((u.social or {}).get("interests") or [])} & {x.lower() for x in SEED}


class Interest(Base):
    __tablename__ = "interest_catalog"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    module: Mapped[str] = mapped_column(String(5), default="both"); parent: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    names: Mapped[dict] = mapped_column(JSON, default=dict); icon: Mapped[str] = mapped_column(String(30), default="")
    order: Mapped[int] = mapped_column(Integer, default=0); active: Mapped[bool] = mapped_column(Boolean, default=True)
    default: Mapped[bool] = mapped_column(Boolean, default=False); states: Mapped[list] = mapped_column(JSON, default=list)
    merged_into: Mapped[str | None] = mapped_column(String(40), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(120), default=""); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class UserInterest(Base):
    __tablename__ = "user_interests"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True); module: Mapped[str] = mapped_column(String(5), primary_key=True)
    interest_id: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)   # the migration made this index ("who picked X" in admin merge)
    level: Mapped[str] = mapped_column(String(9), default="primary"); until: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def slug(s: str) -> str: return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]

def ensure(db: Session):
    """Seed the old hardcoded list once, so nothing a person already picked disappears."""
    if db.scalar(select(Interest.id).limit(1)): return
    db.add_all(Interest(id=slug(n), names={"en": n}, order=i, default=True) for i, n in enumerate(SEED)); db.flush()

def settings(db: Session) -> dict:
    r = db.get(M.KV, ("interests", "settings")); return {**SETTINGS, **((r.value if r else None) or {})}

def name(i: Interest, lang: str = "en") -> str: return (i.names or {}).get(lang) or (i.names or {}).get("en") or i.id

def catalog(db: Session, module: str, lang: str = "en", state: str | None = None) -> list[dict]:
    ensure(db)
    rows = db.scalars(select(Interest).where(Interest.active.is_(True), Interest.merged_into.is_(None), Interest.module.in_((module, "both")))
                      .order_by(Interest.order, Interest.id)).all()
    ok = [i for i in rows if not i.states or (state and state.upper() in {s.upper() for s in i.states})]
    tops = [i for i in ok if not i.parent]; ids = {i.id for i in tops}
    return [{"id": t.id, "name": name(t, lang), "icon": t.icon or None, "default": t.default,
             "children": [{"id": c.id, "name": name(c, lang), "icon": c.icon or None} for c in ok if c.parent == t.id]} for t in tops] + \
           [{"id": c.id, "name": name(c, lang), "icon": c.icon or None, "default": c.default, "children": []} for c in ok if c.parent and c.parent not in ids]

def _adopt(db: Session, u: M.User):
    """Older Glow picks live in users.social.interests; turn them into rows the first time (the migration does this in bulk)."""
    old = [str(x).lower() for x in ((u.social or {}).get("interests") or [])]
    if not old or db.scalar(select(UserInterest.interest_id).where(UserInterest.user_id == u.id, UserInterest.module == "glow").limit(1)): return
    ensure(db); ids = set(db.scalars(select(Interest.id).where(Interest.id.in_(old))))
    db.add_all(UserInterest(user_id=u.id, module="glow", interest_id=i) for i in dict.fromkeys(old) if i in ids); db.flush()

def mine(db: Session, u: M.User, module: str) -> list[tuple[UserInterest, Interest]]:
    if module == "glow": _adopt(db, u)
    now = M.now_ms()
    return db.execute(select(UserInterest, Interest).join(Interest, Interest.id == UserInterest.interest_id).where(
        UserInterest.user_id == u.id, UserInterest.module == module, Interest.active.is_(True),
        (UserInterest.until.is_(None)) | (UserInterest.until > now)).order_by(UserInterest.level, UserInterest.at)).all()

def chosen_names(db: Session, u: M.User, module: str) -> set[str]:
    """Lower-case English names, the form ranking compares with post.interest."""
    return {name(i).lower() for _, i in mine(db, u, module)}

def _mirror(db: Session, u: M.User):
    names = [name(i) for _, i in mine(db, u, "glow")]
    u.social = {**(u.social or {}), "interests": names}

def _out(db: Session, u: M.User, module: str, lang: str = "en") -> dict:
    rows = mine(db, u, module)
    return {"module": module, "interests": [name(i) for _, i in rows],
            "items": [{"id": i.id, "name": name(i, lang), "level": x.level, "until": x.until} for x, i in rows],
            "catalog": catalog(db, module, lang, (u.state or None)), "settings": settings(db)}


@router.get("/interests/catalog")
def get_catalog(module: Literal["glow", "hush"] = "glow", lang: str = Query("en", max_length=5), state: str | None = Query(None, max_length=4),
                db: Session = Depends(get_db)):
    out = catalog(db, module, lang, state); db.commit(); return {"module": module, "items": out}

@router.get("/me/interests")
def get_mine(module: Literal["glow", "hush"] = "glow", lang: str = Query("en", max_length=5), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    out = _out(db, u, module, lang); db.commit(); return out

class Pick(BaseModel):
    id: str = Field(max_length=40); level: Literal["primary", "secondary"] = "primary"; days: int | None = Field(default=None, ge=1, le=365)
class MineIn(BaseModel):
    module: Literal["glow", "hush"] = "glow"; interests: list[str | Pick] = Field(max_length=50)

@router.put("/me/interests")
def put_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)   # writes u.social (mirror): take the row first, as every profile/social writer does
    ensure(db); s = settings(db)
    if len(b.interests) > s["maxPerUser"]: raise HTTPException(400, f"Pick at most {s['maxPerUser']}")
    allowed = {x["id"] for t in catalog(db, b.module, "en", u.state or None) for x in [t, *t["children"]]}
    by_name = {}
    for i in db.scalars(select(Interest).where(Interest.id.in_(allowed))):
        for n in (i.names or {}).values(): by_name[n.lower()] = i.id
    picks: dict[str, Pick] = {}
    for x in b.interests:
        if isinstance(x, str) and not 0 < len(x) <= 40: raise HTTPException(400, "Use an interest of 1-40 characters")  # Pick() here would be a 500
        p = Pick(id=x) if isinstance(x, str) else x
        iid = p.id if p.id in allowed else by_name.get(p.id.lower())
        if not iid: raise HTTPException(400, f"Unknown interest: {p.id}")
        picks[iid] = p
    db.execute(delete(UserInterest).where(UserInterest.user_id == u.id, UserInterest.module == b.module))
    now = M.now_ms()
    db.add_all(UserInterest(user_id=u.id, module=b.module, interest_id=iid, level=p.level, until=now + p.days * DAY if p.days else None, at=now + n)
               for n, (iid, p) in enumerate(picks.items()))  # at keeps the order they were picked in
    db.flush()
    if b.module == "glow": _mirror(db, u)
    db.commit(); return _out(db, u, b.module)

@router.delete("/me/interests")
def reset_mine(module: Literal["glow", "hush"] = Query(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    n = db.execute(delete(UserInterest).where(UserInterest.user_id == u.id, UserInterest.module == module)).rowcount
    if module == "glow": u.social = {**(u.social or {}), "interests": []}
    db.commit(); return {"deleted": n}


# ---------------- admin ----------------
class InterestIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,38}[a-z0-9]$")
    module: Literal["glow", "hush", "both"] = "both"; parent: str | None = Field(default=None, max_length=40)
    names: dict[str, str] = Field(min_length=1); icon: str = Field(default="", max_length=30, pattern=r"^[a-z0-9_-]*$")
    order: int = Field(default=0, ge=-1000, le=1000); active: bool = True; default: bool = False
    states: list[str] = Field(default_factory=list, max_length=40)

def aj(i: Interest, users: int | None = None) -> dict:
    d = {"id": i.id, "module": i.module, "parent": i.parent, "names": i.names, "icon": i.icon, "order": i.order, "active": i.active,
         "default": i.default, "states": i.states or [], "mergedInto": i.merged_into, "updatedBy": i.updated_by or None, "updatedAt": i.updated_at}
    if users is not None: d["users"] = users
    return d

def _check(db: Session, b: InterestIn, self_id: str | None):
    if "en" not in b.names or not b.names["en"].strip(): raise HTTPException(400, "An English name is required")
    if any(k not in LANGS or not v.strip() or len(v) > 60 for k, v in b.names.items()): raise HTTPException(400, f"names: {{lang: name ≤ 60}} for {', '.join(LANGS)}")
    if b.parent:
        p = db.get(Interest, b.parent)
        if not p or p.parent: raise HTTPException(400, "Parent must be an existing top-level category")
        if b.parent == self_id: raise HTTPException(400, "An interest can't be its own parent")
        if self_id and db.scalar(select(Interest.id).where(Interest.parent == self_id).limit(1)): raise HTTPException(400, "This category has subcategories; it can't become one")

def _apply(i: Interest, b: InterestIn, a: M.User):
    i.module, i.parent, i.names, i.icon, i.order, i.active, i.default = b.module, b.parent, {k: v.strip() for k, v in b.names.items()}, b.icon, b.order, b.active, b.default
    i.states = sorted({s.upper() for s in b.states}); i.updated_by, i.updated_at = a.handle, M.now_ms()

@router.get("/admin/interests")
def admin_list(a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    from sqlalchemy import func
    ensure(db)
    counts = dict(db.execute(select(UserInterest.interest_id, func.count()).group_by(UserInterest.interest_id)).all())
    out = [aj(i, counts.get(i.id, 0)) for i in db.scalars(select(Interest).order_by(Interest.order, Interest.id))]
    db.commit(); return {"items": out, "settings": settings(db), "langs": list(LANGS)}

@router.post("/admin/interests")
def admin_create(b: InterestIn, a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    ensure(db); _check(db, b, None)
    iid = b.id or slug(b.names["en"])
    if not iid or db.get(Interest, iid): raise HTTPException(409, "That id is taken")
    i = Interest(id=iid); _apply(i, b, a); db.add(i)
    audit(db, a.handle, "interest.create", f"{iid} {b.names.get('en')}"); db.commit(); return aj(i)

@router.put("/admin/interests/settings")
def admin_settings(b: dict, a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k not in SETTINGS or isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 30: raise HTTPException(400, "minOnboarding / maxPerUser: 0–30")
        s[k] = v
    if s["minOnboarding"] > s["maxPerUser"]: raise HTTPException(400, "minOnboarding can't exceed maxPerUser")
    db.merge(M.KV(ns="interests", key="settings", value=s)); audit(db, a.handle, "interest.settings", str(b)[:200]); db.commit(); return s

@router.put("/admin/interests/{iid}")
def admin_edit(iid: str, b: InterestIn, a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    i = db.get(Interest, iid)
    if not i: raise HTTPException(404, "Interest not found")
    _check(db, b, iid); _apply(i, b, a)
    audit(db, a.handle, "interest.edit", f"{iid} active={b.active}"); db.commit(); return aj(i)

class MergeIn(BaseModel): into: str = Field(max_length=40)

@router.post("/admin/interests/{iid}/merge")
def admin_merge(iid: str, b: MergeIn, a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    src, dst = db.get(Interest, iid), db.get(Interest, b.into)
    if not src or not dst or src.id == dst.id: raise HTTPException(400, "Pick two different existing interests")
    if dst.merged_into or not dst.active: raise HTTPException(400, "Merge into an active interest")
    if db.scalar(select(Interest.id).where(Interest.parent == iid).limit(1)): raise HTTPException(400, "Move or merge its subcategories first")
    # people who had both keep one row (the target); the others move over
    for x in db.scalars(select(UserInterest).where(UserInterest.interest_id == iid)).all():
        if db.get(UserInterest, (x.user_id, x.module, dst.id)): db.delete(x)
        else: x.interest_id = dst.id
    src.merged_into, src.active, src.updated_by, src.updated_at = dst.id, False, a.handle, M.now_ms()
    db.flush()
    for uid in {r for r in db.scalars(select(UserInterest.user_id).where(UserInterest.interest_id == dst.id, UserInterest.module == "glow"))}:
        if (u := db.get(M.User, uid)):
            from .private_account import fresh; fresh(db, u)   # u.social is one JSON written whole: take the row first
            _mirror(db, u)
    audit(db, a.handle, "interest.merge", f"{iid} -> {dst.id}"); db.commit(); return aj(src)
