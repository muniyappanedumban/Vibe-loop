"""Promotion Centre · unified promotion (owner spec §08 §10 §18 §19, contract §2 §3). One model for every admin-made
promotion: brand-labelled cards, banners and the full-screen launch item (channel "card"), and in-app messages — toasts,
banners, cards, popups (channel "inapp"). The older /promos (From LoopVib) and admin Boosts keep working; paid business
ads stay in Adworks (auction) and are not duplicated here.

States (12): draft · in_review · changes_requested · approved · scheduled · live · paused · on_hold · completed ·
rejected · stopped · archived. `scheduled` and `completed` are what a stored `live` reads as before its start and after
its end. draft → submit → in_review → approve (goes live; or {publish:false} → approved, then publish) | request_changes
| reject; live ⇄ paused; hold ⇄ release (returns to where it was held from); stop = Instant Stop; archive at the end.
Every content change (edit, rollback) is a new version, is recorded in promotion_versions and goes back to review; it
isn't served until approved again. The person who last changed the content can never review it (checked by user id).
Brands with assigned admins: only they (and the owner) create, change, submit, publish, pause or archive that brand's
promotions; review, hold/release and Instant Stop stay open to every marketing.write member.
Labels follow the brand: own brands run as essential/official/internal ("From LoopVib"); partner and external brands
only as external ("Partner") or commercial ("Sponsored") — never as "From LoopVib".

Serving: priority ladder essential > official > internal > external > commercial, then `priority`, then shown less today.
Location (ZoneLock): a listed country/state/PIN must match when we know the person's; when we don't, they still get it
unless `zone.strict` — then no known match, no serve (never falls back). Exclude lists always apply. Also honoured: the
kill switch and master switch, format switches, an archived brand, teens (no adultsOnly, no full-screen), adultsOnly
needs a known adult, a per-person daily cap, and the owner's non-skippable caps. Never in Hush; in-app messages in
Hush are non-commercial only.

Events: POST /promos/events (≤ 50 per batch, eventId dedupes). The server records every serve itself. A client event
counts only for a promotion served to that same person today or yesterday, on a device it was served to, at most
EVENT_CAP per type per day, and the endpoint is rate limited — so reach (accounts vs devices) can't be inflated."""
import datetime as dt
import hashlib
import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, Text, select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .brands import Brand
from .security import audit, current_user
from .perms import perm
from .ratelimit import ip_limit

router = APIRouter()
MKT = perm("marketing")
LADDER = {"essential": 0, "official": 1, "internal": 2, "external": 3, "commercial": 4}
OWN_CLASSES = ("essential", "official", "internal")
LABEL = {"essential": "From LoopVib", "official": "From LoopVib", "internal": "From LoopVib", "external": "Partner", "commercial": "Sponsored"}
SURFACES = ("home", "explore", "launch", "feed", "flicks", "blinks", "web")
CARD_EXTRA_SURFACES = ("search", "notifications", "header", "bottombar", "raji", "landing", "webapp", "adsmgr", "signin", "profile", "business")      # = promo_plus.NEW_SURFACES
SHOP_SURFACES = ("shophome", "shopkind", "shopsearch", "shoplist", "shopopen", "shopfoot", "shopside", "driverhome", "shophood", "shopstore", "shopbook", "lifthome", "storedesk")      # the shop's places (shop_banners.py): several at once, so they have their own address; = promo_plus.SHOP_SURFACES
SURFACES = SURFACES + CARD_EXTRA_SURFACES + SHOP_SURFACES
CARD_FORMATS = ("image", "video", "banner", "card", "text", "fullscreen", "story", "carousel", "shorts", "drift", "blink")  # what the model and the app can really render
INAPP_FORMATS = ("toast_top", "toast_bottom", "banner", "card", "popup", "fullscreen")
STATES = ("draft", "in_review", "changes_requested", "approved", "scheduled", "live", "paused", "on_hold", "completed", "rejected", "stopped", "archived")
EVENT_CAP = 20  # client events of one type, per promotion, per person, per day (= the highest per-person daily cap)
DEEP = r"^(?:loopvib|vibeloop)://open/[A-Za-z][A-Za-z0-9]*(\?[\w\-.%=&]*)?$"  # in-app links; same rule as the app


class Promotion(Base):
    __tablename__ = "promotions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("prm"))
    brand_id: Mapped[str] = mapped_column(String(40), index=True); channel: Mapped[str] = mapped_column(String(8), default="card")  # card | inapp
    klass: Mapped[str] = mapped_column(String(12), default="official"); priority: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(120)); text: Mapped[str] = mapped_column(Text, default="")
    format: Mapped[str] = mapped_column(String(14)); media: Mapped[dict | None] = mapped_column(JSON, nullable=True); cta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    style: Mapped[dict] = mapped_column(JSON, default=dict)  # inapp: colors, icon, durationSec, dismissible
    surfaces: Mapped[list] = mapped_column(JSON, default=list); screens: Mapped[list] = mapped_column(JSON, default=list); modules: Mapped[list] = mapped_column(JSON, default=list)
    segment: Mapped[dict] = mapped_column(JSON, default=dict); zone: Mapped[dict] = mapped_column(JSON, default=dict)
    skippable: Mapped[bool] = mapped_column(Boolean, default=True); skip_after_sec: Mapped[int] = mapped_column(Integer, default=0); max_sec: Mapped[int] = mapped_column(Integer, default=0)
    per_user_daily: Mapped[int] = mapped_column(Integer, default=3)
    start_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); end_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(18), default="draft", index=True); version: Mapped[int] = mapped_column(Integer, default=1)
    held_from: Mapped[str | None] = mapped_column(String(18), nullable=True)  # where a hold came from, so release can return there
    created_by: Mapped[str] = mapped_column(String(40)); created_handle: Mapped[str] = mapped_column(String(120))
    edited_by: Mapped[str] = mapped_column(String(40)); edited_handle: Mapped[str] = mapped_column(String(120))  # last person who changed the content
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True); reason: Mapped[str] = mapped_column(String(300), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class PromotionVersion(Base):
    __tablename__ = "promotion_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    promotion_id: Mapped[str] = mapped_column(String(40), index=True); version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(20)); snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    by: Mapped[str] = mapped_column(String(120)); by_id: Mapped[str] = mapped_column(String(40), default="")
    note: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class PromotionEvent(Base):
    __tablename__ = "promotion_events"
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    promotion_id: Mapped[str] = mapped_column(String(40), index=True); version: Mapped[int] = mapped_column(Integer, default=1)
    user_id: Mapped[str] = mapped_column(String(40), index=True); device_id: Mapped[str] = mapped_column(String(64), default="")
    type: Mapped[str] = mapped_column(String(10)); kind: Mapped[str] = mapped_column(String(8), default="card")
    day: Mapped[str] = mapped_column(String(10), index=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    place: Mapped[str | None] = mapped_column(String(16), nullable=True); platform: Mapped[str | None] = mapped_column(String(16), nullable=True)      # on the server's own "serve" rows


# ---------------- input ----------------
from .india_types import INCountry as Country, INState as StateCode   # R44 India only
Pin = Annotated[str, Field(pattern=r"^[1-9][0-9]{5}$")]
District = Annotated[str, Field(pattern=r"^[A-Z]{2}:[a-z0-9-]{1,80}$")]   # geo_india district id
Screen = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9]{0,39}$")]
Hex = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]

class Media(BaseModel): url: str = Field(max_length=300, pattern=r"^(https://\S+|/media/[\w.-]+)$"); kind: str = Field(pattern="^(image|video)$")
class Cta(BaseModel):
    label: str = Field(min_length=1, max_length=30); deepLink: str | None = Field(default=None, max_length=300, pattern=DEEP)
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$")
class Colors(BaseModel): fg: Hex; bg: Hex
from . import promo_plus as _PP  # noqa: E402
from .promo_report import SegDevice, Words  # noqa: E402
from .promo_plus import Frame, Billing, SegPlus  # noqa: E402  owner 15 Dec: admin promotions for own products
from .make_send import Repeat  # noqa: E402  make and send: where it goes besides the banner places, and how often
class Style(BaseModel):
    frames: list[Frame] = Field(default_factory=list, max_length=10); product: str | None = Field(default=None, max_length=40, pattern=r"^[a-z0-9_-]+$")
    forBrand: str | None = Field(default=None, max_length=40, pattern=r"^[A-Za-z0-9_]+$")      # another brand of ours this one shows (brand_cross.py): needs that brand's yes
    billing: Billing | None = None
    goal: str | None = Field(default=None, pattern="^(installs|awareness|visits|signups|features|views|launch|city|comeback|event|news)$")      # for our reports only
    note: str = Field(default="", max_length=200); words: dict[str, Words] = Field(default_factory=dict, max_length=23)      # small print; one version per language
    colors: Colors | None = None; icon: str | None = Field(default=None, max_length=30, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    durationSec: int = Field(default=5, ge=3, le=20); dismissible: bool = True
    subs: str = Field(default="", max_length=6000); yearly: bool = False; pages: list[str] = Field(default_factory=list, max_length=10)
    # the shop (shop_banners.py): which place, the kinds of goods and search words it belongs to, whose store and booking it is, its colour, and whether it moves
    slot: str | None = Field(default=None, max_length=40, pattern=r"^[a-z0-9_]+$"); kinds: list[str] = Field(default_factory=list, max_length=40); search: list[str] = Field(default_factory=list, max_length=10)
    store: str | None = Field(default=None, max_length=40); booking: str | None = Field(default=None, max_length=40); tone: str | None = Field(default=None, pattern="^[a-e]$"); moving: bool = False; to: list[str] = Field(default_factory=list, max_length=6); repeat: Repeat | None = None      # subtitles, one line each: "0:03 words"; the same days every year
class Seg(SegPlus, SegDevice):
    countries: list[Country] = Field(default_factory=list, max_length=50); includeTeens: bool = True; adultsOnly: bool = False
class Zone(BaseModel):
    strict: bool = False; states: list[StateCode] = Field(default_factory=list, max_length=60); pins: list[Pin] = Field(default_factory=list, max_length=2000)
    excludeStates: list[StateCode] = Field(default_factory=list, max_length=60); excludePins: list[Pin] = Field(default_factory=list, max_length=2000)
    # R90: districts (geo_india ids "TN:coimbatore"), include and exclude; a viewer's district comes from their PIN (or profile.district)
    districts: list[District] = Field(default_factory=list, max_length=800)
    excludeDistricts: list[District] = Field(default_factory=list, max_length=800)
    # Owner 13 Dec: admin-posted promotions on a drawn map area (circle + km, hexagon, polygon: map_shapes). Only while features.mapZones is ON;
    # a viewer is placed by their profile PIN's post-office location, and a promotion with areas is never shown to someone who cannot be placed.
    shapes: list[dict] = Field(default_factory=list, max_length=10)
class PromotionIn(BaseModel):
    brandId: str = Field(min_length=1, max_length=40); channel: str = Field(default="card", pattern="^(card|inapp)$")
    klass: str = Field(default="official", pattern="^(essential|official|internal|external|commercial)$"); priority: int = Field(default=0, ge=-100, le=1000)
    title: str = Field(min_length=1, max_length=120); text: str = Field(default="", max_length=1000); format: str = Field(max_length=14)
    media: Media | None = None; cta: Cta | None = None; style: Style = Field(default_factory=Style)
    surfaces: list[str] = Field(default_factory=list, max_length=18); screens: list[Screen] = Field(default_factory=list, max_length=30)
    modules: list[str] = Field(default_factory=lambda: ["glow"], max_length=2)
    segment: Seg = Field(default_factory=Seg); zone: Zone = Field(default_factory=Zone)
    skippable: bool = True; skipAfterSec: int = Field(default=5, ge=0, le=30); maxSec: int = Field(default=0, ge=0, le=60)
    mandatoryReason: str = Field(default="", max_length=300)      # gap L1554: why people can't skip it; asked of every non-skippable promotion
    perUserDaily: int = Field(default=3, ge=1, le=EVENT_CAP); startAt: int | None = Field(default=None, ge=0); endAt: int | None = Field(default=None, ge=0)

def _lum(c: str) -> float:
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4  # noqa: E731
    r, g, b = (f(int(c[i:i + 2], 16) / 255) for i in (1, 3, 5)); return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two #RRGGBB colours (1–21)."""
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True); return (hi + 0.05) / (lo + 0.05)

def _bad(msg: str): raise HTTPException(400, msg)

def _validate(db: Session, b: PromotionIn) -> Brand:
    br = db.get(Brand, b.brandId)
    if not br or br.status != "active": _bad("Pick an active brand")
    if br.ownership == "own" and b.klass not in OWN_CLASSES: _bad("Own brands run as essential, official or internal — not as partner or sponsored")
    if b.klass not in OWN_CLASSES:   # ONE LIST 1554: a paid or partner promotion never reads like a notice from us (title, text, button, brand name)
        from .system_voice import impersonates
        if (w := impersonates(b.title, b.text, b.cta.label if b.cta else None, br.name if br else None)):
            _bad(f"A partner or sponsored promotion can't read like a LoopVib notice (found “{w}”)")
    if br.ownership != "own" and b.klass in OWN_CLASSES: _bad("Partner and external brands run as external (labelled Partner) or commercial (labelled Sponsored), never as “From LoopVib”")
    if b.cta and not (b.cta.deepLink or b.cta.url): _bad("The button needs a link: an in-app link (vibeloop://open/…) or an https address")
    if b.cta:
        from .safe_links import need
        need(db, b.cta.deepLink, b.cta.url)
    if b.startAt and b.endAt and b.endAt <= b.startAt: _bad("endAt must be after startAt")
    from . import map_shapes as _MS
    for sh in b.zone.shapes:
        if (why := _MS.validate(sh)): _bad(f"Map area: {why}")
    if b.zone.shapes and not _MS.is_on(__import__("app.config_resolver", fromlist=["layers"]).layers(db)): _bad("Drawn map areas are switched off (Drawn map areas switch)")
    if b.zone.strict and not (b.zone.states or b.zone.pins or b.zone.districts or b.segment.countries): _bad("Strict location needs countries, states, districts or PINs to match")
    from .brand_cross import validate as _cross; _cross(db, b)
    from . import promo_plus as _PP
    if b.channel == "card": _PP.validate(db, b); from .make_send import validate as _ms; _ms(db, b)
    elif b.style.to or b.style.repeat: _bad("Messages inside the app are shown, not sent")
    if b.channel == "card":
        if b.format not in CARD_FORMATS: _bad(f"format: {', '.join(CARD_FORMATS)}")
        if any(m != "glow" for m in b.modules): _bad("Promotion cards run in Glow only — Hush stays ad-free")
        if not b.surfaces and not set(b.style.to) - {"shown"} or any(s not in SURFACES for s in b.surfaces): _bad(f"surfaces: {', '.join(SURFACES)}")
        if (b.format == "fullscreen") != (len(full := set(b.surfaces) & {"launch", "shopopen"}) == 1) or (full and len(set(b.surfaces)) > 1):
            _bad("Full-screen promotions run on the launch surface only, and launch takes only full-screen promotions")      # the shop's opening is the second such place
        if b.format in ("image", "video") and (not b.media or b.media.kind != b.format): _bad(f"A {b.format} promotion needs {b.format} media")
        if b.format == "fullscreen" and not b.media: _bad("A full-screen promotion needs an image or a video")
        if b.format == "text" and b.media: _bad("A text promotion has no media")
        if not b.skippable and (b.format != "fullscreen" or not 1 <= b.maxSec <= 6): _bad("Only a full-screen promotion can be non-skippable, for 1–6 seconds (owner cap)")
        if not b.skippable and len(b.mandatoryReason.strip()) < 10: _bad("Say why people can't skip this one (at least 10 characters): it is kept with the promotion and shown to reviewers")
    else:
        if b.format not in INAPP_FORMATS: _bad(f"format: {', '.join(INAPP_FORMATS)}")
        if not b.modules or any(m not in ("glow", "hush") for m in b.modules): _bad("modules: glow, hush (at least one)")
        if not b.text.strip(): _bad("An in-app message needs text")
        if b.media: _bad("In-app messages don't carry media")
        if not b.skippable: _bad("Only a full-screen promotion can be non-skippable")
        if b.klass not in OWN_CLASSES:
            if "hush" in b.modules: _bad("Hush stays ad-free — only LoopVib's own non-commercial messages can show there")
            if b.format in ("popup", "fullscreen"): _bad("Partner and sponsored in-app messages are toasts, banners or cards — the full-screen slot for them is the launch promotion")
        if not b.style.dismissible and (b.format in ("popup", "fullscreen") or b.klass not in OWN_CLASSES): _bad("This message must stay dismissible")
        if b.style.colors and contrast(b.style.colors.fg, b.style.colors.bg) < 4.5:
            _bad(f"Text and background colours are too close to read ({contrast(b.style.colors.fg, b.style.colors.bg):.1f}:1 — at least 4.5:1 is needed)")
    return br

def can_manage(a: M.User, br: Brand | None) -> bool:
    return a.role == "owner" or br is None or not (br.admins or []) or a.id in br.admins

def _manage(db: Session, a: M.User, brand_id: str):
    if not can_manage(a, db.get(Brand, brand_id)): raise HTTPException(403, "Only this brand's assigned admins can create or change its promotions")

def _apply(p: Promotion, b: PromotionIn, a: M.User):
    card = b.channel == "card"
    p.brand_id, p.channel, p.klass, p.priority, p.title, p.text, p.format = b.brandId, b.channel, b.klass, b.priority, b.title.strip(), b.text.strip(), b.format
    p.media = b.media.model_dump() if b.media else None; p.cta = b.cta.model_dump(exclude_none=True) if b.cta else None
    plus = {k: v for k, v in b.style.model_dump(exclude_none=True).items() if k in ("frames", "product", "forBrand", "billing", "goal", "note", "words", "subs", "yearly", "pages", "slot", "kinds", "search", "store", "booking", "tone", "moving", "to", "repeat") and v}
    p.style = ({"mandatoryReason": b.mandatoryReason.strip()} if not b.skippable else {}) | plus if card else b.style.model_dump(exclude_none=True)
    p.surfaces, p.screens, p.modules = (sorted(set(b.surfaces)), [], ["glow"]) if card else ([], list(dict.fromkeys(b.screens)), sorted(set(b.modules)))
    p.segment = {"countries": sorted({c.upper() for c in b.segment.countries}), "adultsOnly": b.segment.adultsOnly, "includeTeens": b.segment.includeTeens and not b.segment.adultsOnly, **{k: v for k, v in b.segment.model_dump().items() if (k in SegPlus.model_fields or k in SegDevice.model_fields) and v and v not in ("all", "everyone")}}
    up = lambda xs: sorted({x.upper() for x in xs})  # noqa: E731
    p.zone = {"strict": b.zone.strict, "states": up(b.zone.states), "pins": sorted(set(b.zone.pins)), "excludeStates": up(b.zone.excludeStates), "excludePins": sorted(set(b.zone.excludePins)),
              "districts": sorted(set(b.zone.districts)), "excludeDistricts": sorted(set(b.zone.excludeDistricts)), **({"shapes": b.zone.shapes} if b.zone.shapes else {})}
    full = card and b.format == "fullscreen"
    p.skippable, p.skip_after_sec, p.max_sec = b.skippable, (b.skipAfterSec if full else 0), (b.maxSec if full else 0)
    p.per_user_daily, p.start_at, p.end_at = b.perUserDaily, b.startAt, b.endAt
    p.edited_by, p.edited_handle, p.updated_at = a.id, a.handle, M.now_ms()

FIELDS = ("brand_id", "channel", "klass", "priority", "title", "text", "format", "media", "cta", "style", "surfaces", "screens", "modules", "segment", "zone",
          "skippable", "skip_after_sec", "max_sec", "per_user_daily", "start_at", "end_at")
def snap(p: Promotion) -> dict: return {f: getattr(p, f) for f in FIELDS}

def _as_input(p: Promotion) -> PromotionIn:
    return PromotionIn(brandId=p.brand_id, channel=p.channel, klass=p.klass, priority=p.priority, title=p.title, text=p.text, format=p.format, media=p.media, cta=p.cta,
                       style={k: v for k, v in (p.style or {}).items() if k != "mandatoryReason"}, surfaces=p.surfaces or [], screens=p.screens or [], modules=p.modules or ["glow"], segment=p.segment or {}, zone=p.zone or {},
                       skippable=p.skippable, skipAfterSec=p.skip_after_sec, maxSec=p.max_sec, perUserDaily=p.per_user_daily, startAt=p.start_at, endAt=p.end_at,
                       mandatoryReason=(p.style or {}).get("mandatoryReason") or ("(kept from before the reason was asked)" if not p.skippable else ""))

def _recheck(db: Session, p: Promotion):
    """Before anything goes (back) live: the stored content must still pass today's rules — the brand may have been
    archived or changed since it was written, and a rolled-back version may predate a rule."""
    try: _validate(db, _as_input(p))
    except ValidationError as e: raise HTTPException(409, f"This version no longer passes the rules — edit it first ({e.errors()[0].get('msg', 'invalid')})")  # noqa: B904
    except HTTPException as e: raise HTTPException(409, f"This version no longer passes the rules — edit it first ({e.detail})")  # noqa: B904

def effective(p: Promotion, now: int | None = None) -> str:
    now = now or M.now_ms()
    if p.status == "live":
        a, z = _PP.window(p, now)
        if z and z <= now: return "completed"
        return "live" if not a or a <= now else "scheduled"
    return p.status

def pj(p: Promotion, a: M.User | None = None) -> dict:
    d = {"id": p.id, "brandId": p.brand_id, "channel": p.channel, "klass": p.klass, "priority": p.priority, "title": p.title, "text": p.text, "format": p.format,
         "media": p.media, "cta": p.cta, "style": p.style, "surfaces": p.surfaces, "screens": p.screens, "modules": p.modules, "segment": p.segment, "zone": p.zone,
         "skippable": p.skippable, "skipAfterSec": p.skip_after_sec, "maxSec": p.max_sec, "perUserDaily": p.per_user_daily, "startAt": p.start_at, "endAt": p.end_at,
         "status": effective(p), "version": p.version, "label": LABEL[p.klass], "createdBy": p.created_handle, "editedBy": p.edited_handle, "reviewer": p.reviewer, "reason": p.reason,
         "heldFrom": p.held_from, "at": p.at, "updatedAt": p.updated_at}
    if a is not None: d["mine"] = p.edited_by == a.id  # you can't review what you last changed
    return d

def _log(db: Session, p: Promotion, action: str, a: M.User, note: str = ""):
    db.add(PromotionVersion(promotion_id=p.id, version=p.version, action=action, snapshot=snap(p), by=a.handle, by_id=a.id, note=note[:300]))
    audit(db, a.handle, f"promotion.{action}", f"{p.id} v{p.version} {p.title} {note}"[:300])

def _get(db: Session, pid: str) -> Promotion:
    p = db.get(Promotion, pid, with_for_update=True)
    if not p: raise HTTPException(404, "Promotion not found")
    return p


# ---------------- admin ----------------
@router.get("/admin/promotions")
def list_p(status: str | None = None, brandId: str | None = None, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    q = select(Promotion).order_by(Promotion.updated_at.desc()).limit(500)
    if brandId: q = q.where(Promotion.brand_id == brandId)
    from .make_send import binned; away = binned(db)
    from .promo_link_check import bad; dead = bad(db)
    rows = [{**pj(p, a), **({"linkProblem": w} if (w := dead(p)) else {})} for p in db.scalars(q) if p.id not in away]
    return [r for r in rows if not status or r["status"] == status]

@router.post("/admin/promotions")
def create(b: PromotionIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    br = _validate(db, b)
    if not can_manage(a, br): raise HTTPException(403, "Only this brand's assigned admins can create or change its promotions")
    from .make_send import may; may(db, a, "create", b.zone.model_dump())
    p = Promotion(created_by=a.id, created_handle=a.handle); _apply(p, b, a); db.add(p); db.flush(); _log(db, p, "create", a); db.commit(); return pj(p, a)

class PromotionEdit(PromotionIn): version: int | None = Field(default=None, ge=1)      # the version the editor opened

@router.put("/admin/promotions/{pid}")
def edit(pid: str, b: PromotionEdit, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if p.status in ("archived", "on_hold"): raise HTTPException(409, "Release the hold before editing" if p.status == "on_hold" else "Archived promotions can't be edited")
    _manage(db, a, p.brand_id)
    if b.version is not None and b.version != p.version: raise HTTPException(409, f"{p.edited_handle or p.created_handle} changed this promotion meanwhile. Open it again, so their change isn't lost")
    br = _validate(db, b)
    if not can_manage(a, br): raise HTTPException(403, "Only this brand's assigned admins can create or change its promotions")
    from .make_send import may; may(db, a, "edit", p.zone); may(db, a, "edit", b.zone.model_dump())
    _apply(p, b, a); p.version += 1
    if p.status not in ("draft", "changes_requested"): p.status = "in_review"  # anything approved goes back to review and isn't served meanwhile
    p.reviewer, p.reason = None, ""; _log(db, p, "edit", a); db.commit(); return pj(p, a)

class ActIn(BaseModel):
    reason: str = Field(default="", max_length=300); version: int | None = Field(default=None, ge=1); publish: bool = True

TRANSITIONS = {  # action: (from — as it reads now, to — as stored)
    "submit": (("draft", "changes_requested"), "in_review"),
    "approve": (("in_review",), "live"), "request_changes": (("in_review",), "changes_requested"), "reject": (("in_review",), "rejected"),
    "publish": (("approved",), "live"),
    "pause": (("live", "scheduled"), "paused"), "resume": (("paused",), "live"),
    "hold": (("live", "scheduled", "paused", "approved"), "on_hold"), "release": (("on_hold",), "live"),
    "stop": (("live", "scheduled", "paused", "on_hold", "in_review", "approved"), "stopped"),
    "archive": (("completed", "rejected", "stopped", "draft", "changes_requested"), "archived"),
}
REVIEW = ("approve", "request_changes", "reject")
NEEDS_REASON = ("request_changes", "reject", "hold", "stop")
BRAND_ACTIONS = ("submit", "publish", "pause", "resume", "archive")

@router.post("/admin/promotions/{pid}/rollback")
def rollback(pid: str, b: ActIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if p.status in ("archived", "on_hold"): raise HTTPException(409, "Release the hold before rolling back" if p.status == "on_hold" else "Archived promotions can't be changed")
    _manage(db, a, p.brand_id); from .make_send import may; may(db, a, "rollback", p.zone)
    v = db.scalar(select(PromotionVersion).where(PromotionVersion.promotion_id == pid, PromotionVersion.version == (b.version or 0)).order_by(PromotionVersion.id.desc()).limit(1))
    if not v or b.version == p.version: raise HTTPException(404, "Pick an earlier version")
    for f in FIELDS:
        if f in v.snapshot: setattr(p, f, v.snapshot[f])
    _manage(db, a, p.brand_id)  # the restored version may belong to another brand
    p.version += 1; p.reviewer, p.reason, p.updated_at = None, "", M.now_ms()
    p.edited_by, p.edited_handle = a.id, a.handle  # a rollback is a content change: whoever does it can't be the reviewer
    if p.status not in ("draft", "changes_requested"): p.status = "in_review"
    _log(db, p, "rollback", a, f"to v{b.version}"); db.commit(); return pj(p, a)

@router.post("/admin/promotions/{pid}/{action}")
def act(pid: str, action: str, b: ActIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    if action not in TRANSITIONS: raise HTTPException(404, "Unknown action")
    p = _get(db, pid); frm, to = TRANSITIONS[action]; cur = effective(p)
    if cur not in frm: raise HTTPException(409, f"Can't {action.replace('_', ' ')} a promotion that is {cur.replace('_', ' ')}")
    if action in BRAND_ACTIONS: _manage(db, a, p.brand_id)
    from . import make_send as _MS; _MS.may(db, a, action, p.zone)
    if action in REVIEW:
        if p.edited_by == a.id: raise HTTPException(403, "Someone other than the person who last changed it must review it")
        if action == "approve": _MS.second_person(p, a)
        p.reviewer = a.handle
    if action in NEEDS_REASON and len(b.reason.strip()) < 3: raise HTTPException(400, "Give a reason")
    if action == "approve" and not b.publish: to = "approved"
    if action == "hold": p.held_from = "live" if cur in ("live", "scheduled") else cur
    if action == "release": to, p.held_from = (p.held_from if p.held_from in ("paused", "approved") else "live"), None
    if to == "live" or action == "approve":
        _recheck(db, p)
        if to in ("live", "scheduled") and isinstance(p.media, dict):
            from .media_publish import goes_live
            url = p.media.get("url"); mf = db.get(M.MediaFile, url[7:].split(".")[0]) if isinstance(url, str) and url.startswith("/media/") else None
            goes_live(db, url, mf.owner_id if mf and mf.owner_id in (p.created_by, p.edited_by) else (p.edited_by or ""), "The promotion's media")      # the file of whoever made the content
    p.status, p.reason, p.updated_at = to, b.reason.strip()[:300], M.now_ms()
    if action in ("stop", "archive"): _MS.take_back(db, p)
    _log(db, p, action, a, b.reason.strip()); db.commit(); return pj(p, a)

@router.get("/admin/promotions/{pid}/versions")
def versions(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    return [{"version": v.version, "action": v.action, "by": v.by, "note": v.note, "at": v.at, "snapshot": v.snapshot}
            for v in db.scalars(select(PromotionVersion).where(PromotionVersion.promotion_id == pid).order_by(PromotionVersion.id))]

@router.get("/admin/promotions/{pid}/reach")
def reach(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Reach Verification (spec §16): per event type, how many events, distinct accounts and distinct devices."""
    rows = db.execute(select(PromotionEvent.type, func.count(), func.count(func.distinct(PromotionEvent.user_id)), func.count(func.distinct(PromotionEvent.device_id)))
                      .where(PromotionEvent.promotion_id == pid).group_by(PromotionEvent.type)).all()
    people = lambda *t: db.scalar(select(func.count(func.distinct(PromotionEvent.user_id))).where(PromotionEvent.promotion_id == pid, PromotionEvent.type.in_(t))) or 0  # noqa: E731
    return {"promotionId": pid, "people": {"offered": people("serve"), "drawn": people("render"), "seen": people("view2s", "complete")}, "byType": {t: {"events": n, "accounts": acc, "devices": dev} for t, n, acc, dev in rows},
            "note": "serve = the server offered it (recorded by the server) · render = the app drew it · view2s / complete = seen · w5 = another 5 s of video watched (EM-16-052; watch time = w5 × 5 s, a lower bound, capped per person per day) · click = acted. "
                    "Measured, not estimated: app events count only for a promotion served to that person, on a device it was served to."}


# ---------------- serving ----------------
def _day(ms: int) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

from .india_states import hit

def district_of(u) -> str:
    """The viewer's district id: profile.district if set, else looked up from their PIN (geo_india). "" when unknown."""
    p = (getattr(u, "profile", None) or {})
    if p.get("district"): return str(p["district"])
    pin = str(p.get("pin") or "")
    if not pin: return ""
    from sqlalchemy.orm import object_session
    db = object_session(u)
    if db is None: return ""
    k = ("geo_district", pin)
    if k not in db.info:
        from .geo_india import GeoPin
        g = db.get(GeoPin, pin); db.info[k] = g.district_id if g else ""
    return db.info[k]


def _in_shapes(db: Session, shapes: list, pin: str, memo: dict) -> bool:
    """A promotion with drawn areas: shown only while the switch is ON and the viewer's PIN lies inside one of them (fails closed)."""
    from . import map_shapes as MS, config_resolver as R
    if "on" not in memo: memo["on"] = MS.is_on(R.layers(db)); memo["pt"] = MS.pin_point(db, pin) if memo["on"] and pin else None
    pt = memo["pt"]
    return bool(memo["on"] and pt and any(MS.validate(s) is None and MS.contains(s, pt[0], pt[1]) for s in shapes))

def _zone_ok(z: dict, countries: set, country: str, state: str, pin: str, district: str = "") -> bool:
    if hit(state, z.get("excludeStates")): return False
    if pin and pin in (z.get("excludePins") or []): return False
    if district and district in (z.get("excludeDistricts") or []): return False
    strict = bool(z.get("strict"))
    if countries:
        if country:
            if country not in countries: return False
        elif strict: return False
    inc_s, inc_p, inc_d = z.get("states") or [], z.get("pins") or [], z.get("districts") or []
    if inc_s or inc_p or inc_d:
        if state or pin or district:
            if not (hit(state, inc_s) or (pin and pin in inc_p) or (district and district in inc_d)): return False
        elif strict: return False  # strict: nothing known to match → never served
    return True

def candidates(db: Session, u: M.User, channel: str, state: str, pin: str, surface: str | None = None, screen: str | None = None, module: str = "glow", platform: str = "", installed: str | dict = "", device: str = "", version: str = "", district: str = "") -> list[Promotion]:
    from .promo_settings import settings as promo_settings
    s = promo_settings(db)
    from .first_release import no_ads
    if no_ads() or not s["enabled"] or s["killedAt"]: return []
    now = M.now_ms(); day = _day(now)
    rows = [p for p in db.scalars(select(Promotion).where(Promotion.channel == channel, Promotion.status == "live")) if effective(p, now) == "live"]
    if channel == "card": rows = [p for p in rows if surface in (p.surfaces or [])]
    else: rows = [p for p in rows if module in (p.modules or []) and (not p.screens or screen in p.screens)]
    if not rows: return []  # the usual case stops here: two small reads
    from .adult import is_known_adult
    prof = u.profile or {}; teen = bool(prof.get("teen")); adult = is_known_adult(u)
    country = (prof.get("country") or "").upper()
    brands_ok = set(db.scalars(select(Brand.id).where(Brand.id.in_({p.brand_id for p in rows}), Brand.status == "active")))
    # cards: capped by how often the server showed it; in-app: by how often the app really drew it (it is offered on every screen change)
    counts = dict(db.execute(select(PromotionEvent.promotion_id, func.count()).where(
        PromotionEvent.user_id == u.id, PromotionEvent.day == day, PromotionEvent.promotion_id.in_([p.id for p in rows]),
        PromotionEvent.type == ("serve" if channel == "card" else "render")).group_by(PromotionEvent.promotion_id)).all())
    nonskip_today = None; out = []; _pt: dict = {}; _tot: dict = {}; _bc: dict = {}
    from .brand_cross import may_run
    from .make_send import over_limit, people_ids; enough = over_limit(db, u, rows) if channel == "card" else set()
    from . import promo_plus as _PP, promo_report as _PR      # the viewer's point, looked up at most once and only if a promotion has drawn areas
    for p in rows:
        if p.brand_id not in brands_ok or not s["formats"].get("toast" if p.format.startswith("toast") else p.format, True): continue
        if not _PP.place_on(s, surface) or not _PP.audience_ok(db, s, p, u, platform, now, _tot, installed): continue
        if not may_run(db, p, _bc): continue      # it shows another brand of ours that has not said yes (any more)
        seg = p.segment or {}
        if p.id in enough or seg.get("people", "everyone") != "everyone" and not people_ids(db, seg["people"], [u.id]): continue
        if _PR.rules(seg) and not _PR.audience_ok(db, seg, u, device, version): continue
        if seg.get("adultsOnly") and not adult: continue  # needs a known adult, like business ads
        if teen and not seg.get("includeTeens", True): continue
        if not adult and (p.format == "fullscreen" or not p.skippable): continue   # what fills the screen or can't be skipped needs a known adult
        if not _zone_ok(p.zone or {}, set(seg.get("countries") or []), country, state, pin, district or district_of(u)): continue      # the shop sends the place the person shops for
        if (p.zone or {}).get("shapes") and not _in_shapes(db, p.zone["shapes"], str(prof.get("pin") or "") or pin, _pt): continue      # the PIN on the profile; else the one the app sent
        from . import rji_match
        if not rji_match.audience_ok(db, p, u): continue      # R192: a matched audience (hashed phone numbers, floored) only narrows reach
        if counts.get(p.id, 0) >= p.per_user_daily: continue
        if not p.skippable:
            if not s["nonSkippable"] or p.max_sec > s["maxNonSkipSec"]: continue
            if nonskip_today is None:
                nonskip_today = db.scalar(select(func.count()).select_from(PromotionEvent).where(PromotionEvent.user_id == u.id, PromotionEvent.day == day,
                                                                                               PromotionEvent.type == "serve", PromotionEvent.kind == "nonskip")) or 0
            if nonskip_today >= s["nonSkipDailyCap"]: continue
        out.append(p)
    return sorted(out, key=lambda p: (LADDER[p.klass], -p.priority, counts.get(p.id, 0), p.at))

def _record_serve(db: Session, u: M.User, p: Promotion, device: str, place: str | None = None, platform: str | None = None):
    now = M.now_ms(); row = {"promotion_id": p.id, "version": p.version, "user_id": u.id, "device_id": device, "type": "serve", "day": _day(now), "at": now, "place": place or None, "platform": platform or None}
    if p.channel == "inapp":  # offered on every screen change: one row per person, device and day keeps the table bounded
        eid = "srv_" + hashlib.sha256(f"{p.id}:{u.id}:{device}:{row['day']}".encode()).hexdigest()[:40]
        db.execute(pg_insert(PromotionEvent).values(event_id=eid, kind="inapp", **row).on_conflict_do_nothing(index_elements=["event_id"]))
    else:
        db.add(PromotionEvent(event_id="srv_" + uuid.uuid4().hex, kind="card" if p.skippable else "nonskip", **row))

@router.get("/promos/slot")
def slot(surface: str = Query(..., pattern="^(" + "|".join(SURFACES) + ")$"), platform: str = Query("", pattern="^(android|ios|web)?$"), installed: str = Query("", pattern="^(yes|no)?$"), device: str = Query("", pattern="^(phone|tablet|desktop)?$"), version: str = Header("", alias="X-App-Version", max_length=20), state: str = Query("", pattern=r"^[A-Za-z]{0,4}$"), pin: str = Query("", pattern=r"^(\d{6})?$"),
         has: str = Query("", max_length=200, pattern=r"^[a-z0-9_,-]*$"), lacks: str = Query("", max_length=200, pattern=r"^[a-z0-9_,-]*$"), deviceId: str = Query("", max_length=64), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    inst = _PP.phone_apps(db, u, has, lacks) or installed
    c = candidates(db, u, "card", (state or u.state or "").upper(), pin, surface=surface, platform=platform, installed=inst, device=device, version=version)
    if not c: return {"item": None, "reason": "nothing eligible"}
    p = c[0]; br = db.get(Brand, p.brand_id); _record_serve(db, u, p, deviceId, surface, f"{platform} {device}".strip())
    if isinstance(inst, dict): installed = inst.get((p.style or {}).get("product") or "", "")
    if installed and (p.style or {}).get("product"):      # one row per person, promotion and answer
        db.execute(pg_insert(PromotionEvent).values(event_id="srv_" + hashlib.sha256(f"{p.id}:{u.id}:{installed}".encode()).hexdigest()[:40], promotion_id=p.id, version=p.version, user_id=u.id,
                                                    device_id=deviceId, type="inst_" + installed, kind="card", day=_day(M.now_ms()), at=M.now_ms()).on_conflict_do_nothing(index_elements=["event_id"]))
    item = item_json(db, p, br, u); db.commit()
    return {"item": item, "reason": "ladder"}

def item_json(db: Session, p: Promotion, br: Brand, u: M.User) -> dict:
    from .promo_report import words
    from . import promo_link_check as _PLC      # a button whose page is gone is left out
    w = words(p, (u.profile or {}).get("lang") or "en"); label = LABEL[p.klass]
    return {"id": p.id, "version": p.version, "brand": {"id": br.id, "name": br.name, "logo": br.logo_url, "verified": br.verified},
                     "label": label, "labelText": label if p.klass in OWN_CLASSES else f"{label} · {br.name}",
                     "format": p.format, "title": w["title"], "text": w["text"], "media": p.media, "cta": None if _PLC.bad(db)(p) else w["cta"], **({"note": w["note"]} if w["note"] else {}), "skippable": p.skippable,
                     "skipAfterSec": p.skip_after_sec, "maxSec": p.max_sec, "priority": p.klass, **_PP.card_extra(db, p), **_PP.subs_of(p, (u.profile or {}).get("lang") or "en")}

@router.get("/public/promos/web", dependencies=[Depends(ip_limit("web_promo"))])
def mirror(place: str = Query("web", pattern="^(web|landing|webapp|adsmgr|signin)$"), page: str = Query("home", pattern="^(" + "|".join(_PP.SITE_PAGES) + ")$"), db: Session = Depends(get_db)):
    """Campaign Mirror (41 decisions #32; features.campaignMirror, OFF): a live campaign whose places include "web" is also shown on the
    public site, never in Hush. The visitor is unknown and may be a child, so a campaign with any audience, age or area rule, one that
    can't be skipped, or one whose button only opens the app isn't given. Nothing about the visitor is read, stored or counted. place (owner 15 Dec): which public page asks; each has its own switch, and sign-in takes our own promotions only."""
    from .realtime import feature
    from .promo_settings import live, settings as promo_settings
    if feature(db, None, "campaignMirror") is not True: raise HTTPException(404, "Not found")
    if not live(db) or (page == "local" and feature(db, None, "madeInDharmapuri") is not True): return {"item": None}      # idea 12 has its own switch
    s = promo_settings(db); now = M.now_ms(); ok = []; _bc: dict = {}
    from .brand_cross import may_run
    if not _PP.place_on(s, place): return {"item": None}
    from .rji_match import NS as MATCH
    r = db.get(M.KV, (MATCH, "audiences")); matched = set(((r.value if r else None) or {}).get("ids") or [])      # made for a matched audience: never public
    for p in db.scalars(select(Promotion).where(Promotion.channel == "card", Promotion.status == "live")):
        seg = p.segment or {}; z = p.zone or {}
        if p.id in matched or place not in (p.surfaces or []) or not _PP.public_ok(s, p, now) or effective(p, now) != "live" or not p.skippable or not s["formats"].get(p.format, True): continue
        if page not in ((p.style or {}).get("pages") or ["home"]): continue      # which page of the public website; none named = its front page, as before
        if seg.get("countries") or seg.get("adultsOnly") or not seg.get("includeTeens", True) or any(v for k, v in seg.items() if k not in ("countries", "adultsOnly", "includeTeens", "days", "hours")): continue
        if any(v for k, v in z.items() if k != "strict"): continue
        if p.cta and not str(p.cta.get("url") or "").startswith("https://"): continue
        br = db.get(Brand, p.brand_id)
        if br and br.status == "active" and may_run(db, p, _bc): ok.append((p, br))
    if not ok: return {"item": None}
    from .promo_link_check import bad
    dead = bad(db); ok.sort(key=lambda x: (LADDER[x[0].klass], -x[0].priority, x[0].at)); items = [_mirrored(p, br, dead(p)) for p, br in ok[:MOST_ITEMS]]
    return {"item": items[0], "items": items}      # items: every one that is on, in the order staff gave (owner 17 Dec); item stays for the apps that show one

MOST_ITEMS = 30
def _mirrored(p: Promotion, br: Brand, dead: str | None) -> dict:
    """What a public page gets. A dead or refused address: the banner stays, nothing to tap."""
    label = LABEL[p.klass]
    return {"id": p.id, "brand": br.name, "label": label if p.klass in OWN_CLASSES else f"{label} · {br.name}", "title": p.title, "text": p.text, **({"note": p.style["note"]} if (p.style or {}).get("note") else {}),
                     "cta": {"label": p.cta["label"], "url": p.cta["url"]} if p.cta and not dead else None, "format": p.format, "media": p.media, "frames": [f for f in (p.style or {}).get("frames") or [] if not f.get("ctaUrl") or f["ctaUrl"].startswith("https://")]}

@router.get("/inapp/messages")
def inapp(screen: str = Query(..., max_length=60), module: str = Query("glow", pattern="^(glow|hush)$"), deviceId: str = Query("", max_length=64),
          u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = candidates(db, u, "inapp", (u.state or "").upper(), "", screen=screen, module=module)[:3]
    if not c: return []
    for p in c: _record_serve(db, u, p, deviceId)
    db.commit()
    out = []
    for p in c:
        try: st = Style(**(p.style or {}))
        except ValidationError: st = Style()  # never let one bad stored style break the endpoint
        out.append({"id": p.id, "version": p.version, "kind": p.format, "title": p.title, "text": p.text, "colors": st.colors.model_dump() if st.colors else None, "icon": st.icon,
                    "brandId": p.brand_id, "cta": p.cta, "durationSec": st.durationSec, "dismissible": st.dismissible, "priority": p.klass, "commercial": p.klass not in OWN_CLASSES})
    return out

class Ev(BaseModel):
    eventId: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_.:\-]+$"); promoId: str = Field(max_length=40); version: int = Field(default=1, ge=1)
    type: str = Field(pattern="^(serve|render|view2s|w5|click|visit|swipe|skip|hide|report|complete|close|dismiss)$"); at: int | None = None
    deviceId: str = Field(default="", max_length=64); kind: str = Field(default="card", pattern="^(card|inapp)$")
class EvIn(BaseModel): events: list[Ev] = Field(min_length=1, max_length=50)

@router.post("/promos/events")
def events(b: EvIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("promo_event", u.id, client_ip(req))
    now = M.now_ms(); today = _day(now); ids = {e.promoId for e in b.events}
    served: dict[str, set] = {}  # promotion → devices it was served to, for this person, today or yesterday
    for pid, dev in db.execute(select(PromotionEvent.promotion_id, PromotionEvent.device_id).where(
            PromotionEvent.user_id == u.id, PromotionEvent.type == "serve", PromotionEvent.promotion_id.in_(ids), PromotionEvent.day.in_((today, _day(now - 86_400_000))))).all():
        served.setdefault(pid, set()).add(dev)
    have = {(pid, t): n for pid, t, n in db.execute(select(PromotionEvent.promotion_id, PromotionEvent.type, func.count()).where(
        PromotionEvent.user_id == u.id, PromotionEvent.day == today, PromotionEvent.promotion_id.in_(ids), PromotionEvent.type != "serve")
        .group_by(PromotionEvent.promotion_id, PromotionEvent.type)).all()} if served else {}
    rows = []; from .promo_settings import settings as _ps; _s = _ps(db); cap, tap_on = _s["eventCap"], _s["tapResults"] is True      # B16: admin sets it (1–20; 20 as built)
    for e in b.events:
        devs = served.get(e.promoId)
        if e.type == "visit" and not tap_on: continue
        if e.type == "serve" or e.eventId.startswith("srv") or not devs: continue  # serves (and their ids) are the server's; never served to this person → not counted
        if "" not in devs and e.deviceId not in devs: continue  # a device it wasn't served to
        k = (e.promoId, e.type)
        if have.get(k, 0) >= cap: continue
        have[k] = have.get(k, 0) + 1
        rows.append({"event_id": e.eventId, "promotion_id": e.promoId, "version": e.version, "user_id": u.id, "device_id": e.deviceId, "type": e.type, "kind": e.kind, "day": today, "at": now})
    n = 0
    if rows: n = len(db.execute(pg_insert(PromotionEvent).values(rows).on_conflict_do_nothing(index_elements=["event_id"]).returning(PromotionEvent.event_id)).all())
    db.commit()
    return {"accepted": n, "ignored": len(b.events) - n}
