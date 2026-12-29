"""HGV2-07 (vlq #157) · Price book, server quote, order lines, confirm step, receipts.

Prices are the owner's Appendix B launch prices (spec .coord/OWNER_SPEC_HUSH_GLOW_V2.md §3–§17), loaded on first use
(owner decision relayed 27 Nov: launch prices live, admin-editable) — only those inside the approved live ranges (check_live, owner spec 28 Nov);
the rest are seeded OFF as sandbox SKUs. Amounts are paise, GST-inclusive (same rule as gst.py).
"Target" install counts are targets, not guarantees (owner decision) — the label says so. The ₹49 verification review is
refundable (owner decision).

Admin (pricing perm — drafts need pricing.write, publish/rollback pricing.approve — audited):
  GET  /admin/prices                          every item: live values + any unpublished draft, book version
  PUT  /admin/prices/{code}                   save a DRAFT {price?, active?, name?} — nothing changes for users yet
  DELETE /admin/prices/{code}/draft           drop the draft
  POST /admin/prices/publish {note}           ask to publish all drafts; always a second person, then a new book version
  GET  /admin/prices/{code}/history           each change of one line: before, after, why, who asked, who approved
  GET  /admin/prices/versions                 history; POST /admin/prices/rollback {version} asks to restore it (second person; as a new one)
Users:
  GET  /pricing?section=                      live, active items (what the app shows)
  POST /pricing/quote {items:[{code, qty}]}   server quote: lines, subtotal, discount, GST split, total; valid 30 min
  POST /pricing/quotes/{id}/confirm {provider}  confirm step → payment order (kind "service") with order lines; refused if the
                                              book changed since the quote, if it expired, or if the total is under the minimum
                                              direct payment (₹1–₹9 services are paid with credit packs, ₹10–₹1,000 — #173)
  GET  /me/service-orders, GET /me/service-orders/{id}/receipt   lines + payment + GST snapshot (invoice data)
A service is never activated from the client: only routes_money.mark_paid (verified webhook) marks the lines paid."""
import re
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, select, func, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm
from .money_limits import quote_ttl_ms

router = APIRouter()
from . import service_credits as _SC  # noqa: E402  #173 credits (pay small services, packs top up)
router.include_router(_SC.router)
FIN = perm("pricing")  # §9 finance roles: finance_viewer/pricing_editor/finance_approver (drafts pricing.write, approving pricing.approve)
MAX_QTY = 100
MIN_DIRECT = 1000  # paise: the smallest amount paid directly (₹10 = the smallest credit pack)

# R123 Trust & Seals (trust.py reads these codes): no amounts yet, all OFF. The codes have levels, so they are named here instead of by code_of.
TRUST_NAMES: dict[str, str] = {
    **{f"Realmark {p.title()}, {m} month{'s' if m > 1 else ''}, {w}": f"trust.realmark.{p}.{m}m.{w.lower()}" for p in ("spark", "flame", "blaze", "nova") for m in (1, 3, 6, 12) for w in ("Glow", "Hush", "Both")},
    **{f"Seal check, {k}": f"trust.seal_check.{c}" for c, k in (("maker", "Maker"), ("inner_circle", "Inner Circle"), ("seva", "Seva"), ("pro", "Pro"))},
    **{f"Trustcheck, {k}": f"trust.trustcheck.{k}" for k in ("local", "regional", "national", "seva")}}

# (section, audience, name, rupees, refundable). audience: individual | company | any. Codes are derived from section + name.
_I, _C, _A = "individual", "company", "any"
SEED: list[tuple[str, str, str, int, bool]] = [
    *[("jobs", _I, n, r, False) for n, r in [("Individual job posting", 5), ("Freelance requirement posting", 5), ("Part-time job posting", 5),
        ("Internship requirement posting", 5), ("Professional service posting", 5), ("IT project requirement posting", 9), ("Urgent requirement posting", 9),
        ("Featured professional posting", 9), ("Location-targeted professional posting", 9), ("Professional portfolio promotion", 9),
        ("Professional verification review", 9), ("Job or professional post renewal", 3)]],
    *[("meetings", _I, n, r, False) for n, r in [("Professional networking meeting", 3), ("Freelancer discussion", 5), ("Professional guidance meeting", 5),
        ("Project collaboration meeting", 5), ("IT project meeting", 9), ("Client discussion", 9), ("Business partnership meeting", 9),
        ("Software consultation meeting", 9), ("Startup discussion", 9), ("Official meeting record download", 5)]],
    *[("leads", _A, n, r, False) for n, r in [("Basic lead form creation", 5), ("Custom lead form creation", 9), ("Professional enquiry campaign", 9),
        ("Location-based lead campaign", 9), ("QR-based lead collection", 5), ("HUSH group lead collection", 5), ("GLOW post lead collection", 9),
        ("Lead report export", 5)]],
    *[("installs", _I, f"Target {n} installations", r, False) for n, r in [("10", 5), ("50", 9), ("100", 19), ("500", 39), ("1,000", 69), ("5,000", 199), ("10,000", 349)]],
    ("verification", _C, "Company verification review", 49, True),
    *[("company_jobs", _C, n, r, False) for n, r in [("Basic office job posting", 9), ("IT job posting", 9), ("Software developer recruitment", 9),
        ("Internship recruitment", 9), ("Fresher recruitment", 9), ("Experienced professional recruitment", 9), ("Urgent hiring posting", 9),
        ("Featured job posting", 9), ("Walk-in interview posting", 9), ("Remote job posting", 9), ("Location-based recruitment", 9),
        ("Bulk recruitment campaign setup", 9), ("Campus recruitment campaign setup", 9), ("Recruitment lead campaign", 9), ("Job post renewal", 9)]],
    *[("company_meetings", _C, n, r, False) for n, r in [("HR interview scheduling", 9), ("Technical interview scheduling", 9), ("Official office meeting", 9),
        ("IT project meeting", 9), ("Business discussion", 9), ("Vendor meeting", 9), ("Client meeting", 9), ("Corporate meeting", 9),
        ("Management meeting", 9), ("Panel interview", 9), ("Professional group meeting", 9), ("Bulk interview scheduling", 9),
        ("Official meeting report", 9), ("Corporate meeting report", 9)]],
    *[("lead_packs", _A, f"{n} valid lead{'s' if n != '1' else ''}", r, False) for n, r in [("1", 1), ("10", 9), ("25", 19), ("50", 35), ("100", 69),
        ("250", 149), ("500", 249), ("1,000", 449), ("5,000", 1999), ("10,000", 3499)]],
    *[("company_installs", _C, f"Target {n} installations", r, False) for n, r in [("100", 19), ("500", 39), ("1,000", 69), ("5,000", 199), ("10,000", 349),
        ("25,000", 599), ("50,000", 999), ("100,000", 1999), ("500,000", 5999), ("1,000,000", 9999)]],
    ("leads", _A, "Valid lead response", 1, False),  # = ads CPL (one SKU, §7)
    # §5 media downloads — PROPOSED, amount not approved: price 0 placeholder, OFF. Per media item, needs a ref.
    # L199 sticker packs (11 Dec) — PROPOSED, no price: ₹0 placeholder, OFF until the admin sets a price (two-person publish). One pack per line, needs a pack id.
    ("stickers", _A, "Sticker pack", 0, False),
    # LoopVib Sites (vl9, 21 Dec): one download of one site in one format. No price: ₹0, OFF until the admin sets one (two-person publish).
    *[("sites", _A, n, 0, False) for n in ("Site download PDF", "Site download Word", "Site download PNG", "Site download JPG", "Full website download")],
    # Magic Edit (owner 13 Dec): edits above the day's count, paid with service credits. No price yet: ₹0, OFF until two people publish one (₹1–₹9).
    # a/b/c: the admin chooses which plan pays which; ads: businesses in Ads Manager.
    *[("magic", _A, f"Extra edit {k}", 0, False) for k in ("A", "B", "C", "ads")],
    *[("downloads", _A, n, 0, False) for n in ("Watermark-free download", "UHD download", "Watermark-free repost")],
    # §7 ad rate card — PROPOSED, not market-validated, OFF. Glow + approved public web only; never Hush.
    *[("ads", _A, n, r, False) for n, r in [("Campaign setup", 5), ("Optional creative review", 0), ("Minimum campaign budget", 50),
        ("CPM per 1,000 valid impressions", 20), ("CPC per valid click", 2), ("CPV per qualified view", 1),
        ("CPI per attributed valid install", 5), ("CPA per approved conversion", 10), ("Fixed placement per day", 99)]],
    # Owner request 28 Nov (#348): campaign platform fee + ad-setup persons (agencies/teams). Amounts not approved → 0, OFF.
    *[("ads", _A, n, 0, False) for n in ("Campaign platform fee", "Agency seat setup", "Agency managed campaign fee",
        # setup-service catalogue (Enterprise Ads gap 3): done-for-you help, priced per job; proposed/off
        "Assisted campaign setup", "Creative design service", "Ads consulting session")],
    # Verification badge reviews, one per badge type (badges.py). Not the ₹49 company review, which stays as is.
    *[("badges", _A, f"{n} badge review", 0, False) for n in ("Creator", "Business", "Professional", "Organisation", "Public figure")],
    # Hush placements (owner decision 28 Nov): each its own admin price; amount not set → 0 placeholder, OFF; the
    # placement switches themselves live in ads policy (hushAds / hushPlacements, default off).
    *[("ads", _A, f"Hush {n} placement rate", 0, False) for n in ("inbox", "moods", "channels", "directory")],
    *[("credit_packs", _A, f"{n} package", r, False) for n, r in [("Mini", 10), ("Basic", 25), ("Standard", 50), ("Professional", 100), ("Business", 250),
        ("Corporate", 500), ("Enterprise", 1000)]],
    *[("trust", _A, n, 0, not c.startswith("trust.realmark")) for n, c in TRUST_NAMES.items()],
]
SEED += [("join", _I, n, 0, True) for n in ("Joining fee", "Another account", "Creator edition", "Brand edition")]      # no amount: the admin sets it (join_fee.py sells it, never a quote)
SECTIONS = tuple(dict.fromkeys(s for s, *_ in SEED))

# India pricing spec (28 Nov) — activation status. APPROVED amounts only: professional service fee ₹1–₹9, prepaid
# credit packs ₹10–₹1,000, company review ₹49 (refundable if not performed). §12 historical V2 lines (install target
# packages, lead bundles) are REFERENCE ONLY: seeded disabled and can never be activated. Proposed amounts (ad rate
# card, plans) are disabled sandbox SKUs until the owner approves them.
HISTORICAL = {"installs", "company_installs", "lead_packs"}
PROPOSED = {"ads", "downloads", "badges", "trust", "stickers"}  # §7 ad rate card: disabled sandbox SKUs until the owner approves; CPL is leads.valid_lead_response
ADS_CPL = "leads.valid_lead_response"
RANGE = {"service": (100, 900), "pack": (1000, 100_000), "review": (4900, 4900), "joining": (100, 10_000_000), "site_download": (100, 1_000_000)}
# Owner, 29 Dec 2026: one line of the ₹1–₹9 services costs LoopVib more than ₹9 each time, because a person checks the papers.
CODE_RANGE = {"jobs.professional_verification_review": (100, 4900)}
def live_range(section: str, code: str) -> tuple[int, int] | None:
    """The lowest and highest amount this line may have, in paise; None: no approved range for this kind of fee yet."""
    return CODE_RANGE.get(code) or RANGE.get(META[section]["feeType"])


def graduated(tiers: list[dict], qty: int) -> dict:
    """Back-compat wrapper over the slab engine (graduated tiers)."""
    from .slabs import compute
    return compute({"type": "graduated", "tiers": tiers}, qty)
_SVC = dict(payer="buyer", beneficiary="platform", unit="item", channel="app_web", taxClass="gst_inclusive_pending_ca_review",
            refundPolicy="refund_if_not_delivered", entitlement="one_service", feeType="service")
META: dict[str, dict] = {
    "jobs": {**_SVC, "module": "work", "unit": "posting", "entitlement": "one_posting"},
    "meetings": {**_SVC, "module": "work", "unit": "meeting", "entitlement": "one_meeting"},
    "leads": {**_SVC, "module": "reach", "unit": "form_or_valid_response", "payer": "advertiser", "entitlement": "lead_tools",
              "refundPolicy": "invalid_leads_reversed"},
    "badges": {**_SVC, "module": "work", "unit": "review", "feeType": "badge_review", "entitlement": "one_badge_review",
               "refundPolicy": "refund_if_review_not_performed"},
    "verification": {**_SVC, "module": "work", "unit": "review", "feeType": "review", "entitlement": "one_review",
                     "refundPolicy": "refund_if_review_not_performed"},
    "company_jobs": {**_SVC, "module": "work", "unit": "posting", "payer": "employer", "entitlement": "one_posting"},
    "company_meetings": {**_SVC, "module": "work", "unit": "meeting", "payer": "employer", "entitlement": "one_meeting"},
    "trust": {**_SVC, "module": "trust", "unit": "seal_or_check", "feeType": "trust", "entitlement": "one_seal_or_check", "refundPolicy": "check_refunded_if_not_approved"},
    "credit_packs": {**_SVC, "module": "wallet", "unit": "pack", "feeType": "pack", "entitlement": "service_credits",
                     "refundPolicy": "unused_credits_refundable_no_cash_out"},
    "join": {**_SVC, "module": "account", "unit": "account", "feeType": "joining", "entitlement": "account_open", "refundPolicy": "joining_fee_rule"},
    "magic": {**_SVC, "module": "glow", "unit": "edit", "entitlement": "one_edit", "refundPolicy": "not_charged_if_failed"},
    "stickers": {**_SVC, "module": "glow", "unit": "sticker_pack", "feeType": "sticker_pack", "entitlement": "one_pack", "refundPolicy": "refund_if_not_delivered"},
    "sites": {**_SVC, "module": "sites", "unit": "site_file", "feeType": "site_download", "entitlement": "one_site_file", "refundPolicy": "refund_if_not_delivered"},
    "downloads": {**_SVC, "module": "glow", "unit": "media_item", "payer": "viewer", "beneficiary": "creator_and_platform",
                  "feeType": "media_unlock", "entitlement": "per_media_item", "refundPolicy": "refund_if_not_delivered"},
    "ads": {**_SVC, "module": "reach", "unit": "per_rate_card_unit", "payer": "advertiser", "channel": "glow_and_approved_web",
            "feeType": "ad_rate", "entitlement": "valid_delivery_only", "refundPolicy": "unspent_budget_refundable"},
    **{k: {**_SVC, "module": "reach", "unit": "package", "payer": "advertiser", "feeType": "historical", "entitlement": "none",
           "refundPolicy": "not_sold"} for k in HISTORICAL},
}

HUSH_PLACEMENT_SKU = {f"hush_{n}": f"ads.hush_{n}_placement_rate" for n in ("inbox", "moods", "channels", "directory")}

# Owner approval 28 Nov 2026 (to vibeloop3, "Glow ad rates as proposed"): the §7 Glow / approved-web ad rate card goes
# live at exactly these amounts. Any other amount needs a new owner approval. Hush placement SKUs, platform/agency
# fees, badge reviews and media unlocks stay PROPOSED. CPL is leads.valid_lead_response (₹1, already approved).
OWNER_APPROVED: dict[str, int] = {f"ads.{k}": v for k, v in {
    "campaign_setup": 500, "optional_creative_review": 0, "minimum_campaign_budget": 5000,
    "cpm_per_1000_valid_impressions": 2000, "cpc_per_valid_click": 200, "cpv_per_qualified_view": 100,
    "cpi_per_attributed_valid_install": 500, "cpa_per_approved_conversion": 1000, "fixed_placement_per_day": 9900}.items()}
# Owner, 29 Dec 2026: these amounts too. Only a second yes: the live price stays until two people publish the new one.
OWNER_ALSO: dict[str, tuple[int, ...]] = {"ads.minimum_campaign_budget": (10000,), "ads.cpm_per_1000_valid_impressions": (15000,)}
def approved_amounts(code: str) -> tuple[int, ...]: return (OWNER_APPROVED[code], *OWNER_ALSO.get(code, ()))

def status_of(section: str, code: str | None = None) -> str:
    if code in OWNER_APPROVED: return "approved"
    return "historical" if section in HISTORICAL else "proposed" if section in PROPOSED else "approved"

def _in_range(section: str, code: str, price: int) -> bool:
    if code in OWNER_APPROVED: return price in approved_amounts(code)
    r = live_range(section, code)
    return r is not None and r[0] <= price <= r[1]

def check_live(section: str, code: str, price: int, active: bool, slab: dict | None = None):
    """Refuse any state that would put an unapproved amount live (the base price and every unit price of its slab)."""
    if not active: return
    if code.startswith("downloads.watermark_free"):
        from . import watermark as WM
        if not WM.burned_in(): raise HTTPException(409, f"{code}: watermark-free needs §4 burned-in files first")
    if slab:
        if code in OWNER_APPROVED: raise HTTPException(409, f"{code}: owner-approved fixed rate — no slab without a new approval")
        from .slabs import unit_amounts
        for x in unit_amounts(slab):
            if x: check_live(section, code, x, True)
    st = status_of(section, code)
    if st != "approved": raise HTTPException(409, f"{code}: {st} line — reference only, cannot be activated")
    if code in OWNER_APPROVED:
        if price not in approved_amounts(code): raise HTTPException(409, f"{code}: the owner approved {' or '.join(f'₹{x / 100:g}' for x in approved_amounts(code))}; a different amount needs a new approval")
        return
    if (r := live_range(section, code)) is None: raise HTTPException(409, f"{code}: no owner-approved price range for this fee type yet")
    lo, hi = r
    if not lo <= price <= hi: raise HTTPException(409, f"{code}: ₹{price / 100:g} is outside the approved range ₹{lo / 100:g}–₹{hi / 100:g}")
NOTE = {"downloads": "One photo or video, no watermark. The creator chooses whether buyers get the private original or a clean copy of the public post; a clean copy is not exclusive",
        "installs": "Historical reference only — not sold; installs are never guaranteed", "company_installs": "Historical reference only — not sold; installs are never guaranteed",
        "lead_packs": "Historical reference only — leads are ₹1 per valid response from a prepaid budget",
        "company_jobs": "Media budget, if any, is separate", "company_meetings": "Candidates never pay an interview fee", "verification": "Refunded if no review is carried out; paying does not guarantee approval",
        "credit_packs": "Prepaid service credits: non-transferable, no cash-out"}

def _seed_live(section: str, code: str, price: int) -> bool:
    """Only approved prices are live (owner India pricing spec 28 Nov, vlq #323): a seeded line starts ON only if check_live would let it
    go live (approved status, inside the approved range / the owner-approved amount). Everything else is seeded OFF as a sandbox SKU;
    publishing it as active is refused (409) and a rollback can't switch it back on (_rollback_plan)."""
    try: check_live(section, code, price, True); return True
    except HTTPException: return False

def code_of(section: str, name: str) -> str: return TRUST_NAMES[name] if section == "trust" and name in TRUST_NAMES else f"{section}.{re.sub(r'[^a-z0-9]+', '_', name.lower().replace(',', '')).strip('_')}"[:60]


class PriceItem(Base):
    __tablename__ = "price_items"
    code: Mapped[str] = mapped_column(String(60), primary_key=True)
    section: Mapped[str] = mapped_column(String(20), index=True); audience: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(80)); price: Mapped[int] = mapped_column(Integer)  # paise, GST-inclusive
    refundable: Mapped[bool] = mapped_column(Boolean, default=False); active: Mapped[bool] = mapped_column(Boolean, default=True)
    draft: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # unpublished {price?, active?, name?}
    draft_by: Mapped[str] = mapped_column(String(120), default=""); order_no: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class PriceBookVersion(Base):
    __tablename__ = "price_book_versions"
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot: Mapped[dict] = mapped_column(JSON)  # {code: {price, active, name}}
    note: Mapped[str] = mapped_column(String(300), default=""); by: Mapped[str] = mapped_column(String(120), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class ServiceQuote(Base):
    __tablename__ = "service_quotes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("qte"))
    user_id: Mapped[str] = mapped_column(String(40), index=True); book_version: Mapped[int] = mapped_column(Integer)
    lines: Mapped[list] = mapped_column(JSON); subtotal: Mapped[int] = mapped_column(Integer); discount: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer); expires_at: Mapped[int] = mapped_column(BigInteger)
    order_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class OrderLine(Base):
    __tablename__ = "order_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(40), index=True); code: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(80)); unit_price: Mapped[int] = mapped_column(Integer); qty: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer); refundable: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | paid | refunded


def slab_of(db: Session, code: str) -> dict | None:
    r = db.get(M.KV, ("priceSlabs", code)); return r.value if r else None

def _snap(items) -> dict:
    """Book version snapshot, incl. each item's live slab (rollback restores it for FUTURE quotes only)."""
    from sqlalchemy.orm import object_session
    out = {}
    for i in items:
        sl = slab_of(object_session(i), i.code)
        out[i.code] = {"price": i.price, "active": i.active, "name": i.name, **({"slab": sl} if sl else {})}
    return out

def _set_slab(db: Session, code: str, slab: dict | None):
    r = db.get(M.KV, ("priceSlabs", code))
    if slab is None:
        if r: db.delete(r)
    else: db.merge(M.KV(ns="priceSlabs", key=code, value=slab))
    db.flush()

def ensure(db: Session) -> int:
    """Seed Appendix B once (as version 1); returns the current book version. Two requests at once: on Postgres the second
    waits for the first (a lock held to the end of the transaction) and then reads what the first wrote, so the same version
    or line is never written twice (vibeloop5 M1). Only a book that needs writing takes the lock (M2)."""
    v = db.scalar(select(func.max(PriceBookVersion.version)))
    if v and not _needs_work(db): return v      # the steady state: no lock, so quotes and checkouts never queue (vibeloop5 M2)
    if db.get_bind().dialect.name == "postgresql": db.execute(text("SELECT pg_advisory_xact_lock(hashtext('price_book.ensure'))"))
    v = db.scalar(select(func.max(PriceBookVersion.version)))      # read again under the lock: another request may have done it
    if v: return _reconcile(db, _fill_missing(db, v))
    items = []
    for n, (s, aud, name, rupees, ref) in enumerate(SEED):
        c = code_of(s, name)
        if not db.get(PriceItem, c): items.append(PriceItem(code=c, section=s, audience=aud, name=name, price=rupees * 100, refundable=ref,
                                                     active=_seed_live(s, c, rupees * 100), order_no=n))
    db.add_all(items); db.flush()
    db.add(PriceBookVersion(version=1, snapshot=_snap(db.scalars(select(PriceItem))), note="Appendix B launch prices", by="system")); db.flush()
    return 1

def _bad_lines(db: Session) -> list:
    """Live lines the approved amounts don't allow (what _reconcile switches off or caps)."""
    return [i for i in db.scalars(select(PriceItem).where(PriceItem.active.is_(True)))
            if status_of(i.section, i.code) != "approved" or not _in_range(i.section, i.code, i.price)]

def _needs_work(db: Session) -> bool:
    """Read only: would ensure() write anything (a missing seeded line, or a live line the approved amounts don't allow)?"""
    return bool(seed_codes() - set(db.scalars(select(PriceItem.code)))) or bool(_bad_lines(db))

def _fill_missing(db: Session, v: int) -> int:
    """A book with versions but without some seeded lines (lost rows, a partial restore): the missing lines come back OFF,
    at their seed price, as a new version. Like _reconcile it never switches a line on: that still needs a second person."""
    have = set(db.scalars(select(PriceItem.code)))
    miss = [(n, s, aud, name, rupees, ref) for n, (s, aud, name, rupees, ref) in enumerate(SEED) if code_of(s, name) not in have]
    if not miss: return v
    db.add_all([PriceItem(code=code_of(s, name), section=s, audience=aud, name=name, price=rupees * 100, refundable=ref, active=False, order_no=n) for n, s, aud, name, rupees, ref in miss]); db.flush()
    v += 1
    db.add(PriceBookVersion(version=v, snapshot=_snap(db.scalars(select(PriceItem))), note=f"System: {len(miss)} missing lines added, off", by="system"))
    audit(db, "system", "price.fill_missing", f"v{v} {len(miss)} lines off: {', '.join(code_of(s, name) for _, s, _a, name, _r, _f in miss)}"[:300])
    db.flush(); return v

def _reconcile(db: Session, v: int) -> int:
    """A book seeded before the India pricing spec: switch off historical lines, cap out-of-range live prices (new
    version; accepted quotes/orders keep their own snapshot — never retroactive)."""
    bad = _bad_lines(db)
    if not bad: return v
    did = []
    for i in bad:
        ok = None
        if i.code in OWNER_APPROVED: ok = OWNER_APPROVED[i.code]
        elif status_of(i.section, i.code) == "approved" and (r := live_range(i.section, i.code)): ok = max(r[0], min(i.price, r[1]))
        was = i.price
        # This runs when a page is read, with nobody approving: it may lower a price or switch a line off, never raise one or switch one on.
        if ok is not None and ok < i.price: i.price = ok
        else: i.active = False
        did.append(f"{i.code}: {'off' if not i.active else f'{was} to {i.price} paise'}"); i.updated_at = M.now_ms()
    v += 1
    db.add(PriceBookVersion(version=v, snapshot=_snap(db.scalars(select(PriceItem))), note=f"System: not allowed under the approved amounts. {'; '.join(did)}"[:300], by="system"))
    audit(db, "system", "price.reconcile", f"v{v} {'; '.join(did)}"[:300])
    db.flush(); return v

def _slabs(db: Session) -> dict: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "priceSlabs"))}      # all of them in one read, for a whole list

def _can_be_live(i: PriceItem, slabs: dict | None = None) -> dict:
    """Would publish accept this line as live (draft over current)? Same check_live, so the page never has its own copy."""
    from sqlalchemy.orm import object_session
    d = i.draft or {}; slab = d["slab"] if "slab" in d else slabs.get(i.code) if slabs is not None else slab_of(object_session(i), i.code)
    try: check_live(i.section, i.code, d.get("price", i.price), True, slab); return {"canBeLive": True, "whyNot": None}
    except HTTPException as e: return {"canBeLive": False, "whyNot": str(e.detail)}

def ij(i: PriceItem, admin: bool = False, slabs: dict | None = None) -> dict:
    d = {"code": i.code, "section": i.section, "audience": i.audience, "name": i.name, "price": i.price, "refundable": i.refundable, "note": NOTE.get(i.section),
         "status": status_of(i.section, i.code), **META.get(i.section, {})}
    from sqlalchemy.orm import object_session
    if (sl := slabs.get(i.code) if slabs is not None else slab_of(object_session(i), i.code)): d["slab"] = sl
    if admin: d |= {"active": i.active, "draft": i.draft, "draftBy": i.draft_by or None, "updatedAt": i.updated_at, **_can_be_live(i, slabs)}
    return d

_SEED_CODES: frozenset[str] = frozenset()
def seed_codes() -> frozenset[str]:
    global _SEED_CODES
    if not _SEED_CODES: _SEED_CODES = frozenset(code_of(s, name) for s, _a, name, _r, _f in SEED)
    return _SEED_CODES

def _item(db: Session, code: str) -> PriceItem:
    i = db.get(PriceItem, code)
    if not i and code in seed_codes(): ensure(db); i = db.get(PriceItem, code)      # a fresh or partial book is filled on first read; any other code is a plain 404 (vibeloop5 L1)
    if not i: raise HTTPException(404, "Unknown price item")
    return i


# ---------------- user-set price ranges (owner decision P-07) ----------------
# ₹1–₹9 is the PLATFORM fee only. For prices users set themselves (professional services, creator items) the admin
# sets an allowed min–max per category; the user picks inside it; the server refuses anything outside. One store
# (KV ns priceRanges), maker-checker "policy", audited. Categories without a range fail closed.
CAT_RE = r"^[a-z][a-z0-9_.]{1,39}$"

def ranges(db: Session) -> dict:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "priceRanges"))}

def range_of(db: Session, category: str) -> dict | None:
    """{"min": paise, "max": paise} or None when the admin hasn't set one. Keys e.g. "service_range.coaching"."""
    r = db.get(M.KV, ("priceRanges", category))
    return {"min": int(r.value["min"]), "max": int(r.value["max"])} if r else None

def check_range(db: Session, category: str, amount: int) -> None:
    """Call before saving any user-set price. Raises 409 when no range is set or the amount is outside it."""
    r = db.get(M.KV, ("priceRanges", category))
    if not r: raise HTTPException(409, f"No allowed price range is set for {category} yet")
    lo, hi = int(r.value["min"]), int(r.value["max"])
    if not lo <= int(amount) <= hi: raise HTTPException(400, f"Price must be between ₹{lo / 100:,.0f} and ₹{hi / 100:,.0f}")

def within_range(db: Session, category: str, amount: int) -> None:
    """L865: a price a person sets is refused outside the admin's range for its category; no range set = no limit here yet (sessions, services,
    store items were sold before ranges existed: fail-closed would stop them all). Categories: session, service, store_item."""
    r = range_of(db, category)
    if r and amount and not r["min"] <= int(amount) <= r["max"]: raise HTTPException(400, f"Price must be between ₹{r['min'] / 100:,.0f} and ₹{r['max'] / 100:,.0f}")

class RangeIn(BaseModel):
    min: int = Field(ge=100, le=100_000_000); max: int = Field(ge=100, le=100_000_000); note: str = Field(default="", max_length=200)

@router.get("/pricing/ranges")
def public_ranges(db: Session = Depends(get_db)):
    """What users may charge, per category (the app shows the allowed band)."""
    return {"currency": "INR", "ranges": {k: {"min": v["min"], "max": v["max"]} for k, v in ranges(db).items()}}

@router.get("/admin/prices/ranges")
def admin_ranges(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return ranges(db)

@router.put("/admin/prices/ranges/{category}")
def put_range(category: str, b: RangeIn, a: M.User = Depends(perm("pricing.approve")), db: Session = Depends(get_db)):
    if not re.match(CAT_RE, category): raise HTTPException(400, "Category: lowercase letters, digits, _ or .")
    if b.min > b.max: raise HTTPException(400, "min must be ≤ max")
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "policy", "prices.range", {"category": category, **b.model_dump()}, 0, f"price range {category} ₹{b.min / 100:g}–₹{b.max / 100:g}: {b.note}"[:300], always=True)): return g
    old = db.get(M.KV, ("priceRanges", category))
    db.merge(M.KV(ns="priceRanges", key=category, value={"min": b.min, "max": b.max, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "price.range", f"{category} {old.value if old else None} -> {b.min}-{b.max} {b.note}"[:300]); db.commit()
    return {"category": category, "min": b.min, "max": b.max}

# ---------------- location + time price rules (owner 29 Nov: admin complete control, item 4) ----------------
# Per SKU, in KV ns priceRules. A rule = {id, states:[TN…], zones:[IN-SOUTH…], startAt, endAt (ms, IST dates in the
# admin UI), price (paise), note}. Add/delete ALWAYS need a second person (owner 29 Nov); any amount ₹0–₹1,00,000 (owner decision 29 Nov), on live
# SKUs only, note required, every change audited. At quote time the most specific
# matching rule wins (state > zone > all-India), newest first on a tie; the price is frozen into the quote line, so
# accepted quotes and orders never change.
import uuid as _uuid

def rules(db: Session, code: str) -> list[dict]:
    r = db.get(M.KV, ("priceRules", code)); return list(r.value) if r else []

def _where(db: Session, u: M.User) -> dict:
    from . import config_resolver as R
    st = ((u.profile or {}).get("state") or getattr(u, "state", "") or "").strip().upper()   # same order as gst.state_of_user
    try: zone = R.resolve(db, u).get("resolvedFor", {}).get("zone", "")
    except Exception: zone = ""
    from .geo_india import GeoDistrict, where_of
    w = where_of(db, u); d = db.get(GeoDistrict, w["city"]) if w["city"] else None; name = d.name if d else ""      # the home place they chose (no GPS): its PIN code and district
    return {"state": st or w["state"], "zone": zone, "now": M.now_ms(), "person": u.id, "area": w["pin"], "district": name, "city": str((u.profile or {}).get("city") or name)}

OWN = {"people": ("person", 7), "areas": ("area", 6), "cities": ("city", 5), "districts": ("district", 4)}

def any_rules(db: Session, code: str) -> bool:
    from .place_prices import chain
    return db.scalar(select(M.KV.key).where(M.KV.ns == "priceRules", M.KV.key.in_(chain(code)), func.json_array_length(M.KV.value) > 0).limit(1)) is not None

def rule_for(db: Session, code: str, where: dict, base: int | None = None, book: dict | None = None) -> dict | None:
    """The rule for this price at this place: its own, else its group's, else the one for every price (place_prices.chain). A percentage is worked out from the base price."""
    from .place_prices import chain
    ks = chain(code)
    if book is None: book = {r.key: list(r.value or []) for r in db.scalars(select(M.KV).where(M.KV.ns == "priceRules", M.KV.key.in_(ks)))}
    r = next((x for k in ks if (x := _best(book.get(k) or [], where))), None)
    if r is None or r.get("pct") is None: return r
    if base is None: i = db.get(PriceItem, code); base = i.price if i else 0
    return {**r, "price": by_pct(base, r["pct"])}

def by_pct(amount: int, pct: int) -> int: return amount * (100 + pct) // 100

def _best(rows: list[dict], where: dict) -> dict | None:
    from .india_states import codes
    best = None; best_rank = -1; mine_states = codes(where.get("state"))
    for r in rows:
        if r.get("startAt") and where["now"] < r["startAt"]: continue
        if r.get("endAt") and where["now"] >= r["endAt"]: continue
        if (own := next((k for k in OWN if r.get(k)), None)):      # one person, a PIN code, a city, a district
            mine = str(where.get(OWN[own][0]) or "").strip(); mine = mine if own == "people" else mine.casefold()
            if not mine or mine not in r[own]: continue
            rank = OWN[own][1]
        elif r.get("states"):
            if not mine_states & set(r["states"]): continue
            rank = 3
        elif r.get("zones"):
            if where["zone"] not in r["zones"]: continue
            rank = 2
        else: rank = 1
        if rank > best_rank or (rank == best_rank and r.get("at", 0) > best.get("at", 0)): best, best_rank = r, rank
    return best

class RuleIn(BaseModel):
    price: int | None = Field(default=None, ge=0, le=10_000_000); pct: int | None = Field(default=None, ge=-90, le=200)      # one of the two: the price there, or so much per cent more or less than the usual one
    slab: dict | None = None      # prices by quantity at this place (slabs.py); only for a price-book line
    states: list[__import__('app.india_types', fromlist=['INState']).INState] = Field(default_factory=list, max_length=40)
    zones: list[str] = Field(default_factory=list, max_length=20); startAt: int | None = None; endAt: int | None = None
    note: str = Field(default="", max_length=200)
    people: list[str] = Field(default_factory=list, max_length=100); areas: list[str] = Field(default_factory=list, max_length=200)
    cities: list[str] = Field(default_factory=list, max_length=100); districts: list[str] = Field(default_factory=list, max_length=100)

def _seen(db: Session, i: PriceItem) -> dict:
    """What the requester was looking at. If any of it changed by approval time, the request fails and must be asked again."""
    return {"price": i.price, "active": i.active, "slab": slab_of(db, i.code), "rules": rules(db, i.code)}

# Their own routes under pricing permissions: the general approvals page needs finance.write, which finance_approver lacks.
RULE_TARGETS = ("prices.range", "prices.rule_add", "prices.rule_delete", "prices.publish", "prices.rollback", "plans.set", "plans.meta", "plans.move", "plans.seats", "rules.change", "pay.parts")   # plans: routes_money, plan_extras

# Everyone who touched a draft, by user id: draft_by keeps only the last handle, and a handle can change.
def _authors(db: Session, code: str) -> list[str]:
    r = db.get(M.KV, ("priceDraftBy", code), populate_existing=True); return list(r.value.get("ids", [])) if r else []

def _add_author(db: Session, code: str, uid: str):
    db.flush(); db.merge(M.KV(ns="priceDraftBy", key=code, value={"ids": sorted({*_authors(db, code), uid})}))

def _clear_authors(db: Session, code: str):
    if (r := db.get(M.KV, ("priceDraftBy", code))): db.delete(r)

def _wrote(db: Session, i: "PriceItem", a: M.User) -> bool:
    """Did this person touch the draft? A draft from before ids were kept is matched by every handle the person has had."""
    if (ids := _authors(db, i.code)): return a.id in ids
    old = set(db.scalars(select(M.HandleChange.old).where(M.HandleChange.user_id == a.id))) if hasattr(M.HandleChange, "old") else set()
    return i.draft_by in {a.handle, *old}

def _book(db: Session) -> dict:
    """Every live line and its rules, as it stands."""
    return {i.code: {"price": i.price, "active": i.active, "name": i.name, "slab": slab_of(db, i.code), "rules": rules(db, i.code)} for i in db.scalars(select(PriceItem))}

def _rollback_plan(db: Session, x: "PriceBookVersion") -> dict:
    """What every line becomes; only lines that change. why: newer than that version, or no longer allowed (both are switched off)."""
    out = {}
    for i in db.scalars(select(PriceItem).order_by(PriceItem.order_no, PriceItem.code)):
        live = {"price": i.price, "active": i.active, "name": i.name, "slab": slab_of(db, i.code)}
        s, why = x.snapshot.get(i.code), None
        if s:
            to = {"price": s["price"], "active": s["active"], "name": s["name"], "slab": s.get("slab")}
            try: check_live(i.section, i.code, to["price"], to["active"], to["slab"])
            except HTTPException: to["active"], why = False, "no longer allowed"
        else: to, why = {**live, "active": False}, "newer than that version"
        if to != live: out[i.code] = {"live": live, "to": to, **({"why": why} if why else {})}
    return out

def _someone_else_approves(db: Session, a: M.User) -> bool:
    from .perms import STAFF_ROLES, user_perms
    return any(u.id != a.id and (u.role == "owner" or "pricing.approve" in user_perms(db, u))
               for u in db.scalars(select(M.User).where(M.User.role.in_((*STAFF_ROLES, "custom")), M.User.suspended.is_(False))))

def _seen_drafts(db: Session, drafts) -> dict:
    """Every draft in full, who wrote it, and the live line it replaces: the approver publishes exactly this or nothing."""
    return {i.code: {"draft": i.draft, "by": i.draft_by, "live": {"price": i.price, "active": i.active, "name": i.name, "slab": slab_of(db, i.code)}} for i in drafts}

def _book_version(db: Session) -> int: return db.scalar(select(func.max(PriceBookVersion.version))) or 0

def _one_pending(db: Session):
    """One whole-book change waits at a time: two would each be approved against a book the other is about to change."""
    from sqlalchemy import text
    from . import makerchecker as MC
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('price-book-change'))")); MC.expire_old(db)
    if db.scalar(select(MC.ApprovalRequest.id).where(MC.ApprovalRequest.status == "pending", MC.ApprovalRequest.target.in_(("prices.publish", "prices.rollback"))).limit(1)):
        raise HTTPException(409, "A publish or rollback is already waiting for a second person. Approve, reject or cancel it first")

def _rule_request(db: Session, rid: str):
    from . import makerchecker as MC
    r = db.get(MC.ApprovalRequest, rid)
    if not r or r.target not in RULE_TARGETS: raise HTTPException(404, "Request not found")
    return r

@router.get("/admin/prices/rule-requests")
def rule_requests(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Pending rule changes: who asked, what, and when each one expires. canApprove is false for your own."""
    from . import makerchecker as MC
    from .perms import user_perms
    MC.expire_old(db); db.commit()
    hrs = MC.settings(db)["expiryHours"]; may = a.role == "owner" or "pricing.approve" in user_perms(db, a)
    return [{**MC.req_json(r), "expiresAt": r.at + hrs * 3_600_000, "mine": r.requested_by == a.id, "canApprove": may and r.requested_by != a.id}
            for r in db.scalars(select(MC.ApprovalRequest).where(MC.ApprovalRequest.status == "pending", MC.ApprovalRequest.target.in_(RULE_TARGETS)).order_by(MC.ApprovalRequest.at))]

class RuleNote(BaseModel): note: str = Field(default="", max_length=300)

@router.post("/admin/prices/rule-requests/{rid}/approve")
def rule_approve(rid: str, b: RuleNote | None = None, a: M.User = Depends(perm("pricing.approve")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    _rule_request(db, rid); return MC.req_json(MC.decide(db, rid, a, True, b.note if b else ""))

@router.post("/admin/prices/rule-requests/{rid}/reject")
def rule_reject(rid: str, b: RuleNote, a: M.User = Depends(perm("pricing.approve")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    if len(b.note.strip()) < 3: raise HTTPException(400, "Say why it's rejected")
    _rule_request(db, rid); return MC.req_json(MC.decide(db, rid, a, False, b.note))

@router.post("/admin/prices/rule-requests/{rid}/cancel")
def rule_cancel(rid: str, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    _rule_request(db, rid); r = db.get(MC.ApprovalRequest, rid, with_for_update=True, populate_existing=True)
    if r.requested_by != a.id: raise HTTPException(403, "You can only cancel your own request")
    if r.status != "pending": raise HTTPException(409, f"Request is {r.status}")
    r.status, r.decided_by, r.decided_at, r.note = "rejected", a.handle, M.now_ms(), "cancelled by requester"
    audit(db, a.handle, "approval.cancel", f"{r.id} {r.target}"); db.commit(); return MC.req_json(r)

def _any(db: Session, code: str):
    """A line of the price book, or a price or group outside it (place_prices)."""
    from .place_prices import find
    if ":" not in code: return _item(db, code)
    if (x := find(db, code)) is None: raise HTTPException(404, "Unknown price item")
    return x

def _say(r: dict) -> str: return f"{r['pct']:+d}%" if r.get("pct") is not None else f"₹{(r['price'] or 0) / 100:g}" + (" with tiers" if r.get("slab") else "")

@router.get("/admin/prices/{code}/rules")
def list_rules(code: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _any(db, code); return rules(db, code)

@router.post("/admin/prices/{code}/rules")
def add_rule(code: str, b: RuleIn, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):
    ensure(db); i = _any(db, code); other = ":" in code
    own = {k: sorted({str(x).strip() if k == "people" else str(x).strip().casefold() for x in getattr(b, k)} - {""}) for k in OWN if getattr(b, k)}
    if (b.price is None) == (b.pct is None): raise HTTPException(400, "Give a price, or a percentage more or less")
    if b.pct == 0: raise HTTPException(400, "0% changes nothing")
    if i.section == "all" and b.pct is None: raise HTTPException(400, "A rule for a whole group is a percentage")
    if other and b.price is not None and b.price < 100: raise HTTPException(400, "The price is at least ₹1")
    if i.section == "join" and b.pct is not None: raise HTTPException(400, "The joining fee takes a price, not a percentage")
    if b.slab:
        from .slabs import SlabError, validate
        if (other and i.section != "seats") or i.section == "join" or b.pct is not None: raise HTTPException(400, "Tiers go with a price of the price book, not with a percentage")
        try: validate(b.slab)
        except SlabError as e: raise HTTPException(400, str(e))
        if i.section == "seats":
            from .plan_seats import check_rule
            if (no := check_rule(b.slab)): raise HTTPException(400, no)
    if own and (len(own) > 1 or b.states or b.zones): raise HTTPException(400, "Pick one: people, PIN codes, cities, districts, states or zones")
    if any(not re.fullmatch(r"[1-9][0-9]{5}", x) for x in own.get("areas", [])): raise HTTPException(400, "A PIN code has six digits")
    if any(len(x) > 60 for xs in own.values() for x in xs): raise HTTPException(400, "A name is too long")
    if any(not db.get(M.User, x) for x in own.get("people", [])): raise HTTPException(404, "No such person")
    if b.states and b.zones: raise HTTPException(400, "Pick states or zones, not both")
    if b.startAt and b.endAt and b.endAt <= b.startAt: raise HTTPException(400, "End must be after start")
    if any(not re.fullmatch(r"[A-Z]{2}", s.strip().upper()) for s in b.states): raise HTTPException(400, "States are 2-letter codes like TN")
    # Owner decision 29 Nov (.coord/OWNER_DECISION_FEE_RULE_AMOUNTS_2026-11-29.md): rule amounts are free (₹0–₹1,00,000,
    # INR paise) — no approved-range / locked-amount check — but only for SKUs that can be live, with a reason note.
    st = "approved" if other else status_of(i.section, code)
    if st != "approved": raise HTTPException(409, f"{code}: {st} price — it is off, so a rule can't apply")
    if len(b.note.strip()) < 3: raise HTTPException(400, "Add a short note saying why (shown in the audit log)")
    if b.endAt and b.endAt <= M.now_ms(): raise HTTPException(400, "That end date has already passed")
    from . import makerchecker as MC   # owner, 29 Nov: adding or deleting a rule always needs a second person
    if (g := MC.gate(db, a, "policy", "prices.rule_add", {"code": code, "seen": _seen(db, i), **b.model_dump()}, b.price or 0, f"add price rule {code} {_say(b.model_dump())} {','.join(b.states or b.zones or next(iter(own.values()), [])) or 'all India'}: {b.note}", always=True)): return g
    rows = rules(db, code)
    if len(rows) >= 50: raise HTTPException(409, "Up to 50 rules per price")
    r = {"id": _uuid.uuid4().hex[:10], "price": b.price, **({"pct": b.pct} if b.pct is not None else {}), **({"slab": b.slab} if b.slab else {}), "states": sorted({s.strip().upper() for s in b.states}), "zones": b.zones,
         "startAt": b.startAt, "endAt": b.endAt, "note": b.note.strip(), "by": a.handle, "at": M.now_ms(), **own}
    db.merge(M.KV(ns="priceRules", key=code, value=[*rows, r]))
    audit(db, a.handle, "price.rule_add", f"{code} {r['id']} {_say(r)} states={r['states']} zones={b.zones} {b.startAt}-{b.endAt} {b.note}"[:300]); db.commit()
    return r

@router.delete("/admin/prices/{code}/rules/{rid}")
def delete_rule(code: str, rid: str, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):
    rows = rules(db, code); keep = [r for r in rows if r["id"] != rid]
    if len(keep) == len(rows): raise HTTPException(404, "Rule not found")
    from . import makerchecker as MC
    i = _any(db, code); gone = next(r for r in rows if r["id"] == rid)
    if (g := MC.gate(db, a, "policy", "prices.rule_delete", {"code": code, "rid": rid, "seen": _seen(db, i)}, gone["price"] or 0, f"delete price rule {code} {_say(gone)} {','.join(gone['states'] or gone['zones']) or 'all India'}: {gone.get('note', '')}", always=True)): return g
    db.merge(M.KV(ns="priceRules", key=code, value=keep)); audit(db, a.handle, "price.rule_delete", f"{code} {rid}"); db.commit()
    return {"deleted": rid}

# ---------------- users ----------------
@router.get("/pricing")
def pricing(section: str | None = Query(None, max_length=20), authorization: str = Header(default=""), db: Session = Depends(get_db)):
    v = ensure(db); q = select(PriceItem).where(PriceItem.active.is_(True)).order_by(PriceItem.order_no)
    if section: q = q.where(PriceItem.section == section)
    sl = _slabs(db); out = {"version": v, "currency": "INR", "gstInclusive": True, "minDirect": MIN_DIRECT, "items": [ij(i, slabs=sl) for i in db.scalars(q)]}
    from .routes_config import optional_user
    u = optional_user(db, authorization) if authorization else None; where = _where(db, u) if u else None
    from .place_prices import chain
    book = {r.key: list(r.value or []) for r in db.scalars(select(M.KV).where(M.KV.ns == "priceRules"))}
    for d in out["items"]:
        r = rule_for(db, d["code"], where, d["price"], book) if where else None
        if r:
            d["price"], d["ruleApplied"] = r["price"], True; sl = d.pop("slab", None)   # a rule replaces the tiers too, with its own if it has them
            if r.get("slab"): d["slab"] = r["slab"]
            elif sl and r.get("pct") is not None: d["slab"], d["slabPct"] = sl, r["pct"]
        d["priceVaries"] = any(book.get(k) for k in chain(d["code"]))                                  # signed out: the app says it depends on place and time
    db.commit(); return out

class Line(BaseModel):
    code: str = Field(max_length=60); qty: int = Field(default=1, ge=1, le=MAX_QTY)
    ref: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{1,40}:\d{1,2}$")  # per-media SKUs: "<postId>:<item>"
    pack: str | None = Field(default=None, pattern=r"^[a-z0-9_]{2,30}$")            # L199 sticker packs: the pack id (sticker_store)
    site: str | None = Field(default=None, pattern=r"^[a-f0-9]{16}\.(pdf|docx|png|jpg|zip)$")   # LoopVib Sites: "<siteId>.<format>"
REF_SECTIONS = {"downloads"}
class QuoteIn(BaseModel): items: list[Line] = Field(min_length=1, max_length=20)

def _gst(db: Session, total: int, kind: str = "service") -> dict:
    """The GST inside a price, by the same reader as the books (tax_rules.rate_for). No rate set: no GST line."""
    from . import gst
    from .tax_rules import rate_for
    if not gst.on(db) or (bps := rate_for(db, kind)) is None: return {"applied": False, "rateBps": 0, "taxable": total, "tax": 0}
    taxable, tax = gst.split_inclusive(total, bps); return {"applied": True, "rateBps": bps, "taxable": taxable, "tax": tax}

def qj(db: Session, q: ServiceQuote) -> dict:
    return {"id": q.id, "bookVersion": q.book_version, "lines": q.lines, "subtotal": q.subtotal, "discount": q.discount, "gst": _gst(db, q.total),
            "total": q.total, "expiresAt": q.expires_at, "orderId": q.order_id, "payDirect": q.total >= MIN_DIRECT,
            "payWithCredits": not any(x["code"].startswith("credit_packs.") for x in q.lines),
            "message": None if q.total >= MIN_DIRECT else "Amounts under ₹10 are paid with service credits (POST /pricing/quotes/{id}/pay-credits) — buy a credit pack (from ₹10) if you have none."}

@router.post("/pricing/quote")
def quote(b: QuoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adults_only(u); v = ensure(db); lines: dict[str, dict] = {}
    for ln in b.items:
        i = db.get(PriceItem, ln.code)
        if not i or not i.active or i.section == "join": raise HTTPException(400, f"Not available: {ln.code}")
        if (i.section == "stickers") != bool(ln.pack): raise HTTPException(400, f"{ln.code}: pack {'required' if i.section == 'stickers' else 'not allowed'}")
        if (i.section == "sites") != bool(ln.site): raise HTTPException(400, f"{ln.code}: site {'required' if i.section == 'sites' else 'not allowed'}")
        if ln.site:
            from . import sites as SI
            if not SI.for_sale(db, u, ln.site, i.code): raise HTTPException(400, "That download isn't available")
            lines[f"{i.code}|site:{ln.site}"] = {"code": i.code, "name": i.name, "unitPrice": i.price, "qty": 1, "refundable": i.refundable, "site": ln.site}
            continue
        if ln.pack:
            from . import sticker_store as ST
            if not ST.for_sale(db, u, ln.pack, i.code): raise HTTPException(400, "That pack isn't available")
            lines[f"{i.code}|pack:{ln.pack}"] = {"code": i.code, "name": i.name, "unitPrice": i.price, "qty": 1, "refundable": i.refundable, "pack": ln.pack}
            continue
        if (i.section in REF_SECTIONS) != bool(ln.ref): raise HTTPException(400, f"{ln.code}: media reference {'required' if i.section in REF_SECTIONS else 'not allowed'}")
        if ln.ref:
            from . import media_rights as MR
            if not MR.ref_ok(db, u, ln.ref, i.code): raise HTTPException(400, "That media can't be unlocked")
        x = lines.setdefault(f"{i.code}|{ln.ref or ''}", {"code": i.code, "name": i.name, "unitPrice": i.price, "qty": 0, "refundable": i.refundable, **({"ref": ln.ref, "media": MR.ident(db, ln.ref)} if ln.ref else {})})
        x["qty"] = 1 if ln.ref else min(MAX_QTY, x["qty"] + ln.qty)  # one unlock per media item
    from .slabs import compute, SlabError
    where = _where(db, u)
    for x in lines.values():
        rule = rule_for(db, x["code"], where, x["unitPrice"]); pct = rule.get("pct") if rule else None
        if rule: x["unitPrice"], x["rule"] = rule["price"], {"id": rule["id"], "note": rule.get("note", "")}  # location/time rule wins over the base price and slab; frozen into the quote line
        sl = slab_of(db, x["code"]) if not rule or pct is not None else rule.get("slab")
        if sl:
            try: r = compute(sl, x["qty"])
            except SlabError as e: raise HTTPException(400, f"{x['code']}: {e}")
            x["amount"], x["slab"] = r["total"] if pct is None else by_pct(r["total"], pct), {"type": r["type"], "lines": r["lines"]}  # frozen into the quote
        else: x["amount"] = x["unitPrice"] * x["qty"]
    sub = sum(x["amount"] for x in lines.values())
    packs = sum(x["amount"] for x in lines.values() if x["code"].startswith("credit_packs."))
    if packs:
        from . import service_credits as SC
        if SC.balance(db, u.id)["available"] + packs > SC.MAX_BALANCE: raise HTTPException(400, f"Service credits are capped at ₹{SC.MAX_BALANCE // 100:,} — use some first")
    q = ServiceQuote(user_id=u.id, book_version=v, lines=list(lines.values()), subtotal=sub, discount=0, total=sub, expires_at=M.now_ms() + quote_ttl_ms(db))
    db.add(q); db.commit(); return qj(db, q)

def has_order(db: Session, q: ServiceQuote) -> bool:
    """An order the gateway refused never had a payment page, and a cancelled one can't be paid any more: the quote is free again."""
    o = db.get(M.Order, q.order_id) if q.order_id else None
    return bool(q.order_id) and not (o and (o.status == "voided" or o.status == "expired" and o.provider == "upi_direct" or o.status == "failed" and not o.provider_ref))

class ConfirmIn(BaseModel): provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree)$")

@router.post("/pricing/quotes/{qid}/confirm")
def confirm(qid: str, b: ConfirmIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adults_only(u)
    q = db.get(ServiceQuote, qid, with_for_update=True)
    if not q or q.user_id != u.id: raise HTTPException(404, "Quote not found")
    if has_order(db, q): raise HTTPException(409, "This quote already has an order")
    if q.expires_at < M.now_ms(): raise HTTPException(409, "This quote has expired — get a new one")
    if q.book_version != ensure(db): raise HTTPException(409, "Prices changed since this quote — get a new one")
    from . import media_rights as MR
    for x in q.lines:
        if x.get("ref") and (not MR.ref_ok(db, u, x["ref"], x.get("code")) or MR.ident(db, x["ref"]) != x.get("media")): raise HTTPException(409, "That media is no longer available — get a new quote")
    if q.total < MIN_DIRECT: raise HTTPException(409, "Amounts under ₹10 are paid with service credits — buy a credit pack (from ₹10)")
    from .routes_money import create_order
    names = ", ".join(f"{x['name']}×{x['qty']}" for x in q.lines)[:180]
    def link(o):   # in the order's own transaction: a lost answer, a fast payment message or a second way to pay finds the lines and the quote taken
        q.order_id = o.id; db.add_all(OrderLine(order_id=o.id, code=x["code"], name=x["name"], unit_price=x["unitPrice"], qty=x["qty"], amount=x["amount"], refundable=x["refundable"]) for x in q.lines)
    res = create_order(db, u, kind="service", ref_id=q.id, creator_id=None, amount=q.total, currency="INR", provider=b.provider, description=f"LoopVib services: {names}", note=names, on_created=link)
    return {**res, "quote": qj(db, q)}

def adults_only(u: M.User):
    """Owner rule (India-only spec §08/§10): paid services are 18+. Same signal Reach uses for business accounts."""
    from .adult import need_adult; need_adult(u, "Paid services are for adults (18+)")

UNREVIEWED = "verification not reviewed"

def refund_unreviewed(db: Session, order_id: str, reason: str) -> dict | None:
    """The ₹49 verification review is refundable when NO review is performed (expired past SLA, withdrawn before review,
    staff unable to review). Never call it on verified/rejected: payment never buys approval.
    Requests a refund of the paid, refundable lines through the normal refund path (models_recon.Refund "requested" →
    finance returns the money in the provider dashboard and marks it processed → ledger reversal). Idempotent per order.
    Does not commit; the caller commits with its own state change."""
    from . import models_recon as RR
    from .pay_orders import locked
    o = locked(db, order_id)   # two at once: the second finds the first one's refund
    if not o or o.status != "paid": return None
    if db.scalar(select(RR.Refund).where(RR.Refund.order_id == o.id, RR.Refund.reason.like(UNREVIEWED + "%"))): return None
    lines = list(db.scalars(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.refundable.is_(True), OrderLine.status == "paid", OrderLine.code.not_like("credit_packs.%"))))
    from .routes_recon import LIVE, refunded_sum
    amount = min(sum(x.amount for x in lines), o.amount - refunded_sum(db, o.id, LIVE))   # what other refunds of the order left
    if amount <= 0: return None
    r = RR.Refund(order_id=o.id, amount=amount, reason=f"{UNREVIEWED}: {reason.strip()}"[:200], requested_by="system:price_book")
    db.add(r); db.flush(); _SC.paid_back(db, o, r)
    audit(db, "system:price_book", "refund.request", f"{r.id} order {o.id} amount {r.amount} unreviewed"); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked")
    return {"refundId": r.id, "amount": r.amount}

def line_id(x: dict) -> str: return f"{x['code']} {x['ref']}"

def media_lines(db: Session, o: M.Order) -> list[dict]:
    from . import media_rights as MR
    q = db.scalar(select(ServiceQuote).where(ServiceQuote.order_id == o.id)) if o.kind == "service" else None
    kinds = {v: k for k, v in MR.SKU.items()}
    return [{**x, "kind": kinds[x["code"]]} for x in (q.lines if q else []) if x.get("ref") and x["code"] in kinds]

def on_paid(db: Session, o: M.Order):
    """Called from routes_money.mark_paid (verified provider webhook only)."""
    from . import service_credits as SC
    for ln in db.scalars(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.status == "pending")).all():
        ln.status = "paid"
        if ln.code.startswith("credit_packs."): SC.topup(db, o.user_id, ln.amount, o.id, ln.id)      # #173: a paid pack becomes credits, once per line
    q = db.scalar(select(ServiceQuote).where(ServiceQuote.order_id == o.id)) if o.kind == "service" else None
    for x in (q.lines if q else []):
        if x.get("pack") and str(x.get("code", "")).startswith("stickers."):
            from . import sticker_store as ST; ST.grant(db, o.user_id, x["pack"], o.id)     # L199: the ONLY place a pack is given (verified webhook)
        if x.get("site"):
            from . import sites as SI; SI.grant(db, o.user_id, x["site"], o.id)              # LoopVib Sites: the ONLY place a download opens
    lines = media_lines(db, o)
    if not lines: return
    from . import media_rights as MR
    db.execute(select(M.Order.id).where(M.Order.id == o.id).with_for_update())   # two webhooks at once: one at a time
    u = db.get(M.User, o.user_id)
    for x in lines:
        mid = x.get("media")
        if _undelivered(db, o, x) or (mid and MR.granted(db, o.user_id, mid, x["kind"], o.id)): continue   # already settled either way
        if u and MR.deliverable(db, u, x["ref"], x["kind"], mid): MR.grant(db, o.user_id, mid, x["ref"], x["kind"], o.id)
        else: _refund_line(db, o, x)

UNDELIVERED = "media not deliverable"
def _reason(x: dict) -> str: return f"{UNDELIVERED}: {line_id(x)}"[:200]

def _undelivered(db: Session, o: M.Order, x: dict):
    from . import models_recon as RR
    return db.scalar(select(RR.Refund.id).where(RR.Refund.order_id == o.id, RR.Refund.reason == _reason(x)))

def _refund_line(db: Session, o: M.Order, x: dict):
    """The item was deleted, removed or lost between quote and payment: request a refund of this line only."""
    from . import models_recon as RR
    from .routes_recon import refunded_sum, LIVE
    amount = min(x["amount"], o.amount - refunded_sum(db, o.id, LIVE))
    if amount <= 0: return
    r = RR.Refund(order_id=o.id, amount=amount, reason=_reason(x), requested_by="system:price_book"); db.add(r); db.flush()
    if not _SC.paid_back(db, o, r): db.add(M.Notice(user_id=o.user_id, kind="payment", title="Refund requested", body=f"{x['name']}: this media is no longer available. A refund of ₹{amount / 100:g} has been requested.", route="Payments"))
    audit(db, "system:price_book", "refund.request", f"{r.id} order {o.id} amount {amount} {_reason(x)}"[:300]); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked")

# A refund or chargeback takes back exactly the unlocks it paid back. Lines are named by staff, never guessed from an amount.
def refund_line(db: Session, r) -> str | None:
    k = db.get(M.KV, ("refundline", r.id)); return k.value.get("line") if k else None

def pack_lines(db: Session, o: M.Order) -> list[dict]:
    """The order's credit packs, with the id staff name them by, as for media lines."""
    return [{"line": f"{x.code} {x.id}", "name": x.name, "amount": x.amount} for x in db.scalars(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.code.like("credit_packs.%")).order_by(OrderLine.id))] if o.kind == "service" else []

def only_packs(db: Session, o: M.Order) -> bool:
    return bool(pack_lines(db, o)) and not db.scalar(select(OrderLine.id).where(OrderLine.order_id == o.id, OrderLine.code.not_like("credit_packs.%")).limit(1))

def named_lines(db: Session, o: M.Order) -> list[dict]:
    """What a part refund or a part chargeback of this order can name (an order of credit packs only: nothing to choose)."""
    return [{"line": line_id(x), "name": x["name"], "amount": x["amount"]} for x in media_lines(db, o)] + ([] if only_packs(db, o) else pack_lines(db, o))

def credits_in(db: Session, o: M.Order, amount: int, line: str | None, remaining: int) -> int:
    """How many of the order's credits a refund of this amount pays back."""
    from . import service_credits as SC
    packs = pack_lines(db, o)
    if not packs: return 0
    left = SC.pack_left(db, o.user_id, o.id)
    if line: return min(left, amount) if line in [x["line"] for x in packs] else 0
    if amount >= remaining: return left                                # all that is left of the order
    return min(left, -(-amount * sum(x["amount"] for x in packs) // o.amount)) if only_packs(db, o) else 0      # a discount: the same share

def _packs_disputed(db: Session, o: M.Order, d: dict, lines: list[str] | None):
    """open: the unused credits are held · won: they come back · lost: they go, as far as the bank took their money."""
    from . import service_credits as SC
    packs = pack_lines(db, o)
    if not packs: return
    took = min(d.get("amount") or o.amount, o.amount)
    def lost(n: int):
        held = SC.settle_disputed(db, o.user_id, d["id"], n); gone = min(n, sum(x["amount"] for x in packs)) - held - SC.refunded(db, o.user_id, o.id)
        if n: SC.bonus_back(db, o.user_id, o.id, d["id"])
        if gone > 0:
            from .pay_orders import alert
            alert(db, o, f"dispute {d['id']} was lost, but {gone} of the service credits it paid for are already used")
    if d["status"] == "won": SC.settle_disputed(db, o.user_id, d["id"], 0)
    elif d["status"] != "lost": SC.hold_disputed(db, o.user_id, o.id, d["id"], took)
    elif lines is not None: lost(sum(x["amount"] for x in packs if x["line"] in lines))
    elif only_packs(db, o) or took >= o.amount: lost(took)      # a lost part of a mixed order stays held until staff name its lines

def on_refunded(db: Session, o: M.Order, r, full: bool):
    """routes_recon.finalize, refund processed: the named line, or every media line once the whole order is refunded."""
    from . import media_rights as MR
    named = refund_line(db, r)
    q = db.scalar(select(ServiceQuote).where(ServiceQuote.order_id == o.id)) if o.kind == "service" else None
    for x in (q.lines if q else []):
        if x.get("site") and (full or named == f"{x['code']} {x['site']}"):
            from . import sites as SI; SI.revoke(db, o.user_id, x["site"], o.id)       # LoopVib Sites: a refund closes that download
    for x in media_lines(db, o):
        if x.get("media") and (full or named == line_id(x)): MR.block(db, o.user_id, x["media"], x["kind"], o.id, "refund")

def on_dispute(db: Session, d: dict, lines: list[str] | None = None):
    """open → that order's unlocks pause · won → only this dispute's pause is lifted · lost → stays (lines = the ones charged
    back when staff know; the others are released). A lost PARTIAL dispute stays paused until staff name its lines."""
    from . import media_rights as MR
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    if not o: return
    _packs_disputed(db, o, d, lines)
    final = d["status"] == "lost" and (lines is not None or d.get("amount", 0) >= o.amount)
    for x in media_lines(db, o):
        if not x.get("media"): continue
        a = (db, o.user_id, x["media"], x["kind"], o.id); hold, gone = f"dispute:{d['id']}", f"chargeback:{d['id']}"
        if d["status"] == "won" or (final and lines is not None and line_id(x) not in lines): MR.unblock(*a, hold); MR.unblock(*a, gone)
        elif final: MR.block(*a, gone); MR.unblock(*a, hold)     # block first: never a moment with no blocker
        else: MR.block(*a, hold)                                 # under review

def paused_lines(db: Session, d: dict) -> list[str]:
    """Media lines this dispute still holds "under review" (a lost part dispute whose lines finance has not named, or open)."""
    from . import media_rights as MR
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    return [line_id(x) for x in (media_lines(db, o) if o else []) if x.get("media")
            and f"dispute:{d['id']}" in ((MR._grants(db, o.user_id, x["media"]).get(x["kind"]) or {}).get(o.id) or [])] + _packs_held(db, o, d)

def _packs_held(db: Session, o: M.Order | None, d: dict) -> list[str]:
    from . import service_credits as SC
    held = o is not None and SC._by_idem(db, f"hold:{d['id']}") and not SC._by_idem(db, f"settle:{d['id']}")
    return [x["line"] for x in pack_lines(db, o)] if held and not only_packs(db, o) else []

def _lines(db: Session, oid: str) -> list[dict]:
    return [{"code": x.code, "name": x.name, "unitPrice": x.unit_price, "qty": x.qty, "amount": x.amount, "refundable": x.refundable, "status": x.status}
            for x in db.scalars(select(OrderLine).where(OrderLine.order_id == oid).order_by(OrderLine.id))]

@router.get("/me/service-orders")
def my_orders(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    os_ = db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == "service").order_by(M.Order.at.desc()).limit(200)).all()
    return [{"id": o.id, "amount": o.amount, "status": o.status, "at": o.at, "paidAt": o.paid_at, "testMode": o.test_mode, "lines": _lines(db, o.id)} for o in os_]

@router.get("/me/service-orders/{oid}/receipt")
def receipt(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id or o.kind != "service": raise HTTPException(404, "Order not found")
    if o.status != "paid": raise HTTPException(409, "A receipt is issued once the payment is confirmed")
    from . import money_pauses; money_pauses.check(db, "receipts")
    from . import gst
    t = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == o.id))
    return {"receiptNo": f"VL-{o.id}", "orderId": o.id, "paidAt": o.paid_at, "provider": o.provider, "testMode": o.test_mode, "currency": o.currency,
            "lines": _lines(db, o.id), "total": o.amount, "seller": (lambda x: {"name": x["legalName"], "gstin": x["gstin"] or None, "address": x["address"] or None})(gst.seller_for(db, t.ref) if t else gst.seller_now(db)),
            "tax": {"placeOfSupply": t.place_of_supply, "taxable": t.taxable, "cgst": t.cgst, "sgst": t.sgst, "igst": t.igst, "rateBps": t.rate_bps} if t else None,
            "invoice": bool(t), "note": "Tax invoice" if t else "Payment receipt (GST not applied)"}


# ---------------- admin ----------------
@router.get("/admin/prices")
def admin_list(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    v = ensure(db); sl = _slabs(db); items = [ij(i, True, sl) for i in db.scalars(select(PriceItem).order_by(PriceItem.order_no))]
    db.commit(); return {"version": v, "canAnyoneElseApprove": _someone_else_approves(db, a), "sections": list(SECTIONS), "items": items, "drafts": sum(1 for i in items if i["draft"])}

class DraftIn(BaseModel):
    price: int | None = Field(default=None, ge=100, le=10_000_000)  # paise: ₹1 – ₹1,00,000
    slab: dict | None = None; clearSlab: bool = False  # §5 stored slab (see slabs.py); clearSlab drops the live slab on publish
    active: bool | None = None; name: str | None = Field(default=None, min_length=2, max_length=80)

@router.put("/admin/prices/{code}")
def put_draft(code: str, b: DraftIn, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):
    ensure(db); i = _item(db, code)
    d = {k: v for k, v in b.model_dump(exclude={"clearSlab"}).items() if v is not None}
    if b.clearSlab: d["slab"] = None
    if not d and not b.clearSlab: raise HTTPException(400, "Nothing to change")
    if d.get("slab"):
        from .slabs import validate, SlabError
        try: validate(d["slab"])
        except SlabError as e: raise HTTPException(400, f"Slab: {e}")
    nd = {**(i.draft or {}), **d}; check_live(i.section, code, nd.get("price", i.price), nd.get("active", i.active), nd["slab"] if "slab" in nd else slab_of(db, code))
    i.draft = {**(i.draft or {}), **d}; i.draft_by = a.handle; i.updated_at = M.now_ms(); _add_author(db, code, a.id)
    audit(db, a.handle, "price.draft", f"{code} {d}"[:300]); db.commit(); return ij(i, True)

@router.delete("/admin/prices/{code}/draft")
def drop_draft(code: str, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):
    i = _item(db, code); i.draft, i.draft_by = None, ""; _clear_authors(db, code)
    audit(db, a.handle, "price.draft_drop", code); db.commit(); return ij(i, True)

class SimIn(BaseModel):
    tiers: list[dict] | None = Field(default=None, max_length=20); slab: dict | None = None; code: str | None = Field(default=None, max_length=60)
    qty: int = Field(ge=1, le=100_000_000)

@router.post("/admin/prices/simulate")
def simulate(b: SimIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Quote simulator (preview only — nothing is saved or charged)."""
    from .slabs import compute
    sl = b.slab or ({"type": "graduated", "tiers": b.tiers} if b.tiers else None)
    if not sl and b.code: sl = (_item(db, b.code).draft or {}).get("slab") or slab_of(db, b.code)
    if not sl: raise HTTPException(400, "Give a slab, tiers or a price code with a slab")
    try: return compute(sl, b.qty)
    except (ValueError, KeyError, TypeError) as e: raise HTTPException(400, str(e))

class PublishIn(BaseModel): note: str = Field(default="", max_length=300)

def _new_version(db: Session, a: M.User, note: str) -> int:
    v = (db.scalar(select(func.max(PriceBookVersion.version))) or 0) + 1
    db.add(PriceBookVersion(version=v, snapshot=_snap(db.scalars(select(PriceItem))), note=note[:300], by=a.handle)); return v

@router.post("/admin/prices/publish")
def publish(b: PublishIn, a: M.User = Depends(perm("pricing.write")), db: Session = Depends(get_db)):   # asks; the approver needs pricing.approve (may_approve_prices)
    ensure(db)
    drafts = db.scalars(select(PriceItem).where(PriceItem.draft.is_not(None))).all()
    drafts = [i for i in drafts if i.draft]
    if not drafts: raise HTTPException(409, "No drafts to publish")
    from . import makerchecker as MC
    # only approved amounts may go live (owner spec 28 Nov): an active draft outside the approved ranges / status is refused (409)
    for i in drafts: check_live(i.section, i.code, i.draft.get("price", i.price), i.draft.get("active", i.active), i.draft["slab"] if "slab" in i.draft else slab_of(db, i.code))
    # Owner, 29 Nov: publishing base prices always needs a second person, the owner included. Asking changes nothing live and keeps every draft.
    if not MC._executing.get(): _one_pending(db)
    if (g := MC.gate(db, a, "policy", "prices.publish", {**b.model_dump(), "seen": _seen_drafts(db, drafts)}, 0, f"publish {len(drafts)} price changes: {b.note}"[:300], always=True)): return g
    own = [i.code for i in drafts if _wrote(db, i, a)]   # here `a` is the approver
    if own: raise HTTPException(409, f"Someone else must publish your own drafts: {', '.join(own[:5])}")
    for i in drafts:
        for k in ("price", "active", "name"):
            if k in i.draft: setattr(i, k, i.draft[k])
        if "slab" in i.draft: _set_slab(db, i.code, i.draft["slab"])
        _clear_authors(db, i.code); i.draft, i.draft_by, i.updated_at = None, "", M.now_ms()
    v = _new_version(db, a, b.note or f"{len(drafts)} change(s)")
    audit(db, a.handle, "price.publish", f"v{v} {[i.code for i in drafts]}"[:300]); db.commit()
    return {"version": v, "published": [i.code for i in drafts]}

@router.get("/admin/prices/versions")
def versions(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    ensure(db); db.commit()
    return [{"version": x.version, "note": x.note, "by": x.by, "at": x.at, "items": len(x.snapshot)}
            for x in db.scalars(select(PriceBookVersion).order_by(PriceBookVersion.version.desc()).limit(200))]

@router.get("/admin/prices/{code}/history")
def history(code: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Each time this line's live values changed, newest first: what it was, what it became, why, who asked and who approved. From the book's versions."""
    from .makerchecker import ApprovalRequest as AR
    _item(db, code); db.commit(); out = []; prev = None
    for v, at, by, note, now in db.execute(select(PriceBookVersion.version, PriceBookVersion.at, PriceBookVersion.by, PriceBookVersion.note, PriceBookVersion.snapshot[code]).order_by(PriceBookVersion.version)):
        if now != prev: out.append({"version": v, "at": at, "from": prev, "to": now, "why": note, "approvedBy": by, "askedBy": None})
        prev = now
    out = out[::-1][:100]
    asked = {(r or {}).get("version"): h for r, h in db.execute(select(AR.result, AR.requested_handle).where(AR.target.in_(("prices.publish", "prices.rollback")), AR.status == "executed"))} if out else {}
    for x in out: x["askedBy"] = asked.get(x["version"])
    return out

class RollbackIn(BaseModel): version: int = Field(ge=1)

@router.post("/admin/prices/rollback")
def rollback(b: RollbackIn, a: M.User = Depends(perm("pricing.approve")), db: Session = Depends(get_db)):
    ensure(db); x = db.get(PriceBookVersion, b.version)
    if not x: raise HTTPException(404, "Unknown version")
    from . import makerchecker as MC
    if not MC._executing.get(): _one_pending(db)   # a rollback changes every live price, so it can't be the way round the second person
    if (g := MC.gate(db, a, "policy", "prices.rollback", {**b.model_dump(), "from": _book_version(db), "seen": _seen_drafts(db, [i for i in db.scalars(select(PriceItem)) if i.draft]), "plan": _rollback_plan(db, x), "book": _book(db)}, 0, f"roll prices back to v{b.version}", always=True)): return g
    plan = _rollback_plan(db, x)
    for i in db.scalars(select(PriceItem)):
        if (p := plan.get(i.code)):   # _rollback_plan ran check_live: a line no longer allowed comes back OFF (never reactivated)
            i.price, i.active, i.name = p["to"]["price"], p["to"]["active"], p["to"]["name"]
            if p["to"]["slab"] != p["live"]["slab"]: _set_slab(db, i.code, p["to"]["slab"])
        _clear_authors(db, i.code); i.draft, i.draft_by, i.updated_at = None, "", M.now_ms()
    v = _new_version(db, a, f"rollback to v{b.version}")
    audit(db, a.handle, "price.rollback", f"v{b.version} -> v{v}"); db.commit(); return {"version": v}

def may_approve_prices(db, ap):   # approvals are open to all finance staff; a price needs someone who may approve prices
    from .perms import user_perms
    if ap.role != "owner" and "pricing.approve" not in user_perms(db, ap): raise HTTPException(403, "Requires permission: pricing.approve")

def _register():
    from . import makerchecker as MC
    may = may_approve_prices
    def same(db, p):
        i = db.get(PriceItem, p["code"], with_for_update=True, populate_existing=True) if ":" not in p["code"] else _any(db, p["code"])   # two approvals for one price: one at a time
        if not i or _seen(db, i) != p["seen"]: raise HTTPException(409, "This price or its rules changed since the request. Ask again.")
    def rule_add(db, p, ap): may(db, ap); same(db, p); return add_rule(p["code"], RuleIn(**{k: v for k, v in p.items() if k not in ("code", "seen")}), ap, db)
    def rule_delete(db, p, ap): may(db, ap); same(db, p); return delete_rule(p["code"], p["rid"], ap, db)
    def same_drafts(db, p):
        if "seen" not in p: raise HTTPException(409, "This request is from before the second-person rule. Ask again.")
        items = db.scalars(select(PriceItem).order_by(PriceItem.code).with_for_update().execution_options(populate_existing=True)).all()
        if _seen_drafts(db, [i for i in items if i.draft]) != p["seen"]: raise HTTPException(409, "Drafts or live prices changed since the request. Ask again.")
    def do_publish(db, p, ap): may(db, ap); same_drafts(db, p); return publish(PublishIn(note=p["note"]), ap, db)
    def do_rollback(db, p, ap):
        may(db, ap); same_drafts(db, p)
        x = db.get(PriceBookVersion, p["version"])
        if _book_version(db) != p.get("from") or _book(db) != p.get("book") or _rollback_plan(db, x) != p.get("plan"): raise HTTPException(409, "The price book changed since the request. Ask again.")
        return rollback(RollbackIn(version=p["version"]), ap, db)
    MC.register("prices.publish")(do_publish); MC.register("prices.rollback")(do_rollback)
    MC.register("prices.rule_add")(rule_add); MC.register("prices.rule_delete")(rule_delete)
    MC.register("prices.range")(lambda db, p, ap: put_range(p["category"], RangeIn(**{k: v for k, v in p.items() if k != "category"}), ap, db))
_register()
