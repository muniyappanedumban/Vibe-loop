"""Creator campaigns: what marketplace.py did not have yet (M1 of the owner's platform list, 16 Dec 2026; features.brandCampaigns, OFF, needs partnerships).
Addresses and answers: .coord/CAMPAIGN_API.md. Posting, applying, handing in, checking and paying stay in marketplace.py.

  GET  /briefs/find, /briefs/words, /briefs/{id}/people, /applications/{id}          look
  GET  /me/brief-invites, PUT {on}                                                   "Brands may invite me", off until the person says yes
  POST /briefs/{id}/invite, /applications/{id}/answer                                a brand asks, the creator says yes (then it is an application like the others) or no
  POST /applications/{id}/offers, /applications/{id}/agree {offer}                   offers have numbers; yes names one, so nobody agrees to words that changed a moment ago
  POST /applications/{id}/rate, /applications/{id}/dispute
  GET, PUT /admin/briefs/settings; POST /admin/briefs/{id}/allow, /refuse            staff look first, when admin asks for it

Every change waits for the lock of the brief first (marketplace._app), so one place is never given twice. No money moves here: "pay" is marketplace.pay, behind its own lock.
With the switch off nothing new begins; what was agreed goes on to its end, and a dispute and the label "Sponsored" always work.
A dispute is a Speak Up ticket (like business_cases.py): disputes.py is for chargebacks of payments and holds payouts."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Integer, String, UniqueConstraint, and_, cast, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import marketplace as K, models as M, models_ads as A, support_desk as D
from .ad_people import LANG_NAMES
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .ratelimit import write_limit
from .routes_speakup import new_code, register_target
from .security import audit, current_user

KEY, KIND, NS, MAY = "brandCampaigns", "brand_deal", "briefset", "brief_invites"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("money", "vibeloop9", "normal", ["partnerships"]))
router = APIRouter(tags=["creator campaigns"]); DAY = 86_400_000; PAGE, OFFERS, INVITES, CARDS = 20, 30, 100, 20
MOD = perm("campaigns")      # the same right as marketplace.MOD, written here so the static guard check sees it
WORK = ("accepted", "delivered", "fix", "verified", "paid"); ENDED = ("verified", "paid"); ADULT = "Paid partnerships are for adults (18+)"
NUMBERS = {"maxOpen": (20, 1, 200, "Campaigns of one brand open at once"), "ratingDays": (14, 1, 90, "Days until one rating shows without the other")}


class Offer(Base):
    """One offer of one side. The newest counts; none is ever changed."""
    __tablename__ = "marketplace_offers"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("bof")); application_id: Mapped[str] = mapped_column(ForeignKey("marketplace_applications.id", ondelete="CASCADE"))
    n: Mapped[int] = mapped_column(Integer); side: Mapped[str] = mapped_column(String(8)); by_id: Mapped[str] = mapped_column(String(40), index=True)      # side: brand | creator
    amount: Mapped[int] = mapped_column(BigInteger); what: Mapped[str] = mapped_column(String(1000)); until: Mapped[int] = mapped_column(BigInteger); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("application_id", "n", name="uq_marketplace_offers_n"), CheckConstraint("amount >= 0", name="ck_marketplace_offers_amount"))

class Rating(Base):
    __tablename__ = "marketplace_ratings"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("brt")); application_id: Mapped[str] = mapped_column(ForeignKey("marketplace_applications.id", ondelete="CASCADE"))
    side: Mapped[str] = mapped_column(String(8)); by_id: Mapped[str] = mapped_column(String(40), index=True); stars: Mapped[int] = mapped_column(Integer); words: Mapped[str] = mapped_column(String(500), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("application_id", "side", name="uq_marketplace_ratings_once"), CheckConstraint("stars BETWEEN 1 AND 5", name="ck_marketplace_ratings_stars"))


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, "partnerships") is True and feature(db, u, "brandCampaigns") is True
def need(db: Session, u: M.User) -> None:
    from .adult import need_adult
    if not on(db, u): raise HTTPException(404, "Not available")
    need_adult(u, ADULT)
def settings(db: Session) -> dict:
    r = db.get(M.KV, (NS, "all")); v = r.value if r and isinstance(r.value, dict) else {}
    return {"review": v.get("review") is not False, **{k: v.get(k, d) for k, (d, *_) in NUMBERS.items()}}      # staff look first until admin says no
def words(db: Session) -> dict[str, str]:
    from .routes_brand_enquiry import _words
    w, shown = _words(db); return {k: w[k] for k in shown}

def side_of(u: M.User, x: K.Application, b: K.Brief) -> str | None: return "creator" if x.creator_id == u.id else "brand" if b.owner_id == u.id else None
def _two(db: Session, u: M.User, aid: str) -> tuple[K.Application, K.Brief, str]:
    """Both rows locked, for one of the two. Who blocked the other, or left, isn't there any more."""
    x, b = K._app(db, aid); s = side_of(u, x, b)
    if not s or K._away(db, u, b.owner_id if s == "creator" else x.creator_id): raise HTTPException(404, "Application not found")
    return x, b, s
def newest(db: Session, aid: str) -> Offer | None: return db.scalar(select(Offer).where(Offer.application_id == aid).order_by(Offer.n.desc()).limit(1))
def offer_json(o: Offer | None) -> dict | None: return {"n": o.n, "by": o.side, "amount": o.amount, "what": o.what, "until": o.until, "at": o.at} if o else None
def ticket(db: Session, x: K.Application) -> M.Ticket | None: return db.scalar(select(M.Ticket).where(M.Ticket.target_type == KIND, M.Ticket.target_id == x.id).order_by(M.Ticket.at.desc()).limit(1))
def price(x: K.Application, b: K.Brief) -> int: return int((x.agreement or {}).get("amount", b.fee))      # what marketplace.pay asks for

def brief_can(db: Session, b: K.Brief, u: M.User, mine: K.Application | None) -> list[str]:
    if b.owner_id == u.id: return {"draft": ["open", "cancel"], "review": ["cancel"], "open": ["invite", "close", "cancel"], "closed": ["cancel"]}.get(b.status, [])
    from .adult import is_known_adult
    return ["apply"] if not mine and b.status == "open" and b.deadline > M.now_ms() and is_known_adult(u) else []
def can(db: Session, x: K.Application, b: K.Brief, s: str, o: Offer | None, new: bool) -> list[str]:
    """The buttons this side may press now. new: the switch is on for this person."""
    from .routes_money import feature_on
    out: list[str] = []; st = x.status; brand = s == "brand"
    if st == "invited": out = ["reject"] if brand else ["answer"]
    elif st == "applied":
        out = (["reject"] if brand else ["withdraw"]) + (["accept"] if brand and not o else [])
        if new: out += ["offer"] + (["agree"] if o and o.side != s else [])
    elif st == "accepted": out = ["reject"] if brand else ["deliver", "withdraw"]
    elif st == "delivered" and brand: out = ["verify", "request_fix"]
    elif st == "fix" and not brand: out = ["deliver"]
    elif st == "verified" and brand and feature_on(db, db.get(M.User, b.owner_id), "money"): out = ["pay"]
    if new and st in ENDED and not db.scalar(select(Rating.id).where(Rating.application_id == x.id, Rating.side == s)): out.append("rate")
    if st in WORK and not ((t := ticket(db, x)) and t.status in D.OPEN_STATES): out.append("dispute")
    return out

def brief_more(db: Session, b: K.Brief, u: M.User) -> dict:
    """What marketplace.bj adds while the switch is on."""
    w = db.get(M.User, b.owner_id); adv = db.get(A.Advertiser, b.advertiser_id); mine = db.scalar(select(K.Application).where(K.Application.brief_id == b.id, K.Application.creator_id == u.id)) if b.owner_id != u.id else None
    return {"brand": {"id": b.owner_id, "name": adv.business_name if adv else None, "handle": w.handle if w else None}, "langs": b.langs or [], "places": b.places or [], "budget": b.budget or None, "state": b.status,
            "reviewNote": b.note if b.owner_id == u.id else "", "can": brief_can(db, b, u, mine)}
def app_more(db: Session, x: K.Application, u: M.User) -> dict:
    """What marketplace.aj adds while the switch is on. The creator's name, and what this side may do now."""
    b = db.get(K.Brief, x.brief_id); s = side_of(u, x, b) if b else None
    if not s: return {}
    o = newest(db, x.id); return {"invited": x.invited, "offer": offer_json(o), "agreement": x.agreement, "can": can(db, x, b, s, o, True)}

def freeze(db: Session, x: K.Application, b: K.Brief, n: int, amount: int, what: str, until: int | None, brand_at: int, creator_at: int) -> None:
    """The agreement as both said yes to it. Written once, never changed."""
    adv = db.get(A.Advertiser, b.advertiser_id); c = db.get(M.User, x.creator_id); ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    day = f" Ready by {dt.datetime.fromtimestamp(until / 1000, ist).strftime('%d %b %Y')}." if until else ""
    x.agreement = {"n": n, "amount": amount, "what": what, "until": until, "brandAt": brand_at, "creatorAt": creator_at,
                   "text": f"{adv.business_name if adv else 'The brand'} and {c.handle if c else 'the creator'} agree on \"{b.title}\": {what}{'' if what.endswith('.') else '.'}{day} The brand gives {amount / 100:,.2f} rupees after it has checked the work. "
                           f"The post says that it is paid (#ad or #paidpartnership) and shows \"Sponsored\". This is an agreement between the two; LoopVib isn't part of it."}
def accepted_as_is(db: Session, u: M.User, x: K.Application, b: K.Brief) -> None:
    """marketplace.decide, "accept": the brand says yes to its own brief as it stands."""
    if newest(db, x.id): raise HTTPException(409, "There is an offer. Say yes to it, or make another one")
    if on(db, u): freeze(db, x, b, 0, b.fee, f"one {b.deliverable} as the brief says", None, M.now_ms(), x.at)


# ---------------------------------------------------------------- look
@router.get("/briefs/words")
def brief_words(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    return {"budgets": [{"key": k, "label": v} for k, v in words(db).items()], "langs": [{"key": k, "label": v} for k, v in LANG_NAMES.items()]}

@router.get("/briefs/find")
def find(kind: str = Query("", max_length=10), lang: str = Query("", max_length=5), place: str = Query("", max_length=40), budget: str = Query("", max_length=12), q: str = Query("", max_length=60), after: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Open campaigns, the newest first. `after` names the last one that was looked at, so nothing is missed or shown twice while new ones come."""
    need(db, u)
    from .leaving import Away, pre
    B = K.Brief; w = [B.status == "open", B.deadline > M.now_ms()]
    if kind: w.append(B.deliverable == kind)
    if budget: w.append(B.budget == budget)
    for col, v in ((B.langs, lang), (B.places, " ".join(place.lower().split()))):
        if v: w.append(or_(cast(col, String) == "[]", cast(col, String).contains(f'"{v}"', autoescape=True)))      # a campaign that names no language or place is for all
    if t := q.strip(): w.append(or_(B.title.icontains(t, autoescape=True), B.body.icontains(t, autoescape=True)))
    if after:
        at, _, i = after.partition("_")
        if not at.isdigit(): raise HTTPException(400, "Unknown page")
        w.append(or_(B.at < int(at), and_(B.at == int(at), B.id < i)))
    rows = list(db.scalars(select(B).where(*w).order_by(B.at.desc(), B.id.desc()).limit(PAGE + 1))); more = len(rows) > PAGE; rows = rows[:PAGE]; away = Away(db, u.id)
    return {"items": [K.bj(b, db, u) for b in pre(away, rows, "owner_id") if b.owner_id not in away], "next": f"{rows[-1].at}_{rows[-1].id}" if more else None}

@router.get("/briefs/{bid}/people")
def people(bid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import Away, pre
    b = db.get(K.Brief, bid); X = K.Application
    if not b or b.owner_id != u.id or b.status == "removed" or not on(db, u): raise HTTPException(404, "Brief not found")
    rows = list(db.scalars(select(X).where(X.brief_id == bid).order_by(X.at, X.id).offset(after).limit(PAGE + 1))); more = len(rows) > PAGE; rows = rows[:PAGE]; away = Away(db, u.id)
    return {"items": [K.aj(x, db, u) for x in pre(away, rows, "creator_id") if x.creator_id not in away], "next": after + PAGE if more else None}

@router.get("/applications/{aid}")
def one(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the two only. Open also when the switch is off: what was agreed must stay readable."""
    x = db.get(K.Application, aid); b = db.get(K.Brief, x.brief_id) if x else None; s = side_of(u, x, b) if b else None
    if not s: raise HTTPException(404, "Application not found")
    offers = list(db.scalars(select(Offer).where(Offer.application_id == aid).order_by(Offer.n))); r = {i.side: i for i in db.scalars(select(Rating).where(Rating.application_id == aid))}; t = ticket(db, x); mine, theirs = r.get(s), next((i for k, i in r.items() if k != s), None)
    if theirs and not mine and theirs.at > M.now_ms() - settings(db)["ratingDays"] * DAY: theirs = None      # nobody answers a rating with a rating
    show = lambda i: {"stars": i.stars, "words": i.words, "at": i.at} if i else None      # noqa: E731
    said = [h for h in (t.history or []) if h.get("msg") and not h.get("internal") and h.get("from") not in ("user", None)] if t and t.reporter_id == u.id else []
    return {**K.aj(x, db), "brief": K.bj(b, db, u), "side": s, "invited": x.invited, "offer": offer_json(offers[-1] if offers else None), "agreement": x.agreement, "can": can(db, x, b, s, offers[-1] if offers else None, on(db, u)),
            "offers": [offer_json(o) for o in offers], "ratings": {"mine": show(mine), "theirs": show(theirs)},
            "dispute": {"id": t.id if t.reporter_id == u.id else None, "code": t.code if t.reporter_id == u.id else None, "mine": t.reporter_id == u.id, "state": "open" if t.status in D.OPEN_STATES else "closed", "answer": said[-1]["msg"] if said else None} if t else None}


# ---------------------------------------------------------------- a brand asks a creator
class OnIn(BaseModel): on: bool
@router.get("/me/brief-invites")
def may_invite(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u); r = db.get(M.KV, (MAY, u.id)); return {"on": bool(r and r.value.get("on") is True)}
@router.put("/me/brief-invites")
def set_may(b: OnIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if b.on: need(db, u)      # switching it off always works
    kv_put(db, MAY, u.id, {"on": b.on}); db.commit(); return {"on": b.on}

class InviteIn(BaseModel): creatorId: str | None = Field(None, max_length=40); handle: str | None = Field(None, max_length=40); note: str = Field("", max_length=300)
@router.post("/briefs/{bid}/invite")
def invite(bid: str, b: InviteIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .routes_meetings import check_words
    need(db, u); br = K._mine(db, u, bid); X = K.Application
    if br.status != "open" or br.deadline <= M.now_ms(): raise HTTPException(409, "Open the campaign first")
    check_words(b.note)
    c = db.get(M.User, b.creatorId) if b.creatorId else db.scalar(select(M.User).where(M.User.handle == "@" + (b.handle or "").strip().lstrip("@").lower())); r = db.get(M.KV, (MAY, c.id)) if c else None
    # One answer for all of them: the brand never learns which one it was.
    if not c or c.id == u.id or c.suspended or K._away(db, u, c.id) or not is_known_adult(c) or not on(db, c) or not (r and r.value.get("on") is True): raise HTTPException(404, "This person can't be invited")
    x = db.scalar(select(X).where(X.brief_id == bid, X.creator_id == c.id).with_for_update())
    if x and x.status == "invited": return K.aj(x, db, u)      # the same tap twice
    if x: raise HTTPException(409, "This person is on your list already")
    if (db.scalar(select(func.count()).select_from(X).where(X.brief_id == bid, X.invited.is_(True))) or 0) >= INVITES: raise HTTPException(409, f"At most {INVITES} invitations for one campaign")
    x = X(brief_id=bid, creator_id=c.id, pitch="", status="invited", invited=True, note=b.note.strip()); db.add(x); db.flush()
    K._notice(db, c.id, f"A brand invites you: {br.title}", b.note); audit(db, u.handle, "brief.invite", f"{bid} {x.id}"); db.commit(); return K.aj(x, db, u)

class YesIn(BaseModel): yes: bool
@router.post("/applications/{aid}/answer")
def answer(aid: str, b: YesIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if b.yes: need(db, u)
    x, br, s = _two(db, u, aid)
    if s != "creator" or x.status != "invited": raise HTTPException(409, "There is no open invitation")
    if b.yes and (br.status != "open" or br.deadline <= M.now_ms()): raise HTTPException(409, "This campaign is closed")
    K._set(x, "applied" if b.yes else "withdrawn", x.note); K._notice(db, br.owner_id, f"{'Yes' if b.yes else 'No'} to your invitation: {br.title}", u.handle)
    audit(db, u.handle, "brief.answer", f"{x.id} {b.yes}"); db.commit(); return K.aj(x, db, u)


# ---------------------------------------------------------------- offers and the agreement
class OfferIn(BaseModel): amount: int = Field(ge=0, le=1_000_000_000); what: str = Field(min_length=5, max_length=1000); until: int
@router.post("/applications/{aid}/offers")
def make_offer(aid: str, b: OfferIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import money_limits as ML
    from .routes_meetings import check_words
    need(db, u); x, br, s = _two(db, u, aid); now = M.now_ms(); lo, hi = ML.get(db, "briefFeeMin"), ML.get(db, "briefFeeMax"); what = " ".join(b.what.split())
    if x.status != "applied" or br.status not in ("open", "closed"): raise HTTPException(409, "No offer can be made now")
    if not lo <= b.amount <= hi: raise HTTPException(400, f"The amount must be ₹{lo // 100:,} to ₹{hi // 100:,}")
    if not now < b.until <= now + 366 * DAY: raise HTTPException(400, "Choose a day within the next year")
    if len(what) < 5: raise HTTPException(422, "Say what will be made")
    check_words(what); had = newest(db, aid)
    if had and (had.side, had.amount, had.what, had.until) == (s, b.amount, what, b.until): return K.aj(x, db, u)      # the same tap twice
    if had and had.n >= OFFERS: raise HTTPException(409, f"At most {OFFERS} offers. Say yes to the last one, or end it")
    o = Offer(application_id=aid, n=(had.n if had else 0) + 1, side=s, by_id=u.id, amount=b.amount, what=what, until=b.until); db.add(o); x.updated_at = now; db.flush()
    K._notice(db, x.creator_id if s == "brand" else br.owner_id, f"New offer: {br.title}", f"₹{b.amount / 100:,.2f}. {what}"); audit(db, u.handle, "brief.offer", f"{aid} {o.n} {b.amount}"); db.commit(); return K.aj(x, db, u)

class AgreeIn(BaseModel): offer: int = Field(ge=1)
@router.post("/applications/{aid}/agree")
def agree(aid: str, b: AgreeIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u); x, br, s = _two(db, u, aid); o = newest(db, aid); X = K.Application
    if x.status in WORK and (x.agreement or {}).get("n") == b.offer: return K.aj(x, db, u)      # the same tap twice
    if x.status != "applied" or br.status not in ("open", "closed"): raise HTTPException(409, "Nothing can be agreed now")
    if not o or o.n != b.offer: raise HTTPException(409, "It changed. Please look again")
    if o.side == s: raise HTTPException(409, "The other side says yes to your offer")
    if o.until <= M.now_ms(): raise HTTPException(409, "The day of this offer has passed. Make a new one")
    if (db.scalar(select(func.count()).select_from(X).where(X.brief_id == br.id, X.status.in_(WORK))) or 0) >= br.slots: raise HTTPException(409, "All slots are filled")
    now = M.now_ms(); freeze(db, x, br, o.n, o.amount, o.what, o.until, *((o.at, now) if o.side == "brand" else (now, o.at))); K._set(x, "accepted")
    K._notice(db, x.creator_id if s == "brand" else br.owner_id, f"Agreed: {br.title}", x.agreement["text"]); audit(db, u.handle, "brief.agree", f"{aid} {o.n} {o.amount}"); db.commit(); return K.aj(x, db, u)


# ---------------------------------------------------------------- after the work
class RateIn(BaseModel): stars: int = Field(ge=1, le=5); words: str = Field("", max_length=500)
@router.post("/applications/{aid}/rate")
def rate(aid: str, b: RateIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    need(db, u); x, _br, s = _two(db, u, aid)
    if x.status not in ENDED: raise HTTPException(409, "Rate it when the work is accepted")
    if db.scalar(select(Rating.id).where(Rating.application_id == aid, Rating.side == s)): raise HTTPException(409, "You rated this already")
    check_words(b.words); db.add(Rating(application_id=aid, side=s, by_id=u.id, stars=b.stars, words=b.words.strip())); audit(db, u.handle, "brief.rate", f"{aid} {b.stars}"); db.commit(); return one(aid, u, db)

class DisputeIn(BaseModel): text: str = Field(min_length=10, max_length=2000)
@router.post("/applications/{aid}/dispute")
def dispute(aid: str, b: DisputeIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    """Asks our team. Always possible once something was agreed: also with the switch off, and after a block."""
    x, br = K._app(db, aid); s = side_of(u, x, br); text = b.text.strip()
    if not s: raise HTTPException(404, "Application not found")
    if x.status not in WORK: raise HTTPException(409, "Nothing was agreed here")
    if len(text) < 10: raise HTTPException(422, "Write a few words about what happened")
    if (t := ticket(db, x)) and t.status in D.OPEN_STATES: raise HTTPException(409, "Our team is looking at this one already")
    now = M.now_ms(); t = M.Ticket(code=new_code(db), reporter_id=u.id, category="complaint", target_type=KIND, target_id=aid, details=text, evidence=[], priority="normal", status="open", at=now, updated_at=now, history=[{"at": now, "status": "open", "public": "Our team looks at it and answers here."}])
    db.add(t); db.flush(); D._save_meta(db, t.id, {"module": "glow", "subject": f"Partnership: {br.title}"[:120], "department": D.route(db, "complaint", "glow", text)})
    audit(db, u.handle, "brief.dispute", f"{t.code} {aid}"); db.commit(); return one(aid, u, db)

def _pair(db: Session, aid: str) -> set[str]:
    x = db.get(K.Application, aid or ""); b = db.get(K.Brief, x.brief_id) if x else None; return {x.creator_id, b.owner_id} if b else set()
def _info(db: Session, aid: str) -> dict | None:
    x = db.get(K.Application, aid or ""); b = db.get(K.Brief, x.brief_id) if x else None
    return {"label": f"Partnership {b.title}: {(x.agreement or {}).get('text') or x.status}"[:700], "userId": b.owner_id} if b else None
register_target(KIND, others_only=True, keep=True, insiders=_pair, info=_info, visible=lambda db, u, aid: False)      # such a ticket begins only here


# ---------------------------------------------------------------- "Sponsored" on the post
def sponsored(db: Session, ids: list[str]) -> dict[str, str]:
    """Posts that were handed in for a brand -> the brand's name. Worked out from the work itself, so nobody can write it, change it or take it off."""
    X, B = K.Application, K.Brief
    return dict(db.execute(select(X.post_id, A.Advertiser.business_name).join(B, B.id == X.brief_id).join(A.Advertiser, A.Advertiser.id == B.advertiser_id).where(X.post_id.in_(ids), X.status.in_(("delivered", "fix", "verified", "paid")))).all()) if ids else {}


# ---------------------------------------------------------------- staff
class SetIn(BaseModel): review: bool | None = None; maxOpen: int | None = None; ratingDays: int | None = None; reason: str = Field(min_length=5, max_length=300)
@router.get("/admin/briefs/settings")
def read_settings(a: M.User = Depends(MOD), db: Session = Depends(get_db)): return {**settings(db), "numbers": {k: {"least": lo, "most": hi, "name": n} for k, (_, lo, hi, n) in NUMBERS.items()}}
@router.put("/admin/briefs/settings")
def save_settings(b: SetIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    v = {k: x for k, x in b.model_dump(exclude={"reason"}).items() if x is not None}
    for k, (_, lo, hi, n) in NUMBERS.items():
        if k in v and not lo <= v[k] <= hi: raise HTTPException(422, f"{n}: {lo} to {hi}")
    kv_put(db, NS, "all", {**{k: x for k, x in settings(db).items()}, **v}); audit(db, a.handle, "brief.settings", f"{v}: {b.reason}"[:300]); db.commit(); return read_settings(a, db)

def _waiting(db: Session, bid: str, a: M.User) -> K.Brief:
    b = K._brief(db, bid)
    if b.owner_id == a.id: raise HTTPException(403, "Somebody else must decide about your own campaign")
    if b.status != "review": raise HTTPException(409, "This campaign isn't waiting")
    return b
class AllowIn(BaseModel): reason: str = Field("", max_length=300)
@router.post("/admin/briefs/{bid}/allow")
def allow(bid: str, r: AllowIn | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    b = _waiting(db, bid, a); b.status, b.note = "open", ""; K._notice(db, b.owner_id, f"Your campaign is open: {b.title}"); audit(db, a.handle, "brief.allow", f"{bid} {r.reason.strip() if r else ''}".strip()[:300]); db.commit(); return K.bj(b, db)
@router.post("/admin/briefs/{bid}/refuse")
def refuse(bid: str, r: K.RemoveIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    b = _waiting(db, bid, a); b.status, b.note = "draft", r.reason.strip(); K._notice(db, b.owner_id, f"Your campaign needs a change: {b.title}", b.note); audit(db, a.handle, "brief.refuse", f"{bid} {b.note}"); db.commit(); return K.bj(b, db)
