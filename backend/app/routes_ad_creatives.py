"""ADS-2 ad formats, creative review and brand safety.

A campaign carries one or more creatives. Each creative has a format, and the format decides where it can run:
  image          one photo                         feed, explore
  video          one video ≤ 60 s                   feed, explore, flicks
  carousel       2–10 photos/videos, each a card    feed, explore
  blink          one full-screen photo/video ≤ 15 s blinks (between stories)
  flick          one video 5–60 s                   flicks (between short videos)
  click_to_chat  photo/video + "Message us"         feed, explore — opens a DM with the business owner (labelled)
  lead_form      photo + an instant form            feed, explore — name/phone/email/city with explicit consent
  event          photo + an event (name, start, place)          feed, explore — R90; OFF until marketing turns it on
  group_invite   photo + one public group the business runs     feed, explore — R90; "Join group" opens the group's public page; OFF until on
  job_ad         photo + one open job of the business             feed, explore — gap L331; "See the job" opens it; 18+; stops when the job closes; OFF until on
  banner_ad      one wide photo + a short line, no long text    feed, explore — R90; OFF until on
Never in Hush, calls or Vault.

Every creative goes through staff review (draft → pending → approved / rejected). Before review an automatic
brand-safety check flags blocked terms, shouting, restricted categories without adults-only targeting, non-https or
blocked landing domains, and media that isn't clean yet. "block" flags stop submission; "review" flags show to the
reviewer. Editing an approved creative sends it back to draft. Campaigns that have creatives only serve an approved
creative that fits the slot's placement; legacy campaigns (no creatives) keep serving their sponsored post.

Leads are encrypted at rest, kept 90 days, visible only to the advertiser and finance/moderation staff, and a person
can submit a given form once. Teens never see lead forms."""
import hashlib
import json
from typing import Literal
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db
from . import models as M
from . import models_ads as A
from . import ad_groups as AG
from .security import current_user, audit
from .perms import perm
from .ratelimit import write_limit
from . import ads_dates as DATES, ads_words as WORDS      # tagline, offer, brand, hashtags, alt, captions, languages (owner 26 Dec; adsTagline, adsAccess: OFF)
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("adsMoreButtons", False); _META["adsMoreButtons"] = ("glow", "vibeloop4", "normal", ["adsManager"])

router = APIRouter()
MOD = perm("moderation")
REVIEW = perm("adreview")   # India-only §14: campaign reviewers review, nothing else
CFG = perm("config")      # R169 §2.16 format limits
DAY = 86_400_000
LEAD_DAYS = 90
FORMATS = ("image", "video", "carousel", "blink", "flick", "click_to_chat", "lead_form", "audio", "text", "event", "group_invite", "banner_ad", "job_ad", "product_ad", "service_ad", "collection_ad")
_HUSH = ("hush_inbox", "hush_moods", "hush_channels", "hush_directory")   # a quiet card only: image or click-to-chat, never video in Hush
FORMAT_PLACEMENTS = {"image": ("feed", "explore") + _HUSH, "video": ("feed", "explore", "flicks"), "carousel": ("feed", "explore"), "blink": ("blinks",),
                     "flick": ("flicks",), "click_to_chat": ("feed", "explore") + _HUSH, "lead_form": ("feed", "explore"),
                     "audio": ("feed", "explore"), "text": ("feed", "explore"),
                     "event": ("feed", "explore"), "group_invite": ("feed", "explore"), "banner_ad": ("feed", "explore"), "job_ad": ("feed", "explore"), "product_ad": ("feed", "explore"), "service_ad": ("feed", "explore"), "collection_ad": ("feed", "explore")}
# Owner 28 Nov: audio ads (one sound ≤60 s + optional cover photo) and text ads in professional templates (no media).
TEXT_STYLES = ("classic", "bold", "spotlight", "minimal", "announcement", "offer", "hiring", "event")
CTAS = ("Learn more", "Shop now", "Sign up", "Book now", "Contact us", "Message us", "Download", "Get offer", "Apply now", "Watch more", "Join group", "Order now", "Install", "Call now", "See the job",
        "Visit website", "Explore now", "View profile", "Register now", "Watch now", "Follow us", "Join now")
MORE_CTAS = CTAS[-7:]      # owner 26 Dec, ads text §9 (features.adsMoreButtons, OFF): not offered and not accepted on a new ad
PROFILE_CTAS = ("View profile", "Follow us")      # they open the business's own profile, so they need no link
# R191 part 6: the buttons that fit each campaign goal (features.adworks.ctaByGoal, OFF: any button, as today). Format rules stay as they are.
_INFO, _SHOP, _ACT = ("Learn more", "Get offer"), ("Shop now", "Order now", "Get offer", "Book now"), ("Sign up", "Contact us", "Message us", "Apply now", "Book now")
CTA_GOALS = {"reach": _INFO + ("Book now", "Contact us", "Message us"), "local": _INFO + ("Book now", "Contact us", "Message us"),
             "engagement": ("Learn more", "Watch more", "Message us", "Sign up"), "profile_visits": ("Learn more", "Watch more", "Message us"),
             "followers": ("Learn more", "Watch more"), "creator_promo": ("Learn more", "Watch more", "Sign up"), "video_views": ("Watch more", "Learn more"),
             "clicks": ("Learn more",) + _SHOP, "discovery": ("Learn more",) + _SHOP, "products": ("Learn more",) + _SHOP,
             "leads": _ACT + ("See the job",), "enquiries": _ACT, "app_installs": ("Install", "Download", "Learn more"), "app_engagement": ("Install", "Download", "Learn more"),
             "events": ("Book now", "Sign up", "Learn more"), "subscriptions": ("Sign up", "Learn more"),
             "sales": _SHOP + ("Learn more",), "conversions": _SHOP + ("Learn more", "Sign up"), "store_visits": ("Get offer", "Learn more", "Book now")}
_MORE = {"Visit website": ("reach", "local", "clicks", "discovery", "products", "sales", "conversions", "store_visits"), "Explore now": ("reach", "local", "clicks", "discovery", "products", "sales", "creator_promo"),
         "View profile": ("reach", "engagement", "profile_visits", "followers", "creator_promo"), "Follow us": ("engagement", "profile_visits", "followers", "creator_promo"), "Watch now": ("engagement", "video_views", "creator_promo", "subscriptions"),
         "Register now": ("leads", "enquiries", "events", "subscriptions", "conversions"), "Join now": ("leads", "enquiries", "events", "subscriptions", "creator_promo", "engagement")}
CTA_GOALS = {k: tuple(dict.fromkeys(v + tuple(c for c, gs in _MORE.items() if k in gs) + ("Join group",))) for k, v in CTA_GOALS.items()}      # "Join group" stays bound to group-invite ads only


def more_buttons(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "adsMoreButtons") is True


def cta_fits(db: Session, objective: str, cta: str) -> bool:
    from .realtime import feature
    return feature(db, None, "adworks.ctaByGoal") is not True or cta in CTA_GOALS.get(objective, CTAS)
LEAD_FIELDS = ("name", "phone", "email", "city")
SAFETY_DEFAULTS = {"blockedTerms": ["guaranteed returns", "miracle cure", "100% cure", "get rich quick", "fairness cream", "lose 10 kg in"],
                   "reviewTerms": ["free", "limited time", "only today", "cure", "investment", "loan"],
                   "blockedDomains": [], "maxCapsRatio": 0.6}
EXT = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp", "video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}


class AdCreative(Base):
    __tablename__ = "ad_creatives"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("crv"))
    campaign_id: Mapped[str] = mapped_column(String(40), index=True)
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    format: Mapped[str] = mapped_column(String(14))
    title: Mapped[str] = mapped_column(String(80), default=""); body: Mapped[str] = mapped_column(String(500), default="")
    cta: Mapped[str] = mapped_column(String(20), default="Learn more"); url: Mapped[str] = mapped_column(String(300), default="")
    media: Mapped[list] = mapped_column(JSON, default=list)          # [{mediaId, headline?, url?}] in order (carousel cards)
    lead_form: Mapped[dict] = mapped_column(JSON, default=dict)      # {fields: [...], privacyUrl, thankYou}
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)  # draft|pending|approved|rejected
    safety: Mapped[dict] = mapped_column(JSON, default=dict)         # {flags: [{level, code, detail}], checkedAt}
    review_note: Mapped[str] = mapped_column(String(300), default=""); reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class AdLead(Base):
    __tablename__ = "ad_leads"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lead"))
    creative_id: Mapped[str] = mapped_column(String(40), index=True)
    campaign_id: Mapped[str] = mapped_column(String(40), index=True)
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    user_id: Mapped[str] = mapped_column(String(40))
    data: Mapped[str] = mapped_column(String(2000))                  # crypto_store-encrypted JSON
    consent: Mapped[bool] = mapped_column(Boolean, default=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)
    stage: Mapped[str | None] = mapped_column(String(10), nullable=True)   # R113: new (NULL) | contacted | won | lost — set by the business owner only
    __table_args__ = (UniqueConstraint("creative_id", "user_id", name="uq_ad_leads_creative_user"),)


# ---------------- brand safety ----------------
def safety_settings(db: Session) -> dict:
    r = db.get(M.KV, ("ads", "brandSafety")); return {**SAFETY_DEFAULTS, **((r.value if r else None) or {})}

def check(db: Session, cr: AdCreative, c: A.Campaign) -> list[dict]:
    s = safety_settings(db); flags: list[dict] = []
    text = " ".join([cr.title, cr.body, *[(m or {}).get("headline") or "" for m in cr.media or []], WORDS.text((cr.lead_form or {}).get("words"))]).strip(); low = text.lower()
    for t in s["blockedTerms"]:
        if t.lower() in low: flags.append({"level": "block", "code": "blocked_term", "detail": t})
    for t in s["reviewTerms"]:
        if t.lower() in low: flags.append({"level": "review", "code": "claim_term", "detail": t})
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) >= 12 and sum(ch.isupper() for ch in letters) / len(letters) > s["maxCapsRatio"]:
        flags.append({"level": "review", "code": "shouting", "detail": "mostly capital letters"})
    from .routes_advertisers import RESTRICTED, norm_cat, prohibited, NO_GAMBLING
    t = c.targeting or {}
    if prohibited(t.get("category")): flags.append({"level": "block", "code": "gambling", "detail": NO_GAMBLING})
    if norm_cat(t.get("category")) in RESTRICTED and not t.get("adultsOnly"):
        flags.append({"level": "block", "code": "restricted_category", "detail": f"{t['category']} ads must target adults only"})
    for u in [cr.url, *[(m or {}).get("url") or "" for m in cr.media or []], (cr.lead_form or {}).get("privacyUrl") or ""]:
        if not u: continue
        host = (urlparse(u).hostname or "").lower()
        if not u.startswith("https://"): flags.append({"level": "block", "code": "insecure_url", "detail": u[:80]})
        elif any(host == d or host.endswith("." + d) for d in s["blockedDomains"]): flags.append({"level": "block", "code": "blocked_domain", "detail": host})
    for m in cr.media or []:
        mf = db.get(M.MediaFile, (m or {}).get("mediaId") or "")
        if mf and mf.scan_status != "clean": flags.append({"level": "block" if mf.scan_status == "blocked" else "review", "code": "media_not_clean", "detail": mf.id})
    from . import ad_place_rules as PLACE
    return flags + PLACE.flags(db, cr, c, text, s)      # the picture and the area (adsPictureArea, OFF: nothing)


# ---------------- validation ----------------
def media_url(mf: M.MediaFile) -> str:
    from .routes_uploads import ALL_EXT      # sounds too: an audio ad's file was asked for as .bin, which doesn't exist
    return f"/media/{mf.id}.{EXT.get(mf.mime) or ALL_EXT.get(mf.mime, 'bin')}"

MEDIA_COUNT = {"image": (1, 1), "video": (1, 1), "carousel": (2, 10), "blink": (1, 5), "flick": (1, 1), "click_to_chat": (1, 1), "lead_form": (1, 1), "audio": (1, 2), "text": (0, 0),
               "event": (1, 1), "group_invite": (1, 1), "banner_ad": (1, 1), "job_ad": (1, 1), "product_ad": (1, 1), "service_ad": (1, 1), "collection_ad": (1, 1)}
SECONDS = {"video": 60, "flick": 60, "blink": 15, "audio": 60}      # the most the code allows; staff may only set less (R169 §2.16)
TEXT_MAX = {"title": 80, "body": 500}
LIMIT_KEYS = ("mediaMax", "maxSec", "titleMax", "bodyMax")


def format_limits(db: Session) -> dict:
    """R169 §2.16: staff's own limits per format (Admin > Ads > formats), tighter than the code's or the code's. KV ads/formatLimits."""
    from .realtime import feature
    many = feature(db, None, "adStoryPages") is True      # a story ad of several pages; OFF: one, as before
    r = db.get(M.KV, ("ads", "formatLimits")); v = r.value if r and isinstance(r.value, dict) else {}
    out = {}
    for f in FORMATS:
        x = v.get(f) if isinstance(v.get(f), dict) else {}
        lo, hi = MEDIA_COUNT[f] if many or f != "blink" else (1, 1)
        def cap(k, top, low=1):
            n = x.get(k); return max(low, min(top, n)) if isinstance(n, int) and not isinstance(n, bool) else top
        out[f] = {"mediaMax": cap("mediaMax", hi, max(lo, 1)) if hi else 0, "maxSec": cap("maxSec", SECONDS[f], 5) if f in SECONDS else None,
                  "titleMax": cap("titleMax", TEXT_MAX["title"], 10), "bodyMax": cap("bodyMax", TEXT_MAX["body"], 20)}
    return out


def validate(db: Session, owner_id: str, fmt: str, media: list[dict], b) -> None:
    n = len(media); lim = format_limits(db)[fmt]
    want = (MEDIA_COUNT[fmt][0], lim["mediaMax"])
    if len(getattr(b, "title", "") or "") > lim["titleMax"]: raise HTTPException(400, f"The headline can be at most {lim['titleMax']} characters for this format")
    if len(getattr(b, "body", "") or "") > lim["bodyMax"]: raise HTTPException(400, f"The text can be at most {lim['bodyMax']} characters for this format")
    if not want[0] <= n <= want[1]: raise HTTPException(400, f"A {fmt.replace('_', ' ')} ad needs {want[0]}{'' if want[0] == want[1] else f'–{want[1]}'} media item(s)")
    for m in media:
        mf = db.get(M.MediaFile, m.get("mediaId") or "")
        if not mf or mf.owner_id != owner_id: raise HTTPException(400, "Use photos or videos you uploaded")
        if mf.scan_status == "blocked": raise HTTPException(400, "One of the files was blocked by the safety check")
        if fmt in ("image", "lead_form", "event", "group_invite", "banner_ad", "job_ad", "product_ad", "service_ad", "collection_ad") and mf.kind != "image": raise HTTPException(400, "This format needs a photo")
        d = mf.duration_sec
        if fmt in ("video", "flick") and mf.kind != "video": raise HTTPException(400, "This format needs a video")
        if fmt == "audio" and mf.kind not in ("audio", "image"): raise HTTPException(400, "Audio ads take one sound and an optional cover photo")
        top = lim["maxSec"]
        if fmt == "audio" and mf.kind == "audio" and d and d > top: raise HTTPException(400, f"Audio ads can be at most {top} seconds")
        if fmt == "video" and d and d > top: raise HTTPException(400, f"Video ads can be at most {top} seconds")
        if fmt == "flick" and d and not 5 <= d <= top: raise HTTPException(400, f"Flick ads are 5–{top} seconds")
        if fmt == "blink" and mf.kind == "video" and d and d > top: raise HTTPException(400, f"Blink ads are at most {top} seconds")
        if m.get("url") and not str(m["url"]).startswith("https://"): raise HTTPException(400, "Card links must be https://")
    from .system_voice import impersonates   # ONE LIST 1554: an ad never reads like a notice from LoopVib (shared with promotions)
    adv = db.scalar(select(A.Advertiser.business_name).where(A.Advertiser.owner_id == owner_id).limit(1))
    if (w := impersonates(getattr(b, "title", ""), getattr(b, "body", ""), getattr(b, "cta", ""), adv, *[m.get("headline") for m in media], WORDS.text(b.model_dump(include=set(WORDS.KEYS)) if isinstance(b, WORDS.WordsIn) else None))):
        raise HTTPException(400, f"An ad can't read like a LoopVib notice (found “{w}”)")
    if b.url and not b.url.startswith("https://"): raise HTTPException(400, "Landing page must be https://")
    from . import ads_links as LINKS
    own = db.get(M.User, owner_id); LINKS.must(db, own, b.url, *(m.get("url") for m in media))
    if b.cta in MORE_CTAS and not more_buttons(db, own): raise HTTPException(400, f"The button '{b.cta}' isn't open yet")
    if fmt == "audio" and sum(1 for m in media if (db.get(M.MediaFile, m.get("mediaId") or "") or M.MediaFile()).kind == "audio") != 1: raise HTTPException(400, "Audio ads need exactly one sound")
    if fmt == "text":
        if len(b.title.strip()) < 3 or len(b.body.strip()) < 10: raise HTTPException(400, "Text ads need a headline and at least a sentence")
        if (b.style or "classic") not in TEXT_STYLES: raise HTTPException(400, f"Text styles: {', '.join(TEXT_STYLES)}")
    if fmt == "click_to_chat" and b.cta != "Message us": raise HTTPException(400, "Click-to-chat ads use the 'Message us' button")
    if b.cta == "Call now" and not call_phone(db, db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == owner_id).limit(1))): raise HTTPException(400, "The 'Call now' button isn't available, or your business profile has no phone number")
    if b.cta == "Join group" and fmt != "group_invite": raise HTTPException(400, "'Join group' is for group-invite ads")
    if fmt == "event": event_of(b)
    if fmt == "group_invite": invite_group(db, owner_id, b)
    if (b.cta == "See the job") != (fmt == "job_ad"): raise HTTPException(400, "Job ads use the 'See the job' button, and only they do")
    if fmt == "job_ad": ad_job(db, owner_id, b.jobId)
    if fmt == "product_ad": shop_items(db, owner_id, [b.productId] if b.productId else [], 1, 1)
    if fmt == "collection_ad": shop_items(db, owner_id, b.productIds or [], 2, 6)
    if fmt == "service_ad": ad_service(db, owner_id, b.serviceId)
    if fmt == "banner_ad" and (len(b.title.strip()) < 2 or len(b.title) > 40 or len(b.body) > 90): raise HTTPException(400, "Banner ads: a line of 2–40 characters and at most 90 more")
    if fmt == "lead_form":
        lf = b.leadForm or {}
        fields = lf.get("fields") or []
        if not fields or any(f not in LEAD_FIELDS for f in fields) or len(set(fields)) != len(fields):
            raise HTTPException(400, f"Lead form fields: pick from {', '.join(LEAD_FIELDS)}")
        if not str(lf.get("privacyUrl") or "").startswith("https://"): raise HTTPException(400, "Lead forms need your privacy policy link (https://)")
    elif fmt in ("image", "video", "carousel") and not b.url and b.cta not in PROFILE_CTAS and not LINKS.on(db, own): raise HTTPException(400, "Add a landing page (https://)")  # Blink/Flick ads may be awareness-only


def event_of(b) -> dict:
    """An event ad's event: a name, a start in the future (within a year) and a place. Never a person's address: a venue line only."""
    e = b.event if isinstance(b.event, dict) else {}
    name, place, start = str(e.get("name") or "").strip(), str(e.get("place") or "").strip(), e.get("startAt")
    if not 3 <= len(name) <= 80: raise HTTPException(400, "Event ads need the event's name (3–80 characters)")
    if not 2 <= len(place) <= 120: raise HTTPException(400, "Event ads need where it happens (a venue or 'Online')")
    if not isinstance(start, int) or isinstance(start, bool) or not M.now_ms() < start <= M.now_ms() + 365 * DAY: raise HTTPException(400, "The event must start in the next 12 months")
    return {"name": name, "place": place, "startAt": start}


def invite_group(db: Session, owner_id: str, b) -> M.Conv:
    """A group-invite ad points at one PUBLIC group the business owner runs (owner or admin). A private group is never advertised."""
    from .routes_groups import role
    c = db.get(M.Conv, b.groupId or "")
    from .routes_groups import closed
    if not c or not c.group or c.visibility != "public" or closed(c) or role(c, owner_id) not in ("owner", "admin"):
        raise HTTPException(400, "Pick a public group you run (make it public first)")
    return c


def ad_job(db: Session, owner_id: str, job_id: str | None):
    """Gap L331: a job ad points at one OPEN job of this business (posted for its workspace, or by its owner), deadline ahead. Jobs are 18+."""
    from .models_hiring import Job
    a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == owner_id).limit(1))
    j = db.get(Job, job_id or "")
    if not (j and a and (j.org_id == a.id or j.poster_id == owner_id) and j.status == "open" and j.deadline_at > M.now_ms() and j.platform in ("glow", "both")):
        raise HTTPException(400, "Pick an open job of your business")
    return j


def _item_ok(p, owner_id: str) -> bool:
    """A store item an ad may show: the business owner's own, on sale, not a demo, its rights declared (routes_store HGV2-23), digital only."""
    return bool(p and p.creator_id == owner_id and p.active and not p.demo and p.kind == "digital" and p.rights_declared_at and (p.stock is None or p.stock > 0))      # sold out: not advertised (vibeloop4)


def shop_items(db: Session, owner_id: str, ids: list, lo: int, hi: int) -> list:
    """R169 formats: Sponsored product (one item) and Collection (2–6 items) show the business owner's own store items."""
    ids = list(dict.fromkeys(str(x)[:40] for x in ids or []))
    if not lo <= len(ids) <= hi: raise HTTPException(400, "Pick one of your store items" if hi == 1 else f"Pick {lo}–{hi} of your store items")
    ps = [db.get(M.Product, i) for i in ids]
    if not all(_item_ok(p, owner_id) for p in ps): raise HTTPException(400, "Pick items of your own store that are on sale")
    return ps


def ad_service(db: Session, owner_id: str, sid: str | None) -> dict:
    """R169 format Sponsored service: one active service the business owner offers (routes_services, KV pro_services)."""
    from .routes_services import _list, _verified_provider
    o = db.get(M.User, owner_id)
    s = next((x for x in _list(db, owner_id) if isinstance(x, dict) and x.get("id") == sid and x.get("active", True)), None)
    if not s or not o or not _verified_provider(db, o): raise HTTPException(400, "Pick one of your active services (a verified provider's)")
    return s


def _shop_card(db: Session, cr) -> dict | None:
    """The items while they still hold: every item still the owner's and on sale, else the ad stops."""
    a = db.get(A.Advertiser, cr.advertiser_id); ids = (cr.lead_form or {}).get("productIds") or []
    ps = [db.get(M.Product, i) for i in ids]
    if not (a and ids and all(_item_ok(p, a.owner_id) for p in ps)): return None
    return {"items": [{"id": p.id, "title": p.title, "price": p.price, "currency": p.currency, "preview": p.preview_url} for p in ps]}


def _service_card(db: Session, cr) -> dict | None:
    a = db.get(A.Advertiser, cr.advertiser_id)
    if not a: return None
    try: s = ad_service(db, a.owner_id, (cr.lead_form or {}).get("serviceId"))
    except HTTPException: return None
    return {"id": s.get("id"), "title": s.get("title"), "durationMin": s.get("durationMin"), "pricePaise": s.get("pricePaise"), "mode": s.get("mode")}


def _job_card(db: Session, cr) -> dict | None:
    """The job while it still holds: open, deadline ahead, still this business's. A closed or expired job's ad stops."""
    from .models_hiring import Job
    a = db.get(A.Advertiser, cr.advertiser_id); j = db.get(Job, (cr.lead_form or {}).get("jobId") or "")
    if not (j and a and (j.org_id == a.id or j.poster_id == a.owner_id) and j.status == "open" and j.deadline_at > M.now_ms()): return None
    return {"id": j.id, "title": j.title, "location": j.location, "workMode": j.work_mode, "jobType": j.job_type, "deadlineAt": j.deadline_at}


def _group_card(db: Session, cr) -> dict | None:
    """The group while it still holds: public, not closed, and the business owner still runs it (a demoted or removed owner's ad stops)."""
    from .routes_groups import role, closed
    c = db.get(M.Conv, (cr.lead_form or {}).get("groupId") or ""); a = db.get(A.Advertiser, cr.advertiser_id)
    if not (c and a and c.group and c.visibility == "public" and not closed(c) and role(c, a.owner_id) in ("owner", "admin")): return None
    return {"id": c.id, "title": c.title, "category": c.category}


def call_phone(db: Session, a: A.Advertiser | None) -> str:
    """R191 (owner, 12 Dec): LoopVib-only ads, no call ads. Always empty, whatever features.adCallButton says: a "Call now" button is
    refused on new ads and never served; stored ones stop at the next serve check."""
    return ""


def erase(db: Session, uid: str) -> None:
    """The number copied into a "Call now" creative goes with its owner. The ad stops with it (_still_valid)."""
    ids = select(A.Advertiser.id).where(A.Advertiser.owner_id == uid)
    for cr in db.scalars(select(AdCreative).where(AdCreative.advertiser_id.in_(ids), AdCreative.cta == "Call now")): cr.lead_form = {k: v for k, v in (cr.lead_form or {}).items() if k != "phone"}


def _still_valid(db: Session, cr) -> bool:
    """Served only while it still holds: an event that has started, or a group that went private, stops showing."""
    lf = cr.lead_form or {}
    if cr.cta == "Call now" and (not lf.get("phone") or lf["phone"] != call_phone(db, db.get(A.Advertiser, cr.advertiser_id))): return False      # the number changed since its review
    if cr.format == "event": return int((lf.get("event") or {}).get("startAt") or 0) > M.now_ms()
    if cr.format == "group_invite": return _group_card(db, cr) is not None
    if cr.format == "job_ad": return _job_card(db, cr) is not None
    if cr.format in ("product_ad", "collection_ad"): return _shop_card(db, cr) is not None
    if cr.format == "service_ad": return _service_card(db, cr) is not None
    return True


def cr_json(db: Session, cr: AdCreative, full: bool = True) -> dict:
    items = []
    for m in cr.media or []:
        mf = db.get(M.MediaFile, (m or {}).get("mediaId") or "")
        if mf: items.append({"mediaId": mf.id, "url": media_url(mf), "view": __import__("app.media_links", fromlist=["link"]).link(db, media_url(mf), mf.owner_id), "kind": mf.kind, "durationSec": mf.duration_sec, "headline": m.get("headline"), "link": m.get("url")})
    d = {"id": cr.id, "campaignId": cr.campaign_id, "format": cr.format, "title": cr.title, "body": cr.body, "cta": cr.cta, "url": cr.url, "media": items,
         "leadForm": {**{k: v for k, v in (cr.lead_form or {}).items() if k in ("fields", "privacyUrl", "thankYou")}, "keptDays": lead_days(db), **({"toList": True} if __import__("app.lead_list", fromlist=["told"]).told(db, cr.advertiser_id) else {})} if cr.format == "lead_form" else None,
         "placements": list(FORMAT_PLACEMENTS[cr.format]), "style": (cr.lead_form or {}).get("style") if cr.format == "text" else None,
         "event": (cr.lead_form or {}).get("event") if cr.format == "event" else None, "group": _group_card(db, cr) if cr.format == "group_invite" else None, "job": _job_card(db, cr) if cr.format == "job_ad" else None, "shop": _shop_card(db, cr) if cr.format in ("product_ad", "collection_ad") else None, "service": _service_card(db, cr) if cr.format == "service_ad" else None}
    if cr.cta == "Call now": d["phone"] = (cr.lead_form or {}).get("phone")
    if (w := (cr.lead_form or {}).get("words")):
        adv = db.get(A.Advertiser, cr.advertiser_id); d.update(WORDS.shown(db, w, db.get(M.User, adv.owner_id) if adv else None))
    if full: d.update({**DATES.told(cr), "status": cr.status, "safety": cr.safety, "reviewNote": cr.review_note, "reviewedBy": cr.reviewed_by, "at": cr.at})
    return d


# ---------------- delivery hooks (used by routes_advertisers) ----------------
def has_creatives(db: Session, cid: str) -> bool:
    return db.scalar(select(func.count()).select_from(AdCreative).where(AdCreative.campaign_id == cid)) > 0

def for_slot(db: Session, c: A.Campaign, place: str, u: M.User) -> AdCreative | None:
    """Approved creative of this campaign that fits the placement (rotates by viewer so each sees a stable one)."""
    from .promo_settings import format_on  # Promotion Centre format switches: a format that is off is never served
    from .ads_auction import known_adult
    teen = not known_adult(u)   # or not known to be 18
    ok = [x for x in db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id, AdCreative.status == "approved").order_by(AdCreative.at)).all()
          if place in FORMAT_PLACEMENTS[x.format] and not (teen and (x.format in ("lead_form", "group_invite", "job_ad", "click_to_chat", "service_ad") or x.cta == "Call now")) and format_on(db, x.format) and _still_valid(db, x)
          and DATES.now_ok(x, M.now_ms()) and AG.creative_ok(db, c, x.id, place, u, M.now_ms())]      # L1549: its ad group (adGroups OFF = as before)
    from .ad_tools import version_for
    ok = version_for(db, c.id, u.id, ok)      # owner 16 Dec: a test of two versions, or the one its owner chose
    return ok[sum(map(ord, u.id)) % len(ok)] if ok else None

def servable(db: Session, c: A.Campaign, place: str, u: M.User) -> bool:
    return not has_creatives(db, c.id) or for_slot(db, c, place, u) is not None


# ---------------- business ----------------
class CreativeIn(WORDS.WordsIn):
    format: Literal[FORMATS]  # type: ignore[valid-type]
    title: str = Field(default="", max_length=80); body: str = Field(default="", max_length=500)
    cta: Literal[CTAS] = "Learn more"  # type: ignore[valid-type]
    url: str = Field(default="", max_length=300)
    media: list[dict] = Field(default_factory=list, max_length=10)
    leadForm: dict | None = None
    style: str | None = Field(default=None, max_length=20)  # text ads: one of TEXT_STYLES
    event: dict | None = None      # event ads: {name, startAt (ms), place}
    groupId: str | None = Field(default=None, max_length=40)   # group-invite ads: a public group the business owner runs
    jobId: str | None = Field(default=None, max_length=40)     # job ads (gap L331): an open job of this business
    productId: str | None = Field(default=None, max_length=40)   # Sponsored product (R169): one item of the owner's store
    productIds: list[str] | None = Field(default=None, max_length=6)   # Collection (R169): 2–6 items of the owner's store
    serviceId: str | None = Field(default=None, max_length=40)   # Sponsored service (R169): one of the owner's services

def as_input(cr: AdCreative) -> CreativeIn:
    """This ad as its form would send it again (a copy, a change staff or RAJI makes to one part of it): nothing is left behind."""
    lf = cr.lead_form or {}; ids = lf.get("productIds") or []
    return CreativeIn(format=cr.format, title=cr.title, body=cr.body, cta=cr.cta, url=cr.url, media=cr.media or [], leadForm={k: lf[k] for k in ("fields", "privacyUrl", "thankYou") if k in lf} or None, style=lf.get("style"), event=lf.get("event"),
                      groupId=lf.get("groupId"), jobId=lf.get("jobId"), serviceId=lf.get("serviceId"), productId=ids[0] if cr.format == "product_ad" and ids else None, productIds=ids if cr.format == "collection_ad" else None, **(lf.get("words") or {}))

def _own(db: Session, u: M.User, cid: str):
    from .routes_advertisers import owned_campaign
    return owned_campaign(db, u, cid)

def _own_creative(db: Session, u: M.User, crid: str) -> tuple[A.Advertiser, A.Campaign, AdCreative]:
    cr = db.get(AdCreative, crid)
    if not cr: raise HTTPException(404, "Creative not found")
    a, c = _own(db, u, cr.campaign_id)
    return a, c, cr

def _apply(db: Session, a: A.Advertiser, c: A.Campaign, cr: AdCreative, b: CreativeIn):
    media = [{k: v for k, v in (m or {}).items() if k in ("mediaId", "headline", "url")} for m in b.media]
    from .shop_ads import look_for
    if (cr not in db or cr.format != b.format) and not look_for(db, db.get(M.User, a.owner_id), b.format): raise HTTPException(403, "This way to show an ad isn't open for your kind of business yet")
    validate(db, a.owner_id, b.format, media, b)
    if b.format == "job_ad" and any((c.targeting or {}).get(k) for k in ("age", "gender")): raise HTTPException(400, "A job ad can't choose an age or a gender. Take that out of the campaign first")
    from .ad_people import nameless; nameless(c.targeting or {}, b.format, b.cta, [b.url, *(m.get("url") for m in media)])
    from .ads_free import format_ok; format_ok(db, a, c, b.format)      # a free ad: the kinds staff opened for it
    if not cta_fits(db, c.objective, b.cta): raise HTTPException(400, f"'{b.cta}' doesn't fit this campaign's goal; choose one of: {', '.join(CTA_GOALS.get(c.objective, CTAS))}")
    bad = [p for p in (c.placements or []) if p not in FORMAT_PLACEMENTS[b.format]]
    if len(bad) == len(c.placements or []): raise HTTPException(400, f"A {b.format.replace('_', ' ')} ad runs in {', '.join(FORMAT_PLACEMENTS[b.format])} — add one of those placements to the campaign")
    dates = DATES.of(cr); cr.format, cr.title, cr.body, cr.cta, cr.url, cr.media = b.format, b.title.strip(), b.body.strip(), b.cta, b.url.strip(), media
    cr.lead_form = {k: v for k, v in (b.leadForm or {}).items() if k in ("fields", "privacyUrl", "thankYou")} if b.format == "lead_form" else ({"style": b.style or "classic"} if b.format == "text" else
                    {"event": event_of(b)} if b.format == "event" else {"groupId": b.groupId} if b.format == "group_invite" else {"jobId": b.jobId} if b.format == "job_ad" else {"productIds": [b.productId]} if b.format == "product_ad" else {"productIds": list(dict.fromkeys(b.productIds or []))} if b.format == "collection_ad" else {"serviceId": b.serviceId} if b.format == "service_ad" else {})  # text ads keep their template here
    if b.cta == "Call now": cr.lead_form = {**cr.lead_form, "phone": call_phone(db, a)}
    if dates: cr.lead_form = {**cr.lead_form, "dates": dates}      # when it is shown stays as it was (ads_dates)
    if (w := WORDS.clean(db, db.get(M.User, a.owner_id), b)): cr.lead_form = {**cr.lead_form, "words": w}
    cr.status, cr.review_note = "draft", ""
    cr.safety = {"flags": check(db, cr, c), "checkedAt": M.now_ms()}

def room(db: Session, cid: str) -> None:
    if db.scalar(select(func.count()).select_from(AdCreative).where(AdCreative.campaign_id == cid)) >= 10: raise HTTPException(400, "At most 10 creatives per campaign")

@router.post("/business/campaigns/{cid}/creatives")
def add_creative(cid: str, b: CreativeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, c = _own(db, u, cid); room(db, cid)
    cr = AdCreative(campaign_id=cid, advertiser_id=a.id, format=b.format)
    _apply(db, a, c, cr, b); db.add(cr); audit(db, u.handle, "creative.create", f"{cr.id} {b.format}"); db.commit()
    return cr_json(db, cr)

@router.get("/business/campaigns/{cid}/creatives")
def list_creatives(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, c = _own(db, u, cid); no = () if more_buttons(db, db.get(M.User, a.owner_id)) else MORE_CTAS
    return {"gap": DATES.gap(db, c),      # when no version could be shown (ads_dates)
            "creatives": [cr_json(db, x) for x in db.scalars(select(AdCreative).where(AdCreative.campaign_id == cid).order_by(AdCreative.at))],
            "formats": {f: list(p) for f, p in FORMAT_PLACEMENTS.items()}, "ctas": [x for x in CTAS if (x != "Call now" or call_phone(db, a)) and x not in no], "ctasByGoal": {k: [x for x in v if x not in no] for k, v in CTA_GOALS.items()}, "leadFields": list(LEAD_FIELDS)}

@router.put("/business/creatives/{crid}")
def edit_creative(crid: str, b: CreativeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, c, cr = _own_creative(db, u, crid)
    _apply(db, a, c, cr, b); audit(db, u.handle, "creative.edit", cr.id); db.commit()   # back to draft: needs review again
    return cr_json(db, cr)

@router.post("/business/creatives/{crid}/submit")
def submit_creative(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, c, cr = _own_creative(db, u, crid)
    from .ad_place_rules import look
    if cr.status in ("draft", "rejected") and (pics := look(db, cr.media)): a, c, cr = _own_creative(db, u, crid); cr.safety = {**(cr.safety or {}), "pictures": pics}
    send(db, u, a, c, cr, lambda: db.commit()); db.commit()
    return cr_json(db, cr)

def send(db: Session, u: M.User, a: A.Advertiser, c: A.Campaign, cr: AdCreative, keep=lambda: None) -> None:
    """The checks, then pending; the caller commits. keep: what to do with the safety result when it is refused."""
    if cr.status not in ("draft", "rejected"): raise HTTPException(409, f"Can't submit a {cr.status} creative")
    from . import safety_words
    words = " . ".join(str(x) for x in (getattr(cr, "title", None), getattr(cr, "body", None), getattr(cr, "cta", None), WORDS.text((cr.lead_form or {}).get("words"))) if x)
    pics = (cr.safety or {}).get("pictures"); cr.safety = {"flags": check(db, cr, c) + safety_words.ad_flags(db, words), "checkedAt": M.now_ms(), **({"pictures": pics} if pics else {})}
    blocks = [f for f in cr.safety["flags"] if f["level"] == "block"]
    if blocks:
        keep(); raise HTTPException(400, "Fix before submitting: " + "; ".join(f"{f['code'].replace('_', ' ')} ({f['detail']})" for f in blocks))
    from .media_publish import may_publish
    for n, m in enumerate(cr.media or [], 1):
        mf = db.get(M.MediaFile, m.get("mediaId") or "")
        if not mf: raise HTTPException(400, f"File {n} is gone. Upload it again")
        if why := may_publish(db, mf, a.owner_id): raise HTTPException(400, f"File {n}: {why}")
    cr.status = "pending"; audit(db, u.handle, "creative.submit", cr.id)

@router.delete("/business/creatives/{crid}")
def delete_creative(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _, _, cr = _own_creative(db, u, crid)
    if db.scalar(select(AdLead.id).where(AdLead.creative_id == crid).limit(1)): raise HTTPException(409, "This creative has leads — keep it (pause the campaign instead)")
    from .playable_ad import gone; gone(db, crid)
    db.delete(cr); audit(db, u.handle, "creative.delete", crid); db.commit()
    return {"deleted": True}

@router.get("/business/leads")
def my_leads(resp: Response, campaignId: str | None = None, limit: int = Query(1000, ge=1, le=1000), before: str | None = Query(None, max_length=80),
             u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .campaign_wizard import _page; from .realtime import feature; _page(feature(db, None, "adworks.leadsInbox"))      # vibeloop7's audit: the leads inbox has its own switch (ON, released)
    from .routes_advertisers import my_adv
    from .crypto_store import decrypt
    a = my_adv(db, u); purge(db)
    q = select(AdLead).where(AdLead.advertiser_id == a.id)
    if campaignId: q = q.where(AdLead.campaign_id == campaignId)
    from .paging import page
    rows = page(db, q, AdLead.at, AdLead.id, limit, before, resp)
    audit(db, u.handle, "leads.view", f"{a.id} {len(rows)}"); db.commit()
    return {"leads": [{"id": x.id, "campaignId": x.campaign_id, "creativeId": x.creative_id, "fields": json.loads(decrypt(x.data) or "{}"), "at": x.at, "stage": x.stage or "new"} for x in rows],
            "retentionDays": lead_days(db)}

LEAD_STAGES = ("new", "contacted", "won", "lost")


class StageIn(BaseModel): stage: Literal[LEAD_STAGES]  # type: ignore[valid-type]


@router.patch("/business/leads/{lid}")
def set_stage(lid: str, b: StageIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """R113 lead stage (vibeloop1: owner-only, audited). Only the business OWNER moves a lead; team members and other businesses get 404/403.
    The lead's answers are not touched; nothing here is shown to the person who left the lead."""
    from .campaign_wizard import _page; from .realtime import feature; _page(feature(db, None, "adworks.leadsInbox"))
    from .routes_advertisers import my_adv
    a = my_adv(db, u)
    if a.owner_id != u.id: raise HTTPException(403, "Only the business owner can change a lead's stage")
    x = db.get(AdLead, lid, with_for_update=True)
    if not x or x.advertiser_id != a.id: raise HTTPException(404, "Lead not found")
    before = x.stage or "new"; x.stage = None if b.stage == "new" else b.stage
    audit(db, u.handle, "lead.stage", f"{lid} {before}->{b.stage}"); db.commit()
    return {"id": x.id, "stage": x.stage or "new"}


def lead_days(db: Session) -> int:
    from .user_app import setting as _st
    return max(7, min(LEAD_DAYS, int(_st(db, "limits.adLeadRetentionDays") or LEAD_DAYS)))   # R96: admin may shorten, never past 90 (DPDP)


def purge(db: Session) -> int:
    n = db.query(AdLead).filter(AdLead.at < M.now_ms() - lead_days(db) * DAY).delete(synchronize_session=False)
    return n


# ---------------- viewers ----------------
def _shown(db: Session, cr: AdCreative, u: M.User) -> bool:
    return db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cr.campaign_id, A.AdEvent.user_id == u.id, A.AdEvent.kind == "impression").limit(1)) is not None

class LeadIn(BaseModel):
    fields: dict = Field(default_factory=dict); consent: bool; listSeen: bool = False      # the form told them about the business's own list (leadForm.toList)

@router.post("/ads/creatives/{crid}/lead")
def submit_lead(crid: str, b: LeadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Instant form. Only for a lead-form ad this person was shown; explicit consent; once per form; teens can't."""
    from .crypto_store import encrypt
    cr = db.get(AdCreative, crid)
    if not cr or cr.format != "lead_form" or cr.status != "approved": raise HTTPException(404, "Form not found")
    from .adult import need_adult; need_adult(u, "Lead forms are for adults")
    if not b.consent: raise HTTPException(400, "Tick the box to share your details with this business")
    if not _shown(db, cr, u): raise HTTPException(404, "Form not found")
    want = (cr.lead_form or {}).get("fields") or []
    data = {k: str(b.fields.get(k) or "").strip()[:120] for k in want}
    if any(not v for v in data.values()): raise HTTPException(400, "Please fill in every field")
    if "email" in data and "@" not in data["email"]: raise HTTPException(400, "Enter a valid email")
    if "phone" in data and sum(ch.isdigit() for ch in data["phone"]) < 10: raise HTTPException(400, "Enter a valid phone number")
    if db.scalar(select(AdLead.id).where(AdLead.creative_id == crid, AdLead.user_id == u.id)): return {"submitted": True, "duplicate": True}
    lead = AdLead(creative_id=crid, campaign_id=cr.campaign_id, advertiser_id=cr.advertiser_id, user_id=u.id, data=encrypt(json.dumps(data)), consent=True)
    try:
        with db.begin_nested(): db.add(lead); db.flush()
        from .biz_webhooks import enqueue      # L277 (bizWebhooks OFF): ids only, never the answers
        from .lead_list import enqueue as to_list; to_list(db, cr.advertiser_id, lead.id, b.listSeen)      # the business's own customer list (leadListLink, OFF)
        enqueue(db, cr.advertiser_id, "lead.created", {"leadId": lead.id, "campaignId": cr.campaign_id, "creativeId": crid, "at": int(__import__("time").time())})
    except IntegrityError:
        return {"submitted": True, "duplicate": True}
    from .ad_outcomes import bill; bill(db, db.get(A.Campaign, cr.campaign_id), "lead", lead.id)   # R135 §8: once per lead, ever
    adv = db.get(A.Advertiser, cr.advertiser_id)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title="New lead", body="Someone filled in your form", route="BusinessLeads"))
    db.commit()
    return {"submitted": True, "thankYou": (cr.lead_form or {}).get("thankYou") or "Thanks — the business will contact you."}

@router.post("/ads/creatives/{crid}/chat")
def click_to_chat(crid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """'Message us': opens (or reuses) a DM with the business owner. Arrives as a message request unless already friends."""
    from .routes_chat import open_dm
    cr = db.get(AdCreative, crid)
    from .ads_auction import known_adult
    if not cr or cr.format != "click_to_chat" or cr.status != "approved" or not known_adult(u) or not _shown(db, cr, u): raise HTTPException(404, "Ad not found")
    adv = db.get(A.Advertiser, cr.advertiser_id); owner = db.get(M.User, adv.owner_id) if adv else None
    if not owner or owner.id == u.id: raise HTTPException(404, "Ad not found")
    conv = open_dm(db, u, owner)
    from .routes_advertisers import day      # the Business enquiries goal: one chat per person per campaign, never charged
    from sqlalchemy.exc import IntegrityError
    if not db.scalar(select(A.AdEvent.id).where(A.AdEvent.dedupe == f"chat:{cr.campaign_id}:{u.id}")):
        try:
            with db.begin_nested(): db.add(A.AdEvent(campaign_id=cr.campaign_id, user_id=u.id, kind="chat", dedupe=f"chat:{cr.campaign_id}:{u.id}", cost=0, day=day(M.now_ms()))); db.flush()
        except IntegrityError: pass      # two taps at once: one is counted
    db.commit()
    return {"convId": conv.id, "business": adv.business_name, "route": "Chat"}


# ---------------- staff review ----------------
def version(db: Session, cr) -> str:
    """A short mark of all that staff say yes to: words, link, pictures, form and game. Only the dates are left out: they change when it is shown, never what."""
    from .playable_ad import of as game_of
    x = [cr.format, cr.title, cr.body, cr.cta, cr.url, cr.media, {k: v for k, v in (cr.lead_form or {}).items() if k != "dates"}, game_of(db, cr.id)]
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:32]

def _row(db: Session, x, sent: int | None = None) -> dict:
    from .playable_ad import of as game_of
    adv = db.get(A.Advertiser, x.advertiser_id); c = db.get(A.Campaign, x.campaign_id)
    return {**cr_json(db, x), "version": version(db, x), "sentAt": sent, "words": (x.lead_form or {}).get("words"),      # all of them, also while their switch is off: the yes covers every word that could be shown later
            "advertiser": adv.business_name if adv else "", "campaign": c.name if c else "", "targeting": c.targeting if c else {}, **({"game": g} if (g := game_of(db, x.id)) else {})}

@router.get("/admin/ads/creatives")
def review_queue(status: str = Query("pending", pattern="^(draft|pending|approved|rejected)$"), a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    from .ad_review import sent_at
    rows = db.scalars(select(AdCreative).where(AdCreative.status == status).order_by(AdCreative.at).limit(200)).all()
    sent = sent_at(db, "creative.submit", [x.id for x in rows] if status == "pending" else [])
    return {"creatives": [_row(db, x, sent.get(x.id)) for x in rows]}

class ReviewIn(BaseModel):
    action: Literal["approve", "reject"]; note: str = Field(default="", max_length=300)
    version: str | None = Field(default=None, max_length=64)      # what staff looked at (the row's own mark); an ad with a game is never approved without it
    seen: list[str] = Field(default_factory=list, max_length=10)      # a story of several pages: the files staff looked at and said yes to, in order

@router.post("/admin/ads/creatives/{crid}/review")
def review_creative(crid: str, b: ReviewIn, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    cr = db.get(AdCreative, crid, with_for_update=True, populate_existing=True)
    if not cr: raise HTTPException(404, "Creative not found")
    if cr.status != "pending": raise HTTPException(409, f"Creative is {cr.status}")
    from .playable_ad import of as game_of
    if (b.version is not None or b.action == "approve" and game_of(db, crid)) and b.version != version(db, cr):
        raise HTTPException(409, {"code": "ad_changed", "message": "This ad was changed after you opened it. Look at it again, then decide", "row": _row(db, cr)})
    c = db.get(A.Campaign, cr.campaign_id)
    if b.action == "approve":
        if cr.format == "blink" and len(cr.media or []) > 1 and b.seen != [m.get("mediaId") for m in cr.media]: raise HTTPException(409, "Look at every page of this story first")
        flags = check(db, cr, c) if c else []
        if any(f["level"] == "block" for f in flags): raise HTTPException(400, "Brand-safety block flags must be fixed by the advertiser first")
        from .media_publish import publish_for_review
        for n, m in enumerate(cr.media or [], 1):   # approved ad media is public content; nothing is saved unless every file passes
            mf = db.get(M.MediaFile, m.get("mediaId") or "")
            publish_for_review(db, mf, mf.owner_id if mf else "", f"File {n} of this ad")
    elif not b.note.strip(): raise HTTPException(400, "Tell the advertiser why it was rejected")
    cr.status = "approved" if b.action == "approve" else "rejected"; cr.review_note, cr.reviewed_by = b.note, a.handle
    from .playable_ad import reviewed; reviewed(db, crid, b.action == "approve")
    adv = db.get(A.Advertiser, cr.advertiser_id)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Ad creative {cr.status}", body=b.note or (c.name if c else ""), route="Business"))
    audit(db, a.handle, f"creative.{b.action}", f"{crid} {b.note}"); db.commit()
    return cr_json(db, cr)

class FormatLimitsIn(BaseModel):
    limits: dict = Field(default_factory=dict); reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/ads/format-limits")
def get_format_limits(a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    from .realtime import feature
    return {"limits": format_limits(db), "storyPages": feature(db, None, "adStoryPages") is True, "ceilings": {f: {"mediaMax": MEDIA_COUNT[f][1], "maxSec": SECONDS.get(f), **{k + "Max": v for k, v in TEXT_MAX.items()}} for f in FORMATS}}


@router.put("/admin/ads/format-limits")
def put_format_limits(b: FormatLimitsIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    """R169 §2.16: per-format limits, only ever tighter than the code's (a larger number is cut to the code's). Audited with the reason."""
    v = {f: {k: x[k] for k in LIMIT_KEYS if isinstance(x.get(k), int) and not isinstance(x.get(k), bool)} for f, x in (b.limits or {}).items() if f in FORMATS and isinstance(x, dict)}
    db.merge(M.KV(ns="ads", key="formatLimits", value=v)); audit(db, a.handle, "ads.format_limits", f"{v} ({b.reason})"[:900]); db.commit()
    return {"limits": format_limits(db)}


@router.get("/admin/ads/brand-safety")
def get_safety(a: M.User = Depends(MOD), db: Session = Depends(get_db)): return safety_settings(db)

class SafetyIn(BaseModel):
    blockedTerms: list[str] = Field(default_factory=list, max_length=500); reviewTerms: list[str] = Field(default_factory=list, max_length=500)
    blockedDomains: list[str] = Field(default_factory=list, max_length=500); maxCapsRatio: float = Field(default=0.6, ge=0.2, le=1.0)

@router.put("/admin/ads/brand-safety")
def put_safety(b: SafetyIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    val = {"blockedTerms": [t.strip() for t in b.blockedTerms if t.strip()][:500], "reviewTerms": [t.strip() for t in b.reviewTerms if t.strip()][:500],
           "blockedDomains": [d.strip().lower() for d in b.blockedDomains if d.strip()][:500], "maxCapsRatio": b.maxCapsRatio}
    db.merge(M.KV(ns="ads", key="brandSafety", value=val)); audit(db, a.handle, "ads.brandSafety", f"{len(val['blockedTerms'])} blocked terms"); db.commit()
    return safety_settings(db)

from .config_resolver import BASE as _BASE_UX  # noqa: E402
from .feature_registry import META as _META_UX  # noqa: E402
_BASE_UX["features"].setdefault("adsPhonePreview", False); _META_UX["adsPhonePreview"] = ("ads", "vibeloop8", "normal", ["adsManagerApp"])   # UX gap 26: the ad in feed, story and reel sizes in the Ads Manager app, with what is missing (app only; reads GET .../creatives), OFF
