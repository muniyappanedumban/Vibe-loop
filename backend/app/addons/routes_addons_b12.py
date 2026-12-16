"""LoopVib add-ons, batch 12 (Glow) — public social; each switchable in User App Settings (addons.glow.*).

  Fit Check            post an outfit (a photo you uploaded + item list); others rate style / colour / vibe 1–5 (one rating each, changeable).
  Study Notes Exchange share notes (title, subject, text) with your followers; save; upvote; filter by subject.
  Pet Corner           pet profiles owned by users; follow a pet; like a pet; Pet of the Week = most likes in the last 7 days.
  Local Deals Board    share an area deal (shop, deal, expiry); upvote; expired deals disappear; reports auto-hide at a threshold.
  Daily Doodle Prompt  staff set the word of the day (else a pool rotates); one drawing per person per day; gallery with likes.
  Creator Milestones   cards at 100 / 1k / 10k followers, computed from follow edges; fans congratulate once with a note.
"""
from datetime import datetime, timezone
from ..activity import today_date as _today_date  # one India-day helper (DUP-backend-1)
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, Text, JSON, ForeignKey, UniqueConstraint, select, func
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db
from ..v2common import by_itself
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..kvutil import insert_once
from ..routes_addons import on, need, push, who, DAY
from ..leaving import blocked_between
from ..follow_only import personal_hidden, personal_sql

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
UID = lambda: ForeignKey("users.id", ondelete="CASCADE")  # noqa: E731
MEDIA = r"^/media/[\w.-]+$"

# =====================================================================
# Models
# =====================================================================
class B12Fit(Base):
    __tablename__ = "b12_fits"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("fit"))
    user_id: Mapped[str] = mapped_column(UID(), index=True); media_url: Mapped[str] = mapped_column(String(200))
    caption: Mapped[str] = mapped_column(String(200), default=""); items: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12FitRating(Base):
    __tablename__ = "b12_fit_ratings"
    __table_args__ = (UniqueConstraint("fit_id", "user_id", name="uq_b12_fit_rating_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("fr"))
    fit_id: Mapped[str] = mapped_column(ForeignKey("b12_fits.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    style: Mapped[int] = mapped_column(Integer); colour: Mapped[int] = mapped_column(Integer); vibe: Mapped[int] = mapped_column(Integer)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B12Note(Base):
    __tablename__ = "b12_notes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sn"))
    user_id: Mapped[str] = mapped_column(UID(), index=True); title: Mapped[str] = mapped_column(String(100))
    subject: Mapped[str] = mapped_column(String(40), index=True); text: Mapped[str] = mapped_column(Text)
    upvotes: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12NoteSave(Base):
    __tablename__ = "b12_note_saves"
    __table_args__ = (UniqueConstraint("note_id", "user_id", name="uq_b12_note_save_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ns"))
    note_id: Mapped[str] = mapped_column(ForeignKey("b12_notes.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B12Pet(Base):
    __tablename__ = "b12_pets"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pet"))
    owner_id: Mapped[str] = mapped_column(UID(), index=True); name: Mapped[str] = mapped_column(String(40))
    species: Mapped[str] = mapped_column(String(12)); bio: Mapped[str] = mapped_column(String(300), default="")
    media_url: Mapped[str | None] = mapped_column(String(200), nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12PetFollow(Base):
    __tablename__ = "b12_pet_follows"
    __table_args__ = (UniqueConstraint("pet_id", "user_id", name="uq_b12_pet_follow_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pf"))
    pet_id: Mapped[str] = mapped_column(ForeignKey("b12_pets.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B12PetLike(Base):
    __tablename__ = "b12_pet_likes"
    __table_args__ = (UniqueConstraint("pet_id", "user_id", name="uq_b12_pet_like_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pl"))
    pet_id: Mapped[str] = mapped_column(ForeignKey("b12_pets.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12Deal(Base):
    __tablename__ = "b12_deals"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("deal"))
    user_id: Mapped[str] = mapped_column(UID(), index=True); shop: Mapped[str] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(String(300)); area: Mapped[str] = mapped_column(String(60), index=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True); upvotes: Mapped[list] = mapped_column(JSON, default=list)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12DealReport(Base):
    __tablename__ = "b12_deal_reports"
    __table_args__ = (UniqueConstraint("deal_id", "user_id", name="uq_b12_deal_report_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("dr"))
    deal_id: Mapped[str] = mapped_column(ForeignKey("b12_deals.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    reason: Mapped[str] = mapped_column(String(20)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B12DoodleWord(Base):
    __tablename__ = "b12_doodle_words"
    day: Mapped[str] = mapped_column(String(10), primary_key=True); word: Mapped[str] = mapped_column(String(40))
    set_by: Mapped[str] = mapped_column(String(60), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B12Doodle(Base):
    __tablename__ = "b12_doodles"
    __table_args__ = (UniqueConstraint("day", "user_id", name="uq_b12_doodle_day_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("doo"))
    day: Mapped[str] = mapped_column(String(10), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    media_url: Mapped[str] = mapped_column(String(200)); caption: Mapped[str] = mapped_column(String(140), default="")
    likes: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12Milestone(Base):
    __tablename__ = "b12_milestones"
    __table_args__ = (UniqueConstraint("user_id", "threshold", name="uq_b12_milestone_user_threshold"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ms"))
    user_id: Mapped[str] = mapped_column(UID(), index=True); threshold: Mapped[int] = mapped_column(Integer)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B12Congrats(Base):
    __tablename__ = "b12_milestone_congrats"
    __table_args__ = (UniqueConstraint("milestone_id", "user_id", name="uq_b12_congrats_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cg"))
    milestone_id: Mapped[str] = mapped_column(ForeignKey("b12_milestones.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    note: Mapped[str] = mapped_column(String(140), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

# =====================================================================
# Shared helpers
# =====================================================================
def today() -> str: from ..activity import today as _t; return _t()      # one India-day helper for every daily key (DUP-backend-1, F-DAY)
def gone(x, name: str):
    if not x: raise HTTPException(404, f"{name} not found")
    return x
def blocked_ids(db: Session, uid: str) -> set[str]:
    """Everyone I blocked + everyone who blocked me — hidden both ways."""
    from ..leaving import Away     # away_ids() ∪ pending deletions == away_ids() (it holds them): asked about the people in hand, no platform-wide set
    return Away(db, uid)
def not_restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)
def follows(db: Session, me: str, target: str) -> bool:
    return db.get(M.Edge, (me, "follow", target)) is not None
def follower_count(db: Session, uid: str) -> int:
    return db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == uid)) or 0
def own_image(db: Session, url: str, u: M.User) -> str:
    """Only a photo you uploaded yourself, that isn't snap media or blocked by safety scans. Marks it public (Glow is public)."""
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the photo first")
    if mf.kind != "image": raise HTTPException(400, "Pick a photo, not a video or file")
    if mf.view_once: raise HTTPException(400, "Zap media can't be reused")
    if mf.scan_status == "blocked": raise HTTPException(400, "This photo can't be shared")
    from ..routes_media import mark_public
    mark_public(db, url, u); return url
def toggle(lst: list | None, uid: str) -> tuple[list, bool]:
    v = list(lst or [])
    if uid in v: v.remove(uid); return v, False
    v.append(uid); return v, True
def todays(db: Session, T, uid: str) -> int:
    return db.scalar(select(func.count()).select_from(T).where(T.user_id == uid, T.at >= now_ms() - DAY)) or 0

# =====================================================================
# Fit Check
# =====================================================================
F_FIT = "addons.glow.fitCheck"
class FitIn(BaseModel):
    mediaUrl: str = Field(pattern=MEDIA, max_length=200); caption: str = Field(default="", max_length=200)
    items: list[str] = Field(min_length=1, max_length=20)
class FitRate(BaseModel): style: int = Field(ge=1, le=5); colour: int = Field(ge=1, le=5); vibe: int = Field(ge=1, le=5)

def fit_json(db: Session, f: B12Fit, u: M.User) -> dict:
    rs = db.scalars(select(B12FitRating).where(B12FitRating.fit_id == f.id)).all()
    avg = lambda k: round(sum(getattr(r, k) for r in rs) / len(rs), 1) if rs else None  # noqa: E731
    mine = next((r for r in rs if r.user_id == u.id), None)
    return {"id": f.id, "mediaUrl": f.media_url, "caption": f.caption, "items": f.items or [], "at": f.at, "user": who(db, f.user_id),
            "mine": f.user_id == u.id, "ratings": len(rs), "averages": {"style": avg("style"), "colour": avg("colour"), "vibe": avg("vibe")},
            "myRating": {"style": mine.style, "colour": mine.colour, "vibe": mine.vibe} if mine else None}

def get_fit(db: Session, fid: str, u: M.User) -> B12Fit:
    f = gone(db.get(B12Fit, fid), "Fit Check")
    if personal_hidden(db, u.id, f.user_id): raise HTTPException(404, "Fit Check not found")
    return f

@router.get("/addons/b12/fits")
def fit_list(mine: bool = False, cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_FIT, "Fit Check"); bl = blocked_ids(db, u.id)
    q = select(B12Fit).order_by(B12Fit.at.desc())
    if mine: q = q.where(B12Fit.user_id == u.id)
    elif True: q = q.where(personal_sql(B12Fit.user_id, bl.uid))
    rows = db.scalars(q.offset(cursor).limit(20)).all()
    return {"items": [fit_json(db, f, u) for f in rows], "nextCursor": cursor + 20 if len(rows) == 20 else None}

@router.get("/addons/b12/fits/{fid}")
def fit_get(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_FIT, "Fit Check"); return fit_json(db, get_fit(db, fid, u), u)

@router.post("/addons/b12/fits")
def fit_create(b: FitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_FIT, "Fit Check"); not_restricted(u)
    items, seen = [], set()
    for i in (x.strip()[:60] for x in b.items):
        if i and i.lower() not in seen: seen.add(i.lower()); items.append(i)
    if not items: raise HTTPException(400, "List at least one item you're wearing")
    if len(items) > (mx := on(db, u, "addons.glow.fitCheckMaxItems")): raise HTTPException(400, f"Up to {mx} items per fit")
    own_image(db, b.mediaUrl, u)
    f = B12Fit(user_id=u.id, media_url=b.mediaUrl, caption=b.caption.strip(), items=items); db.add(f); db.commit()
    return fit_json(db, f, u)

@router.put("/addons/b12/fits/{fid}/rating")
def fit_rate(fid: str, b: FitRate, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_FIT, "Fit Check"); not_restricted(u); f = get_fit(db, fid, u)
    if f.user_id == u.id: raise HTTPException(400, "You can't rate your own fit")
    r = db.scalar(select(B12FitRating).where(B12FitRating.fit_id == f.id, B12FitRating.user_id == u.id))
    first = r is None
    if r: r.style, r.colour, r.vibe, r.at = b.style, b.colour, b.vibe, now_ms()
    else: db.add(B12FitRating(fit_id=f.id, user_id=u.id, style=b.style, colour=b.colour, vibe=b.vibe))
    db.commit()
    if first: push(f.user_id, "Someone rated your fit", f"{u.name} rated your Fit Check", "FitCheckPost", {"id": f.id})
    return fit_json(db, f, u)

@router.delete("/addons/b12/fits/{fid}")
def fit_delete(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_FIT, "Fit Check"); f = get_fit(db, fid, u)
    if f.user_id != u.id: raise HTTPException(403, "Only the person who posted it can delete it")
    db.delete(f); db.commit(); return {"ok": True}

# =====================================================================
# Study Notes Exchange
# =====================================================================
F_SN = "addons.glow.studyNotes"
class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=100); subject: str = Field(min_length=1, max_length=40); text: str = Field(min_length=1, max_length=10000)

def subj(s: str) -> str: return " ".join(s.split()).strip().title()[:40]

def note_json(db: Session, n: B12Note, u: M.User, full: bool = False) -> dict:
    up = n.upvotes or []
    saved = db.scalar(select(B12NoteSave.id).where(B12NoteSave.note_id == n.id, B12NoteSave.user_id == u.id)) is not None
    return {"id": n.id, "title": n.title, "subject": n.subject, "text": n.text if full else n.text[:200], "at": n.at, "user": who(db, n.user_id),
            "mine": n.user_id == u.id, "upvotes": len(up), "upvoted": u.id in up, "saved": saved}

def can_see_note(db: Session, n: B12Note, u: M.User) -> bool:
    """Notes go to the author's followers only (and the author). Blocks hide both ways."""
    if n.user_id == u.id: return True
    return follows(db, u.id, n.user_id) and not blocked_between(db, u.id, n.user_id)

def get_note(db: Session, nid_: str, u: M.User) -> B12Note:
    n = gone(db.get(B12Note, nid_), "Note")
    if not can_see_note(db, n, u): raise HTTPException(404, "Note not found")
    return n

@router.get("/addons/b12/notes")
def note_list(subject: str | None = Query(None, max_length=40), saved: bool = False, cursor: int = Query(0, ge=0),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange")
    followed = (lambda f: f - blocked_ids(db, u.id).among(f))(set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"))))
    if saved:
        q = select(B12Note).join(B12NoteSave, B12NoteSave.note_id == B12Note.id).where(B12NoteSave.user_id == u.id,
            B12Note.user_id.in_(followed | {u.id})).order_by(B12NoteSave.at.desc())
    else: q = select(B12Note).where(B12Note.user_id.in_(followed | {u.id})).order_by(B12Note.at.desc())
    if subject: q = q.where(B12Note.subject == subj(subject))
    rows = db.scalars(q.offset(cursor).limit(30)).all()
    subjects = sorted(set(db.scalars(select(B12Note.subject).where(B12Note.user_id.in_(followed | {u.id})).distinct().limit(100))))
    return {"items": [note_json(db, n, u) for n in rows], "subjects": subjects, "nextCursor": cursor + 30 if len(rows) == 30 else None}

@router.get("/addons/b12/notes/{nid_}")
def note_get(nid_: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange"); return note_json(db, get_note(db, nid_, u), u, True)

@router.post("/addons/b12/notes")
def note_create(b: NoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange"); not_restricted(u)
    if todays(db, B12Note, u.id) >= (mx := on(db, u, "addons.glow.studyNotesPerDay")): raise HTTPException(429, f"Up to {mx} notes a day")
    s = subj(b.subject)
    if not s: raise HTTPException(400, "Add a subject")
    n = B12Note(user_id=u.id, title=b.title.strip(), subject=s, text=b.text.strip(), upvotes=[]); db.add(n); db.commit()
    return note_json(db, n, u, True)

@router.post("/addons/b12/notes/{nid_}/upvote")
def note_upvote(nid_: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange"); n = get_note(db, nid_, u)
    if n.user_id == u.id: raise HTTPException(400, "You can't upvote your own note")
    n.upvotes, added = toggle(n.upvotes, u.id); db.commit()
    if added and len(n.upvotes) in (1, 10, 50): push(n.user_id, "Your notes are helping", f"{len(n.upvotes)} upvote{'s' if len(n.upvotes) > 1 else ''} on “{n.title}”", "StudyNoteView", {"id": n.id})
    return note_json(db, n, u, True)

@router.post("/addons/b12/notes/{nid_}/save")
def note_save(nid_: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange"); n = get_note(db, nid_, u)
    if s := db.scalar(select(B12NoteSave).where(B12NoteSave.note_id == n.id, B12NoteSave.user_id == u.id)): db.delete(s)
    else: db.add(B12NoteSave(note_id=n.id, user_id=u.id))
    db.commit(); return note_json(db, n, u, True)

@router.delete("/addons/b12/notes/{nid_}")
def note_delete(nid_: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SN, "Study Notes Exchange"); n = get_note(db, nid_, u)
    if n.user_id != u.id: raise HTTPException(403, "Only the author can delete these notes")
    db.delete(n); db.commit(); return {"ok": True}

# =====================================================================
# Pet Corner
# =====================================================================
F_PET = "addons.glow.petCorner"
SPECIES = ("dog", "cat", "bird", "fish", "rabbit", "hamster", "reptile", "horse", "other")
class PetIn(BaseModel):
    name: str = Field(min_length=1, max_length=40); species: str = Field(pattern=r"^(" + "|".join(SPECIES) + r")$")
    bio: str = Field(default="", max_length=300); mediaUrl: str | None = Field(default=None, pattern=MEDIA, max_length=200)

def pet_json(db: Session, p: B12Pet, u: M.User, week: int | None = None) -> dict:
    cnt = lambda T: db.scalar(select(func.count()).select_from(T).where(T.pet_id == p.id)) or 0  # noqa: E731
    mine = lambda T: db.scalar(select(T.id).where(T.pet_id == p.id, T.user_id == u.id)) is not None  # noqa: E731
    out = {"id": p.id, "name": p.name, "species": p.species, "bio": p.bio, "mediaUrl": p.media_url, "at": p.at, "owner": who(db, p.owner_id),
           "mine": p.owner_id == u.id, "followers": cnt(B12PetFollow), "following": mine(B12PetFollow), "likes": cnt(B12PetLike), "liked": mine(B12PetLike)}
    if week is not None: out["weekLikes"] = week
    return out

def get_pet(db: Session, pid: str, u: M.User) -> B12Pet:
    p = gone(db.get(B12Pet, pid), "Pet")
    if personal_hidden(db, u.id, p.owner_id): raise HTTPException(404, "Pet not found")
    return p

def pet_of_week(db: Session, u: M.User):
    bl = blocked_ids(db, u.id)
    q = (select(B12PetLike.pet_id, func.count().label("n")).join(B12Pet, B12Pet.id == B12PetLike.pet_id)
         .where(B12PetLike.at >= now_ms() - 7 * DAY).group_by(B12PetLike.pet_id).order_by(func.count().desc(), func.min(B12PetLike.at)).limit(1))
    if True: q = q.where(personal_sql(B12Pet.owner_id, bl.uid))
    top = db.execute(q).first()
    return pet_json(db, db.get(B12Pet, top[0]), u, top[1]) if top else None

@router.get("/addons/b12/pets")
def pet_list(species: str | None = Query(None, pattern=r"^(" + "|".join(SPECIES) + r")$"), following: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); bl = blocked_ids(db, u.id)
    q = select(B12Pet).order_by(B12Pet.at.desc())
    if True: q = q.where(personal_sql(B12Pet.owner_id, bl.uid))
    if species: q = q.where(B12Pet.species == species)
    if following: q = q.join(B12PetFollow, B12PetFollow.pet_id == B12Pet.id).where(B12PetFollow.user_id == u.id)
    mine = db.scalars(select(B12Pet).where(B12Pet.owner_id == u.id).order_by(B12Pet.at)).all()
    return {"petOfWeek": pet_of_week(db, u), "mine": [pet_json(db, p, u) for p in mine],
            "pets": [pet_json(db, p, u) for p in db.scalars(q.limit(60))], "species": list(SPECIES)}

@router.get("/addons/b12/pets/{pid}")
def pet_get(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); return pet_json(db, get_pet(db, pid, u), u)

@router.post("/addons/b12/pets")
def pet_create(b: PetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); not_restricted(u)
    have = db.scalar(select(func.count()).select_from(B12Pet).where(B12Pet.owner_id == u.id)) or 0
    if have >= (mx := on(db, u, "addons.glow.petCornerMaxPets")): raise HTTPException(429, f"Up to {mx} pets per person")
    if b.mediaUrl: own_image(db, b.mediaUrl, u)
    p = B12Pet(owner_id=u.id, name=b.name.strip(), species=b.species, bio=b.bio.strip(), media_url=b.mediaUrl); db.add(p); db.commit()
    return pet_json(db, p, u)

@router.put("/addons/b12/pets/{pid}")
def pet_update(pid: str, b: PetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); p = get_pet(db, pid, u)
    if p.owner_id != u.id: raise HTTPException(403, "Only the owner can edit this pet")
    if b.mediaUrl and b.mediaUrl != p.media_url: own_image(db, b.mediaUrl, u)
    p.name, p.species, p.bio, p.media_url = b.name.strip(), b.species, b.bio.strip(), b.mediaUrl; db.commit(); return pet_json(db, p, u)

@router.delete("/addons/b12/pets/{pid}")
def pet_delete(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); p = get_pet(db, pid, u)
    if p.owner_id != u.id: raise HTTPException(403, "Only the owner can remove this pet")
    from ..pet_care import forget_pet, forget_plan
    forget_pet(db, u.id, p.id); forget_plan(db, u.id, p.id, people=True); db.delete(p); db.commit(); return {"ok": True}

@router.post("/addons/b12/pets/{pid}/follow")
def pet_follow(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); p = get_pet(db, pid, u)
    if p.owner_id == u.id: raise HTTPException(400, "You already see your own pet")
    if f := db.scalar(select(B12PetFollow).where(B12PetFollow.pet_id == p.id, B12PetFollow.user_id == u.id)): db.delete(f)
    else:
        db.add(B12PetFollow(pet_id=p.id, user_id=u.id))
        push(p.owner_id, f"{p.name} has a new fan", f"{u.name} followed {p.name}", "PetCornerPet", {"id": p.id})
    db.commit(); return pet_json(db, p, u)

@router.post("/addons/b12/pets/{pid}/like")
def pet_like(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PET, "Pet Corner"); p = get_pet(db, pid, u)
    if p.owner_id == u.id: raise HTTPException(400, "You can't like your own pet")
    if lk := db.scalar(select(B12PetLike).where(B12PetLike.pet_id == p.id, B12PetLike.user_id == u.id)): db.delete(lk)
    else: db.add(B12PetLike(pet_id=p.id, user_id=u.id))
    db.commit(); return pet_json(db, p, u)

# =====================================================================
# Local Deals Board
# =====================================================================
F_DEAL = "addons.glow.localDeals"
class DealIn(BaseModel):
    shop: str = Field(min_length=1, max_length=80); text: str = Field(min_length=3, max_length=300)
    area: str = Field(min_length=2, max_length=60); expiresAt: int
class DealReport(BaseModel): reason: str = Field(pattern=r"^(fake|expired|spam|offensive|other)$")

def area_of(s: str) -> str: return " ".join(s.split()).strip().title()[:60]

def deal_json(db: Session, d: B12Deal, u: M.User) -> dict:
    up = d.upvotes or []
    reported = db.scalar(select(B12DealReport.id).where(B12DealReport.deal_id == d.id, B12DealReport.user_id == u.id)) is not None
    return {"id": d.id, "shop": d.shop, "text": d.text, "area": d.area, "expiresAt": d.expires_at, "expired": d.expires_at <= now_ms(), "at": d.at,
            "user": who(db, d.user_id), "mine": d.user_id == u.id, "upvotes": len(up), "upvoted": u.id in up, "reported": reported}

def get_deal(db: Session, did: str, u: M.User) -> B12Deal:
    d = gone(db.get(B12Deal, did), "Deal")
    if (d.hidden and d.user_id != u.id) or blocked_between(db, u.id, d.user_id): raise HTTPException(404, "Deal not found")
    return d

@router.get("/addons/b12/deals")
def deal_list(area: str | None = Query(None, max_length=60), sort: str = Query("top", pattern=r"^(top|new|ending)$"),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DEAL, "Local Deals Board"); bl = blocked_ids(db, u.id)
    q = select(B12Deal).where(B12Deal.expires_at > now_ms(), B12Deal.hidden == False)  # noqa: E712 — expired deals drop off on their own
    if True: q = q.where(__import__('app.leaving', fromlist=['away_sql']).away_sql(B12Deal.user_id, bl.uid))
    if area: q = q.where(B12Deal.area == area_of(area))
    rows = db.scalars(q.order_by(B12Deal.expires_at if sort == "ending" else B12Deal.at.desc()).limit(200)).all()
    if sort == "top": rows = sorted(rows, key=lambda d: (-len(d.upvotes or []), -d.at))
    areas = sorted(set(db.scalars(select(B12Deal.area).where(B12Deal.expires_at > now_ms(), B12Deal.hidden == False).distinct().limit(100))))  # noqa: E712
    mine = db.scalars(select(B12Deal).where(B12Deal.user_id == u.id).order_by(B12Deal.at.desc()).limit(20)).all()
    return {"items": [deal_json(db, d, u) for d in rows[:60]], "areas": areas, "myArea": area_of(u.city or "") or None,
            "mine": [{**deal_json(db, d, u), "hidden": d.hidden} for d in mine]}

@router.post("/addons/b12/deals")
def deal_create(b: DealIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DEAL, "Local Deals Board"); not_restricted(u)
    if todays(db, B12Deal, u.id) >= (mx := on(db, u, "addons.glow.localDealsPerDay")): raise HTTPException(429, f"Up to {mx} deals a day")
    days = on(db, u, "addons.glow.localDealsMaxDays")
    if not now_ms() + 3_600_000 <= b.expiresAt <= now_ms() + days * DAY: raise HTTPException(400, f"Set an expiry between 1 hour and {days} days from now")
    d = B12Deal(user_id=u.id, shop=b.shop.strip(), text=b.text.strip(), area=area_of(b.area), expires_at=b.expiresAt, upvotes=[]); db.add(d); db.commit()
    return deal_json(db, d, u)

@router.post("/addons/b12/deals/{did}/upvote")
def deal_upvote(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DEAL, "Local Deals Board"); d = get_deal(db, did, u)
    if d.user_id == u.id: raise HTTPException(400, "You can't upvote your own deal")
    if d.expires_at <= now_ms(): raise HTTPException(409, "This deal has expired")
    d.upvotes, added = toggle(d.upvotes, u.id); db.commit()
    if added and len(d.upvotes) in (1, 10, 50): push(d.user_id, "Your deal is popular", f"{len(d.upvotes)} upvote{'s' if len(d.upvotes) > 1 else ''} on {d.shop}", "LocalDealsBoard")
    return deal_json(db, d, u)

@router.post("/addons/b12/deals/{did}/report")
def deal_report(did: str, b: DealReport, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DEAL, "Local Deals Board"); d = get_deal(db, did, u)
    if d.user_id == u.id: raise HTTPException(400, "You can't report your own deal")
    if db.scalar(select(B12DealReport.id).where(B12DealReport.deal_id == d.id, B12DealReport.user_id == u.id)): raise HTTPException(409, "You already reported this deal")
    db.add(B12DealReport(deal_id=d.id, user_id=u.id, reason=b.reason)); db.flush()
    n = db.scalar(select(func.count()).select_from(B12DealReport).where(B12DealReport.deal_id == d.id)) or 0
    if n >= on(db, None, "addons.glow.localDealsHideAt") and not d.hidden:      # held for staff review: in their queue (Speak Up), filed while it can still be seen
        from ..routes_speakup import SpeakUpIn, speak_up
        try: speak_up(SpeakUpIn(category={"fake": "scam", "offensive": "violation"}.get(b.reason, "complaint"), targetType="deal", targetId=d.id, details=f"Local deal hidden after {n} reports, the last one: {b.reason}"), req, u, db)
        except HTTPException: pass      # this person reported a lot today: hidden all the same, and in the list of reported deals
        d.hidden = True
    db.commit(); return {"ok": True, "hidden": d.hidden}

@router.delete("/addons/b12/deals/{did}")
def deal_delete(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DEAL, "Local Deals Board"); d = get_deal(db, did, u)
    if d.user_id != u.id: raise HTTPException(403, "Only the person who shared the deal can delete it")
    db.delete(d); db.commit(); return {"ok": True}

# =====================================================================
# Daily Doodle Prompt
# =====================================================================
F_DOO = "addons.glow.dailyDoodle"
WORDS = ["Lighthouse", "Rainy window", "Lazy cat", "Rocket", "Chai cup", "Treehouse", "Kite", "Sleepy moon", "Bicycle", "Cactus",
         "Paper boat", "Dragon", "Umbrella", "Volcano", "Robot friend", "Mango", "Hot air balloon", "Owl", "Street food cart", "Snail mail"]
class DoodleIn(BaseModel): mediaUrl: str = Field(pattern=MEDIA, max_length=200); caption: str = Field(default="", max_length=140)

def word_for(db: Session, day: str) -> tuple[str, bool]:
    if w := db.get(B12DoodleWord, day): return w.word, True
    n = (datetime.strptime(day, "%Y-%m-%d").date() - datetime(2026, 1, 1).date()).days
    return WORDS[n % len(WORDS)], False

def doodle_json(db: Session, d: B12Doodle, u: M.User) -> dict:
    lk = d.likes or []
    return {"id": d.id, "day": d.day, "mediaUrl": d.media_url, "caption": d.caption, "at": d.at, "user": who(db, d.user_id),
            "mine": d.user_id == u.id, "likes": len(lk), "liked": u.id in lk}

@router.get("/addons/b12/doodles")
def doodle_day(day: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DOO, "Daily Doodle Prompt"); d = day or today()
    if d > today(): raise HTTPException(400, "That day hasn't happened yet")
    bl = __import__("app.leaving", fromlist=["Away"]).Away(db, u)   # blocked either way, or leaving (test_leaving_sweep): asked about the people in hand
    q = select(B12Doodle).where(B12Doodle.day == d).order_by(B12Doodle.at.desc()).limit(100)
    if True: q = q.where(personal_sql(B12Doodle.user_id, bl.uid))
    rows = db.scalars(q).all(); mine = db.scalar(select(B12Doodle).where(B12Doodle.day == d, B12Doodle.user_id == u.id))
    from ..leaving import gone_for   # suspended and erased authors too (test_leaving_sweep slice 2)
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({x.user_id for x in rows} or {""})))}
    rows = [x for x in rows if x.user_id == u.id or not gone_for(u, people.get(x.user_id))]
    return {"day": d, "today": d == today(), "word": word_for(db, d)[0], "mine": doodle_json(db, mine, u) if mine else None,
            "gallery": [doodle_json(db, x, u) for x in sorted(rows, key=lambda x: -len(x.likes or []))]}

@router.post("/addons/b12/doodles")
def doodle_submit(b: DoodleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DOO, "Daily Doodle Prompt"); not_restricted(u); d = today()
    if db.scalar(select(B12Doodle.id).where(B12Doodle.day == d, B12Doodle.user_id == u.id)): raise HTTPException(409, "One doodle a day — delete today's to redraw")
    own_image(db, b.mediaUrl, u)
    x = B12Doodle(day=d, user_id=u.id, media_url=b.mediaUrl, caption=b.caption.strip(), likes=[]); db.add(x); db.commit()
    return doodle_json(db, x, u)

@router.post("/addons/b12/doodles/{did}/like")
def doodle_like(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DOO, "Daily Doodle Prompt"); x = gone(db.get(B12Doodle, did), "Doodle")
    if personal_hidden(db, u.id, x.user_id): raise HTTPException(404, "Doodle not found")
    if x.user_id == u.id: raise HTTPException(400, "You can't like your own doodle")
    x.likes, added = toggle(x.likes, u.id); db.commit()
    if added and len(x.likes) in (1, 10, 50): push(x.user_id, "Your doodle got likes", f"{len(x.likes)} like{'s' if len(x.likes) > 1 else ''} on today's doodle", "DailyDoodlePrompt")
    return doodle_json(db, x, u)

@router.delete("/addons/b12/doodles/{did}")
def doodle_delete(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_DOO, "Daily Doodle Prompt"); x = gone(db.get(B12Doodle, did), "Doodle")
    if x.user_id != u.id: raise HTTPException(403, "Only the artist can delete this doodle")
    db.delete(x); db.commit(); return {"ok": True}

# =====================================================================
# Creator Milestones
# =====================================================================
F_MS = "addons.glow.creatorMilestones"
THRESHOLDS = (100, 1_000, 10_000)
class CongratsIn(BaseModel): note: str = Field(default="", max_length=140)

@by_itself
def detect(db: Session, uids: list[str]) -> int:
    """Record a card for every follower threshold each creator has crossed (computed from follow edges). Cards stay once earned."""
    if not uids: return 0
    counts = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_(uids)).group_by(M.Edge.target)).all())
    have = {(m.user_id, m.threshold) for m in db.scalars(select(B12Milestone).where(B12Milestone.user_id.in_(uids)))}
    n = 0
    for uid, c in sorted(counts.items()):      # the same order for everybody: two scans at once never wait for each other in a circle
        for t in THRESHOLDS:
            if c >= t and (uid, t) not in have and db.get(M.User, uid) and insert_once(db, B12Milestone, user_id=uid, threshold=t):
                n += 1
                push(uid, f"You hit {t:,} followers!", "Your milestone card is live — fans can congratulate you", "CreatorMilestones")
    if n: db.commit()
    return n

def ms_many(db: Session, ms: list, u: M.User) -> list[dict]:
    """The board's lists: counts and "did I" for every milestone in two grouped queries, never the congrats rows themselves (a viral one has many)."""
    ms = list(ms); ids = [m.id for m in ms] or [""]
    from ..leaving import away_sql      # the erasure wait and blocks, in the query (leaving_doors RULES)
    n = dict(db.execute(select(B12Congrats.milestone_id, func.count()).where(B12Congrats.milestone_id.in_(ids), away_sql(B12Congrats.user_id, u.id)).group_by(B12Congrats.milestone_id)).all())
    mine = set(db.scalars(select(B12Congrats.milestone_id).where(B12Congrats.milestone_id.in_(ids), B12Congrats.user_id == u.id)))
    _people = db.scalars(select(M.User).where(M.User.id.in_({m.user_id for m in ms} or {""}))).all()   # who() then reads the identity map: no query per milestone
    return [_ms_base_json(db, m, u, n.get(m.id, 0), m.id in mine) for m in ms]

def _ms_base_json(db: Session, m: B12Milestone, u: M.User, n: int, did: bool) -> dict:
    return {"id": m.id, "threshold": m.threshold, "label": f"{m.threshold:,} followers", "at": m.at, "user": who(db, m.user_id),
            "mine": m.user_id == u.id, "congrats": n, "congratulated": did}

def ms_json(db: Session, m: B12Milestone, u: M.User, full: bool = False) -> dict:
    from ..leaving import away_sql      # the erasure wait and blocks, in the query (leaving_doors RULES)
    n = db.scalar(select(func.count()).select_from(B12Congrats).where(B12Congrats.milestone_id == m.id, away_sql(B12Congrats.user_id, u.id))) or 0
    did = db.scalar(select(B12Congrats.id).where(B12Congrats.milestone_id == m.id, B12Congrats.user_id == u.id).limit(1)) is not None
    out = _ms_base_json(db, m, u, n, did)
    if full:
        cs = db.scalars(select(B12Congrats).where(B12Congrats.milestone_id == m.id, away_sql(B12Congrats.user_id, u.id)).order_by(B12Congrats.at.desc()).limit(100)).all()
        _people = db.scalars(select(M.User).where(M.User.id.in_({c.user_id for c in cs} or {""}))).all()   # one query for the notes' people
        out["notes"] = [{"id": c.id, "user": who(db, c.user_id), "note": c.note, "at": c.at} for c in cs]
    return out

def progress(db: Session, uid: str) -> dict:
    n = follower_count(db, uid); nxt = next((t for t in THRESHOLDS if t > n), None)
    prev = max([0] + [t for t in THRESHOLDS if t <= n])
    return {"followers": n, "next": nxt, "pct": 100 if nxt is None else round(100 * (n - prev) / (nxt - prev))}

def get_ms(db: Session, mid: str, u: M.User) -> B12Milestone:
    m = gone(db.get(B12Milestone, mid), "Milestone")
    if personal_hidden(db, u.id, m.user_id): raise HTTPException(404, "Milestone not found")
    return m

@router.get("/addons/b12/milestones")
def ms_feed(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MS, "Creator Milestones")
    followed = list((lambda f: f - blocked_ids(db, u.id).among(f))(set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow").limit(1000)))))
    detect(db, followed + [u.id])
    rows = db.scalars(select(B12Milestone).where(B12Milestone.user_id.in_(followed)).order_by(B12Milestone.at.desc()).limit(50)).all()
    mine = db.scalars(select(B12Milestone).where(B12Milestone.user_id == u.id).order_by(B12Milestone.threshold)).all()
    return {"progress": progress(db, u.id), "thresholds": list(THRESHOLDS), "mine": ms_many(db, mine, u), "feed": ms_many(db, rows, u)}

@router.get("/addons/b12/milestones/{mid}")
def ms_get(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MS, "Creator Milestones"); return ms_json(db, get_ms(db, mid, u), u, True)

@router.post("/addons/b12/milestones/{mid}/congrats")
def ms_congrats(mid: str, b: CongratsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MS, "Creator Milestones"); not_restricted(u); m = get_ms(db, mid, u)
    if m.user_id == u.id: raise HTTPException(400, "You can't congratulate yourself")
    if c := db.scalar(select(B12Congrats).where(B12Congrats.milestone_id == m.id, B12Congrats.user_id == u.id)): c.note = b.note.strip()
    else:
        db.add(B12Congrats(milestone_id=m.id, user_id=u.id, note=b.note.strip()))
        push(m.user_id, "Congrats on your milestone!", f"{u.name}: {b.note.strip()[:80] or 'cheered your ' + format(m.threshold, ',') + ' followers'}", "CreatorMilestones")
    db.commit(); return ms_json(db, m, u, True)

@router.delete("/addons/b12/milestones/{mid}/congrats")
def ms_uncongrats(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_MS, "Creator Milestones"); m = get_ms(db, mid, u)
    if c := db.scalar(select(B12Congrats).where(B12Congrats.milestone_id == m.id, B12Congrats.user_id == u.id)): db.delete(c); db.commit()
    return ms_json(db, m, u, True)

# =====================================================================
# Admin
# =====================================================================
ITEMS = [("Fit Check", "fitCheck", B12Fit), ("Study Notes Exchange", "studyNotes", B12Note), ("Pet Corner", "petCorner", B12Pet),
         ("Local Deals Board", "localDeals", B12Deal), ("Daily Doodle Prompt", "dailyDoodle", B12Doodle), ("Creator Milestones", "creatorMilestones", B12Milestone)]

@router.get("/admin/addons/b12")
def admin_b12(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    since = now_ms() - 7 * DAY
    return {"title": "Glow · Style, study, pets & local", "module": "glow",
            "items": [{"name": n, "flag": f"addons.glow.{k}", "on": bool(on(db, None, f"addons.glow.{k}")),
                       "week": db.scalar(select(func.count()).select_from(T).where(T.at > since)) or 0} for n, k, T in ITEMS]}

class WordIn(BaseModel): day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); word: str = Field(min_length=2, max_length=40)

@router.get("/admin/addons/b12/doodle-words")
def admin_words(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from datetime import timedelta
    base = _today_date(); days = [(base + timedelta(days=i)).isoformat() for i in range(-7, 15)]
    counts = dict(db.execute(select(B12Doodle.day, func.count()).where(B12Doodle.day.in_(days)).group_by(B12Doodle.day)).all())
    return [{"day": d, "word": word_for(db, d)[0], "custom": word_for(db, d)[1], "doodles": counts.get(d, 0)} for d in days]

@router.put("/admin/addons/b12/doodle-words")
def admin_word_set(b: WordIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    try: datetime.strptime(b.day, "%Y-%m-%d")
    except ValueError: raise HTTPException(400, "That date doesn't exist")
    if b.day < today(): raise HTTPException(400, "Past days can't change")
    w = db.get(B12DoodleWord, b.day)
    if w: w.word, w.set_by = b.word.strip(), a.handle
    else: db.add(B12DoodleWord(day=b.day, word=b.word.strip(), set_by=a.handle))
    audit(db, a.handle, "addons.b12_doodle_word", f"{b.day} {b.word[:40]}"); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b12/doodle-words/{day}")
def admin_word_reset(day: str = Path(pattern=r"^\d{4}-\d{2}-\d{2}$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if w := db.get(B12DoodleWord, day): db.delete(w)
    audit(db, a.handle, "addons.b12_doodle_word_reset", day[:10]); db.commit(); return {"ok": True}

@router.get("/admin/addons/b12/deals/reported")
def admin_deals_reported(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = db.execute(select(B12DealReport.deal_id, func.count()).group_by(B12DealReport.deal_id).order_by(func.count().desc()).limit(100)).all()
    out = []
    for did, n in rows:
        d = db.get(B12Deal, did)
        if not d: continue
        reasons = list(db.scalars(select(B12DealReport.reason).where(B12DealReport.deal_id == did)))
        out.append({"id": d.id, "shop": d.shop, "text": d.text, "area": d.area, "hidden": d.hidden, "user": who(db, d.user_id), "reports": n,
                    "reasons": {r: reasons.count(r) for r in set(reasons)}, "expiresAt": d.expires_at})
    return out

class DealMod(BaseModel): action: str = Field(pattern=r"^(restore|remove)$")
@router.post("/admin/addons/b12/deals/{did}")
def admin_deal_mod(did: str, b: DealMod, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    d = gone(db.get(B12Deal, did), "Deal")
    if b.action == "remove": db.delete(d)
    else:
        d.hidden = False
        for r in db.scalars(select(B12DealReport).where(B12DealReport.deal_id == d.id)): db.delete(r)
    audit(db, a.handle, f"addons.b12_deal_{b.action}", did); db.commit(); return {"ok": True}

REMOVABLE = {"fits": B12Fit, "notes": B12Note, "pets": B12Pet, "doodles": B12Doodle}
@router.delete("/admin/addons/b12/{kind}/{oid}")
def admin_remove(kind: str, oid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    T = REMOVABLE.get(kind)
    if not T: raise HTTPException(404, "Unknown kind")
    x = gone(db.get(T, oid), "Item"); db.delete(x)
    audit(db, a.handle, f"addons.b12_remove_{kind}", oid); db.commit(); return {"ok": True}

@router.post("/admin/addons/b12/milestones/scan")
def admin_ms_scan(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    uids = list(db.scalars(select(M.Edge.target).where(M.Edge.kind == "follow").group_by(M.Edge.target).having(func.count() >= THRESHOLDS[0])))
    n = detect(db, uids); audit(db, a.handle, "addons.b12_milestone_scan", str(n)); db.commit(); return {"created": n}
