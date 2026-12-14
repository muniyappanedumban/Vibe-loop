"""R170 InstallTrack (also R169 AppLaunch; tab vibeloop4): how a promoted app of ours or of an advertiser is found, installed and used, per product.
Stages, in order: impression, click, store, install, first_open, registration, verified, first_action, return, reengage.
Impressions and clicks stay in the ad engine's AdEvent (bg vibeloop3); they are read for reports, never copied. The later stages come from
our server (store visit) or from the promoted app's own server / SDK through routes_ad_measure (app-events, conversions), never counted on the
viewer's phone, and never "all apps on a phone": only the promoted product's own events.
Each event is kept once: (product_id, stage, event_id) is unique, so a repeated event changes nothing (idempotent).
Class, worked out on our side when the event comes in:
  invalid       refused by the fraud checks (app_installs) or for a product not tracked
  organic       no campaign
  house_cross   a campaign of the house pool (one of our own products promoting another)
  paid          an external campaign with spend
  external      an external campaign without spend (free promotion)
  unattributed  a campaign named but no click or view of it can be found for this person/device in the window
features.installTrack (OFF) and the product's own installTracking flag must both be on. Reports: analytics.read; cost columns: finance.read."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import BigInteger, ForeignKey, Index, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("installTrack", False); META["installTrack"] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter()
STAGES = ("impression", "click", "store", "install", "first_open", "registration", "verified", "first_action", "return", "reengage")
LATER = STAGES[2:]
CLASSES = ("organic", "house_cross", "paid", "external", "unattributed", "invalid")


class InstallEvent(Base):
    __tablename__ = "install_events"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ie"))
    product_id: Mapped[str] = mapped_column(String(40)); stage: Mapped[str] = mapped_column(String(14)); event_id: Mapped[str] = mapped_column(String(80))
    campaign_id: Mapped[str | None] = mapped_column(String(40), nullable=True); creative_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    placement_id: Mapped[str | None] = mapped_column(String(40), nullable=True); zone_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    platform: Mapped[str] = mapped_column(String(8), default="unknown"); source: Mapped[str] = mapped_column(String(10), default="app")
    klass: Mapped[str] = mapped_column("class", String(14), default="organic"); user_id: Mapped[str | None] = mapped_column(String(40), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("product_id", "stage", "event_id", name="uq_install_events_once"),
                      Index("ix_install_events_product_at", "product_id", "at"), Index("ix_install_events_campaign_stage", "campaign_id", "stage"))


def _on(db: Session, product: dict | None) -> bool:
    from .realtime import feature
    return bool(product) and product.get("installTracking") is True and bool(feature(db, None, "installTrack"))


def classify(db: Session, *, campaign_id: str | None, seen: bool, invalid: bool) -> str:
    if invalid: return "invalid"
    if not campaign_id: return "organic"
    if not seen: return "unattributed"
    try: from .ad_pools import campaign_pool
    except ImportError: campaign_pool = None
    pool = campaign_pool(db, campaign_id) if campaign_pool else "external"
    if pool == "house": return "house_cross"
    from . import models_ads as A
    c = db.get(A.Campaign, campaign_id)
    return "paid" if c is not None and (getattr(c, "spent", 0) or 0) > 0 else "external"


def mark(db: Session, stage: str, *, product_id: str, event_id: str, campaign_id: str | None = None, creative_id: str | None = None,
         placement_id: str | None = None, zone_id: str | None = None, platform: str = "unknown", source: str = "app",
         user_id: str | None = None, seen: bool = True, invalid: bool = False) -> dict:
    """Kept once per (product, stage, event id). Returns {"status": "kept"|"duplicate"|"off"|"ignored", "class": …}. Caller commits.
    RULES FOR EVERY CALLER (vibeloop2 review; nothing calls this yet): user_id only from our own records (that campaign's click/view row for
    the device, or a signed conversion), never from a request body; seen= computed from AdEvent rows of this campaign and person/device in
    the window, never passed through; invalid= from app_installs' fraud checks; events only from the promoted app's server with its signing
    secret (the HMAC route), never straight from a phone."""
    from .routes_app_family import product
    if stage not in LATER or source not in ("app", "api", "pixel", "adworks", "server"): return {"status": "ignored"}
    if not _on(db, product(db, product_id)): return {"status": "off"}
    eid = str(event_id)[:80]
    if db.scalar(select(InstallEvent.id).where(InstallEvent.product_id == product_id, InstallEvent.stage == stage, InstallEvent.event_id == eid)):
        return {"status": "duplicate"}
    from .adult import is_known_adult
    who = db.get(M.User, user_id) if user_id else None
    k = classify(db, campaign_id=campaign_id, seen=seen, invalid=invalid)
    db.add(InstallEvent(product_id=product_id, stage=stage, event_id=eid, campaign_id=campaign_id, creative_id=creative_id, placement_id=placement_id,
                        zone_id=zone_id, platform=platform if platform in ("android", "ios", "web") else "unknown", source=source, klass=k,
                        user_id=who.id if who is not None and is_known_adult(who) else None))      # never a minor's id
    try: db.flush()
    except Exception:      # the same event at the same moment from two servers: the unique key keeps one
        db.rollback(); return {"status": "duplicate"}
    return {"status": "kept", "class": k}


def report(db: Session, *, product_id: str | None = None, since: int, until: int, by: str = "product") -> list[dict]:
    """Counts per stage and class, grouped by product, campaign, zone or placement. Counts only: no person, no event ids."""
    col = {"product": InstallEvent.product_id, "campaign": InstallEvent.campaign_id, "zone": InstallEvent.zone_id, "placement": InstallEvent.placement_id}[by]
    q = select(col, InstallEvent.stage, InstallEvent.klass, func.count()).where(InstallEvent.at >= since, InstallEvent.at < until)
    if product_id: q = q.where(InstallEvent.product_id == product_id)
    out: dict = {}
    for key, stage, k, n in db.execute(q.group_by(col, InstallEvent.stage, InstallEvent.klass)):
        row = out.setdefault(key or "none", {by: key or "none", "stages": {}, "classes": {}})
        row["stages"][stage] = row["stages"].get(stage, 0) + n; row["classes"][k] = row["classes"].get(k, 0) + (n if stage == "install" else 0)
    return list(out.values())


@router.get("/admin/installtrack/report")
def admin_report(since: int = Query(..., ge=0), until: int = Query(..., ge=1), by: str = Query("product", pattern="^(product|campaign|zone|placement)$"),
                 productId: str | None = Query(None, max_length=40), a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    if until - since > 400 * 86_400_000: raise HTTPException(400, "At most 400 days at once")
    return {"measured": report(db, product_id=productId, since=since, until=until, by=by),
            "note": "Measured: events our server received and kept once each. Installs come from the promoted app's own server or SDK; nothing here is estimated."}
