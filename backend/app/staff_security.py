"""Staff access controls (EM-19, vlq #215). Enforced on every admin API call through perms.perm().

  * Session lifetime: a staff token older than security.staffSessionHours (default 12) must sign in again (owner included).
  * Admin IP allow-list: security.adminIpAllow (comma-separated IPs / CIDRs; empty = any). The owner is never locked out —
    the owner is exempt, so a bad list can always be fixed.
  * Scope per staff member (kv ns "staff_scope", key = user id): {modules: [hush|glow], zones: [state codes]}. Module scope is
    enforced from the admin path (routes tagged hush/glow below, plus ?module=); zone scope is enforced when a request names ?zone= / ?state=
    or a person ({uid} in the path, ?user= / ?userId=, the body, or the owner of a payout, ticket, order, refund, appeal or privacy request), and filters the member and report lists (staff_zones). Unscoped staff see everything their role allows.
  * Break-glass (emergency access): a security_admin with 2FA can grant themselves full staff permissions for ≤ 60 minutes
    with a reason. The owner and every security admin are notified; it is audited and expires on its own; it can be ended early.
  * Private content: no role, including break-glass, has a permission that reads end-to-end encrypted messages — the server
    can't decrypt them. Staff reach user content only through reports and lawful requests (see test).

  GET/PUT /admin/staff/{uid}/scope · POST /admin/break-glass {reason, minutes} · DELETE /admin/break-glass · GET /admin/break-glass
"""
import ipaddress, re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit, proved_within
from .perms import perm

router = APIRouter()
from .stepup import require_step_up as _stepup   # EM-19-031: re-confirm identity before role / scope / break-glass changes
SCOPE_NS, BG_NS = "staff_scope", "breakglass"
BG_MAX_MIN = 60
# The part after /admin/, whole: "feed" must not cover "feedback". Hush has no ads, business promotion or creator money, so those are Glow's. Both sides: promotions (they show in Hush too), competitions (chat games), worthit, reach (the emergency stop).
HUSH_AREAS = set("chat chats chat-stats chat-moods conv conversations calls e2ee hush channels towns moods orbit".split())
GLOW_AREAS = set("""posts feed flicks blinks sparks glow sounds ranking trends scheduled-posts post-links live ads ad-campaigns advertisers boosts creators earn monetization
 lead-forms leads store colorday moments cheers asks""".split())


def _setting(db: Session, key: str):
    from .user_app import setting
    return setting(db, key)

SCOPE_EXTRA = {"campaignIds": [], "readOnly": None, "draftOnly": None, "canApprove": None, "moneyVisible": None, "export": None, "endsAt": None}   # None = as today (vibeloop2 MED-2)

def scope(db: Session, uid: str) -> dict:
    """modules/zones (EM-19, always enforced) + R136 item 6 fields, enforced only while features.staff_scopes is ON (missing = today)."""
    r = db.get(M.KV, (SCOPE_NS, uid)); v = dict(r.value) if r else {}
    return {"modules": v.get("modules") or [], "zones": v.get("zones") or [], "brands": v.get("brands") or [], "districts": v.get("districts") or [], **{k: v.get(k, d) for k, d in SCOPE_EXTRA.items()}, "set": r is not None}

def scopes_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "staff_scopes") is True

APPROVE_TAILS = ("/approve", "/publish", "/send", "/release", "/resume", "/decide", "/verify", "/review", "/action")   # plus perm keys .approve (vibeloop2 MED-1)
EXPORT_MARKS = ("/export", ".csv", "/download")

def enforce_scope(db: Session, u: M.User, request: Request, key: str | None) -> None:
    """R136 item 6. Only staff with a saved scope and only while features.staff_scopes is ON; owner never limited."""
    if u.role == "owner": return
    sc = scope(db, u.id)
    if not sc["set"] or not scopes_on(db): return      # most staff have no saved scope: one keyed read, no config resolve
    from .route_path import route_path
    path, write = route_path(request.scope), request.method not in ("GET", "HEAD")
    if sc["endsAt"] and M.now_ms() >= int(sc["endsAt"]): raise HTTPException(403, "Your admin access has ended")
    # only an explicit setting limits; a missing one (older EM-19 zone/module rows) means as today
    if sc["readOnly"] is True and write: raise HTTPException(403, "Your admin access is read-only")
    approving = write and (path.endswith(APPROVE_TAILS) or (key or "").endswith((".approve", ".publish")))
    if approving and (sc["draftOnly"] is True or sc["canApprove"] is False): raise HTTPException(403, "Your admin access can prepare but not approve or publish")
    exporting = any(m in path for m in EXPORT_MARKS) or (key or "").endswith(".export")
    if exporting and sc["export"] is False: raise HTTPException(403, "Your admin access can't export")
    from .perms import MONEY_AREAS
    if key and key.split(".")[0] in MONEY_AREAS and sc["moneyVisible"] is False: raise HTTPException(403, "Your admin access doesn't include money")
    cid = next((str(v) for k, v in request.path_params.items() if k in ("cid", "campaign_id", "campaignId")), None)
    if sc["campaignIds"] and cid and "/campaigns/" in path and cid not in sc["campaignIds"]: raise HTTPException(403, "Your admin access doesn't cover this campaign")

def staff_zones(db: Session, u: M.User) -> list[str] | None:
    """Zones a staff member is limited to, or None for all."""
    if u.role == "owner": return None
    z = scope(db, u.id)["zones"]; return z or None

def outside_zones(db: Session, zones: list[str], uid: str) -> bool:
    """A person whose state is another one, or isn't known, is outside. Nobody there: the route says so itself."""
    t = db.get(M.User, uid); return bool(t and (t.state or "").upper() not in zones)

# A record in the path -> whose it is. Order matters: the first that fits.
RECORDS = (("/admin/bills/", "oid", lambda: (M.Order, "user_id")),
           ("/admin/catering/owed/", "bid", lambda: (__import__("app.models_shop", fromlist=["ShopBooking"]).ShopBooking, "user_id")),      # what a caterer owes after a booking (catering_money.py): the customer's booking      # a bill sent again: the buyer
           ("/admin/home/skills/", "sid", lambda: (__import__("app.models_shop", fromlist=["ShopStore"]).ShopStore, "owner_id")),      # a helper's skills (more_parts.py): the helper
           ("/admin/team/records/", "rid", lambda: (__import__("app.employees", fromlist=["WorkRecord"]).WorkRecord, "by_id")),      # leave and expenses: who asked
           ("/admin/team/", "eid", lambda: (__import__("app.employees", fromlist=["Employee"]).Employee, "user_id")),
           ("/admin/payouts/", "pid", lambda: (M.Payout, "creator_id")), ("/admin/posts/", "pid", lambda: (M.Post, "author_id")), ("/admin/kyc/", "cid", lambda: (M.User, "id")),
           ("/admin/case-files/person/", "cid", lambda: (M.User, "id")), ("/admin/case-files/ticket/", "cid", lambda: (M.Ticket, "reporter_id")),
           ("/admin/case-files/org/", "cid", lambda: (__import__("app.models_ads", fromlist=["Advertiser"]).Advertiser, "owner_id")),
           ("/admin/advertisers/", "aid", lambda: (__import__("app.models_ads", fromlist=["Advertiser"]).Advertiser, "owner_id")), ("/admin/orgs/", "oid", lambda: (__import__("app.models_ads", fromlist=["Advertiser"]).Advertiser, "owner_id")),
           ("/admin/ent/companies/", "cid", lambda: (__import__("app.models_ads", fromlist=["Advertiser"]).Advertiser, "owner_id")),      # a company's id is its advertiser's id
           ("/admin/travel/suggestions/", "sid", lambda: (__import__("app.travel", fromlist=["TravelSuggestion"]).TravelSuggestion, "user_id")),      # a place somebody sent: not decided by the sender
           ("/admin/travel/listings/", "lid", lambda: (__import__("app.models_mobility", fromlist=["TravelListing"]).TravelListing, "owner_id")),
           ("/admin/shop/dispatch/", "jid", lambda: (__import__("app.models_shop_drivers", fromlist=["ShopJob"]).ShopJob, "buyer_id")),      # a delivery moved by the desk: its buyer (shop_dispatch.py)
           ("/admin/shop-vehicles/", "vid", lambda: (__import__("app.shop_vehicles", fromlist=["ShopVehicle"]).ShopVehicle, "owner_id")),      # the shop's owner
           ("/admin/hood-sponsors/", "aid", lambda: (__import__("app.models_ads", fromlist=["Advertiser"]).Advertiser, "owner_id")),      # the business that asks
           ("/admin/message-plans/", "owner", lambda: (M.User, "id")),      # the business's owner
           ("/admin/draws/", "pid", lambda: (M.Post, "author_id")),      # a draw under a post (fair_draw.py): the writer of the post
           ("/admin/chains/", "sid", lambda: (M.Spark, "author_id")),      # the writer of the story
           ("/admin/magic-edit/people/", "handle", lambda: (M.User, "id")),      # named by @ID
           ("/admin/ent/requests/", "rid", lambda: (__import__("app.enterprise_models", fromlist=["EntRequest"]).EntRequest, "user_id")),
           ("/admin/leads/responses/", "rid", lambda: (__import__("app.routes_leadforms", fromlist=["LeadResponse"]).LeadResponse, "user_id")),
           ("/admin/ledger/creators/", "cid", lambda: (M.User, "id")), ("/admin/earn/creators/", "cid", lambda: (M.User, "id")), ("/admin/books/statements/", "cid", lambda: (M.User, "id")),
           ("/admin/onetap/orders/", "oid", lambda: (__import__("app.models_onetap", fromlist=["OneTapOrder"]).OneTapOrder, "user_id")), ("/admin/subscriptions/", "sid", lambda: (M.Subscription, "user_id")),
           ("/admin/support/tickets/", "tid", lambda: (M.Ticket, "reporter_id")), ("/admin/speakup/", "tid", lambda: (M.Ticket, "reporter_id")),
           ("/admin/money/refund-requests/", "tid", lambda: (M.Ticket, "reporter_id")), ("/admin/money/orders/", "oid", lambda: (M.Order, "user_id")), ("/admin/money/parts/", "oid", lambda: (M.Order, "user_id")),
           ("/admin/emergency/requests/", "rid", lambda: (__import__("app.emergency", fromlist=["EmergencyRequest"]).EmergencyRequest, "user_id")),
           ("/admin/trust/docs/", "did", lambda: (__import__("app.trust_models", fromlist=["TrustDoc"]).TrustDoc, "user_id")),
           ("/admin/trust/checks/", "cid", lambda: (__import__("app.trust_models", fromlist=["TrustCheck"]).TrustCheck, "user_id")),
           ("/admin/wallet/entries/", "eid", lambda: (__import__("app.wallet", fromlist=["WalletEntry"]).WalletEntry, "user_id")),
           ("/admin/channels/", "cid", lambda: (__import__("app.models_channels", fromlist=["HushChannel"]).HushChannel, "owner_id")),
           ("/admin/blink-limits/", "sid", lambda: (M.Spark, "author_id")),
           ("/admin/child-safety/cases/", "cid", lambda: (M.Incident, "user_id")),
           ("/admin/access/requests/", "rid", lambda: (__import__("app.access_requests", fromlist=["AccessRequest"]).AccessRequest, "user_id")),
           ("/admin/access/grants/", "gid", lambda: (__import__("app.access", fromlist=["AccessGrant"]).AccessGrant, "subject_id")),
           ("/admin/loop-sessions/", "sid", lambda: (__import__("app.loop_sessions", fromlist=["LoopSession"]).LoopSession, "host_id")),
           ("/admin/loop-posts/", "pid", lambda: (__import__("app.loop_posts", fromlist=["LoopPost"]).LoopPost, "owner_id")),
           ("/admin/hiring/jobs/", "jid", lambda: (__import__("app.models_hiring", fromlist=["Job"]).Job, "poster_id")),
           ("/admin/agency-links/", "cid", lambda: (M.User, "id")),      # an agency link: the creator whose account it is
           ("/admin/briefs/", "bid", lambda: (__import__("app.marketplace", fromlist=["Brief"]).Brief, "owner_id")),
           ("/admin/appeals/", "aid", lambda: (M.Appeal, "user_id")), ("/admin/privacy/", "rid", lambda: (M.PrivacyRequest, "user_id")))
SETTINGS_KV = ("flag", "kill", "settings", "emoji", "feature", "reserved")      # no people in these (the ones PUT /admin/kv takes)
BODY_PEOPLE = ("userId", "user_id", "uid", "creatorId")

def people_named(db: Session, request: Request, path: str) -> set[str]:
    """Everyone a staff request is about: named in the path, the query or the body, or the owner of the record it names."""
    q, p = request.query_params, request.path_params
    body = getattr(request, "_json", None)      # FastAPI has read the body before it asks who is calling
    body = body if isinstance(body, dict) else {}
    out = _named_directly(db, p, q, body, path)
    orders = {body["orderId"]} if isinstance(body.get("orderId"), str) else set()      # a set, so an orderId in the body never takes the place of the record's own
    out |= _money_people(db, p, path, orders)
    out |= _record_owners(db, p, body, path)
    out |= _approval_people(db, p, path, orders)
    if orders := {o for o in orders if isinstance(o, str)}: out |= set(db.scalars(select(M.Order.user_id).where(M.Order.id.in_(orders))))
    return out - {None, ""}


def _named_directly(db: Session, p, q, body: dict, path: str) -> set:
    """The person in the path, the query or the body, and the owner of the record the path names (RECORDS: the first that matches)."""
    out = {p.get("uid"), q.get("user"), q.get("userId")}
    out |= {body.get(k) for k in BODY_PEOPLE if isinstance(body.get(k), str)}
    for start, name, of in RECORDS:
        if path.startswith(start) and p.get(name):
            m, col = of(); same = m.handle == "@" + str(p[name]).lstrip("@")[:60] if name == "handle" else m.id == str(p[name])
            out.add(db.scalar(select(getattr(m, col)).where(same))); break
    return out


def _refund_order(db: Session, rid) -> str | None:
    from .models_recon import Refund
    return db.scalar(select(Refund.order_id).where(Refund.id == str(rid)))


def _money_people(db: Session, p, path: str, orders: set) -> set:
    """Refunds and disputes add their order (its buyer is looked up once at the end); a risk flag names its subject and the author."""
    out: set = set()
    if path.startswith("/admin/money/refunds/") and p.get("rid"): orders.add(_refund_order(db, p["rid"]))
    if path.startswith("/admin/money/disputes/") and p.get("did") and (d := db.get(M.KV, ("disputes", str(p["did"])))): orders.add((d.value or {}).get("orderId"))
    if path.startswith("/admin/risk/flags/") and p.get("fid"):
        from .routes_risk import RiskFlag
        if f := db.get(RiskFlag, str(p["fid"])): out |= {f.subject_id if f.subject_type in ("user", "creator") else None, (f.evidence or {}).get("authorId")}
    if path.startswith("/admin/ads/billing-events/") and p.get("eid"):
        from .models_ads import Advertiser
        from .ad_outcomes import AdBillingEvent
        out.add(db.scalar(select(Advertiser.owner_id).join(AdBillingEvent, AdBillingEvent.advertiser_id == Advertiser.id).where(AdBillingEvent.id == str(p["eid"]))))
    return out


def _record_owners(db: Session, p, body: dict, path: str) -> set:
    """Records kept in KV or tickets that name a person: safety alerts, ideas, cheer reports, business updates, Speak Up and support tickets."""
    out: set = set()
    if path.startswith("/admin/safety/alerts/") and p.get("aid") and (al := db.get(M.KV, ("safety_alert", str(p["aid"])[:40]))): out.add((al.value or {}).get("uid"))
    if path.startswith("/admin/blood/requests/") and p.get("i") and (r := db.get(M.KV, (__import__("app.town_needs", fromlist=["R"]).R, str(p["i"])[:40]))): out.add((r.value or {}).get("by"))      # who asks for blood
    for start, ns in (("/admin/street/issues/", "street"), ("/admin/made-games/", "madegame")):      # a problem in a street, a small game somebody made: who sent it
        if path.startswith(start) and p.get("i") and (r := db.get(M.KV, (ns, str(p["i"])[:40]))): out.add((r.value or {}).get("by"))
    if path.startswith("/admin/win-back/"): out.add(p.get("shop"))      # the shop whose offer is decided
    if path.startswith("/admin/finance/debit-notes/") and p.get("nid") and (r := db.get(M.KV, ("debitnote", str(p["nid"])[:60]))):
        from .models_ads import Advertiser
        party = (r.value or {}).get("party"); out |= {party, db.scalar(select(Advertiser.owner_id).where(Advertiser.id == str(party)))}      # a buyer is a person or a business
    if path.startswith("/admin/ideas/"):      # the idea board; "into": the one it is combined with
        for i in (p.get("iid"), body.get("into")):
            if isinstance(i, str) and (r := db.get(M.KV, ("idea", i[:80]))): out.add((r.value or {}).get("by"))
    if path.startswith("/admin/cheers/reports/") and p.get("cid") and (r := db.get(M.KV, ("cheer", "reports"))):
        out |= {i.get("from") for i in (r.value or {}).get("items", []) if i.get("cheer") == p["cid"]}
    if path.startswith("/admin/business-updates/") and (r := db.get(M.KV, ("biz_update", str(p.get("bid"))[:80]))): out.add((r.value or {}).get("by"))
    if path.startswith("/admin/match-vibes/") and p.get("mid") and p.get("msg") and (r := db.get(M.KV, ("matchmsg", f"{str(p['mid'])[:24]}:{str(p['msg'])[:20]}"))):
        out.add((r.value or {}).get("by"))      # the writer of a match-room message staff remove (the ban names its person in the body: userId)
    if path.startswith("/admin/speakup/") and body.get("action") and (t := db.get(M.Ticket, str(p.get("tid") or ""))):
        from .routes_speakup import target_info
        out.add((target_info(db, t) or {}).get("userId"))      # the action hits the reported person, not only the reporter
    if path.startswith("/admin/support/tickets/"):
        for k in ("other", "into"):
            if isinstance(body.get(k), str): out.add(db.scalar(select(M.Ticket.reporter_id).where(M.Ticket.id == body[k])))
    return out


def _approval_people(db: Session, p, path: str, orders: set) -> set:
    """What a second person is asked to approve is about somebody too: the people and the order in its payload, a payout's creator,
    a refund's order, an advertiser's owner."""
    if not (path.startswith("/admin/approvals/requests/") and p.get("rid")): return set()
    from .makerchecker import ApprovalRequest
    r = db.get(ApprovalRequest, str(p["rid"])); w = r.payload if r and isinstance(r.payload, dict) else {}
    out = {w.get(k) for k in BODY_PEOPLE if isinstance(w.get(k), str)}; orders.add(w.get("orderId"))
    if r and r.target.startswith("payout."): out.add(db.scalar(select(M.Payout.creator_id).where(M.Payout.id == str(w.get("pid")))))
    if r and r.target.startswith("refund.") and w.get("rid"): orders.add(_refund_order(db, w["rid"]))
    if r and r.target == "ads.credit":
        from .models_ads import Advertiser
        out.add(db.scalar(select(Advertiser.owner_id).where(Advertiser.id == str(w.get("aid")))))
    return out

# Records that name a person but aren't limited by state (RECORDS): whose a case is, so nobody decides their own.
CASES = (("/admin/spam/", "fid", lambda: (M.SpamFlag, "user_id")), ("/admin/incidents/", "iid", lambda: (M.Incident, "user_id")), ("/admin/media/", "mid", lambda: (M.MediaFile, "owner_id")),
         ("/admin/reviews/", "rid", lambda: (M.Review, "author_id")), ("/admin/jobs/", "jid", lambda: (M.JobPost, "owner_id")),
         ("/admin/lead-forms/", "fid", lambda: (__import__("app.routes_leadforms", fromlist=["LeadForm"]).LeadForm, "owner_id")),
         ("/admin/copyright/", "nid", lambda: (__import__("app.routes_copyright", fromlist=["CopyrightNotice"]).CopyrightNotice, "author_id")))
OWN_OK = ("/admin/location/testers", "/admin/push/test")      # staff's own accounts are what these are for
STAFF_CASES = ("/admin/users/", "/admin/spam/", "/admin/appeals/")      # suspending, limiting, or lifting that

def case_of(db: Session, path: str, p) -> set:
    """Whose the record is that a staff change names (CASES, advertising)."""
    who = set()
    for start, name, of in CASES:
        if path.startswith(start) and p.get(name):
            m, col = of(); i = str(p[name])
            if m.id.type.python_type is not int: who.add(db.scalar(select(getattr(m, col)).where(m.id == i)))
            elif i.isdigit() and len(i) < 10: who.add(db.scalar(select(getattr(m, col)).where(m.id == int(i))))
    if path.startswith("/admin/campaigns/") and p.get("cid"):
        from .models_ads import Advertiser, Campaign
        who.add(db.scalar(select(Advertiser.owner_id).join(Campaign, Campaign.advertiser_id == Advertiser.id).where(Campaign.id == str(p["cid"]))))
    if path.startswith("/admin/ads/creatives/") and p.get("crid"):
        from .models_ads import Advertiser
        from .routes_ad_creatives import AdCreative
        who.add(db.scalar(select(Advertiser.owner_id).join(AdCreative, AdCreative.advertiser_id == Advertiser.id).where(AdCreative.id == str(p["crid"]))))
    if path.startswith("/admin/stickers/") and p.get("stid"):
        from .routes_blink_stickers import BlinkSticker
        who.add(db.scalar(select(M.Spark.author_id).join(BlinkSticker, BlinkSticker.spark_id == M.Spark.id).where(BlinkSticker.id == str(p["stid"]))))
    from .gif_library import NS as GIFS
    for start, ns, key in (("/admin/gifs/", GIFS, p.get("gid")), ("/admin/text-styles/fonts/", "ownfont_file", str(p.get("fid") or "")[:40]), ("/admin/themes/", "themes", str(p.get("code") or "").upper()[:16])):
        if path.startswith(start) and key and (r := db.get(M.KV, (ns, str(key)[:80]))): who.add((r.value or {}).get("owner"))
    return who - {None, ""}

def reported(db: Session, path: str, p) -> tuple:
    """(the Speak Up ticket a staff request names, who was reported in it or in the report it names)."""
    if rid := p.get("rid") if path.startswith("/admin/reports/") else p.get("cid") if path.startswith("/admin/case-files/report/") else None:
        from .report_target import owner
        return None, owner(db, db.scalar(select(M.Report.target).where(M.Report.id == str(rid))) or "")
    tid = p.get("tid") if path.startswith(("/admin/speakup/", "/admin/support/tickets/")) else p.get("cid") if path.startswith("/admin/case-files/ticket/") else None
    t = db.get(M.Ticket, str(tid)) if tid else None
    if not t: return None, None
    from .routes_speakup import target_info
    return t, (target_info(db, t) or {}).get("userId")

def not_about_yourself(db: Session, a: M.User, request: Request, path: str) -> None:
    """Every change staff make (the owner isn't asked): never in a case about themselves, and other staff's accounts only by the owner."""
    who = people_named(db, request, path); p = request.path_params
    t, accused = reported(db, path, p)
    if t and t.category == "legal_order": who.discard(t.reporter_id)      # whoever filed a court order acts on it, within 3 hours
    who |= {accused, *case_of(db, path, p)}
    if a.id in who and not path.startswith(OWN_OK) and not path.endswith("/sessions/revoke") and not (path.startswith("/admin/approvals/") and not path.endswith("/approve")):
        if t and path.startswith("/admin/speakup/") and t.reporter_id == a.id:      # the same line the route writes for a report one filed oneself
            body = getattr(request, "_json", None); what = body.get("action") if isinstance(body, dict) and body.get("action") else "status or note"      # FastAPI read the body before the guard
            from .db import SessionLocal
            from .security import audit
            with SessionLocal() as log_db: audit(log_db, a.handle, "speakup.own_refused", f"{t.code} {what}"); log_db.commit()      # its own session: the request's stays untouched
        raise HTTPException(403, "Somebody else has to decide what is about you")
    if path.startswith(STAFF_CASES) and (others := who - {a.id, None, ""}):
        from .perms import STAFF_ROLES
        if db.scalar(select(M.User.id).where(M.User.id.in_(others), M.User.role.in_(STAFF_ROLES)).limit(1)): raise HTTPException(403, "Only the owner can change staff accounts")

# The lists staff read: whose each row is. While somebody with a state limit reads (GET), every query on these tables leaves the others out.
LISTS = {"Payout": "creator_id", "PayoutHold": "creator_id", "CreatorKyc": "creator_id", "CreatorMonetization": "creator_id", "LedgerEntry": "creator_id", "Order": "user_id", "Subscription": "user_id",
         "OneTapOrder": "user_id", "StoreClaim": "user_id", "CreditEntry": "user_id", "Ticket": "reporter_id", "Appeal": "user_id", "PrivacyRequest": "user_id", "ConsentRecord": "user_id",
         "SpamFlag": "user_id", "Incident": "user_id", "RightsStrike": "user_id", "OtpRequest": "user_id", "HandleChange": "user_id", "SecurityEvent": "user_id", "LeadResponse": "user_id",
         "TrustDoc": "user_id", "TrustCheck": "user_id", "Advertiser": "owner_id"}
# What somebody with a state limit may read (GET). Everything else is refused, so a new page can't leak by being forgotten (vibeloop3, 3 Dec).
# Pages about ONE person or record (RECORDS, {uid}) are open too: people_named asks whose it is.
PEOPLE_PAGES = """users reports reports-count reports/{} search exact payouts payouts/send-screen kyc appeals privacy privacy/consents privacy/queue speakup speakup/queue support/queue money/orders money/orders.csv money/refunds
 money/refund-requests ledger subscriptions trust/queue trust/docs otp identity incidents"""      # narrowed: LISTS, or the route itself
SETTINGS_PAGES = """overview me/permissions permission-groups custom-roles roles zones zones/history slabs languages pages pages/{} user-app/schema kv/{} config/layers config/tree theme/campaigns theme/presets designs/looks
 features/registry features/modes features/switch/{} feature-schedules academy/lessons academy/lessons/{} ads/brand-safety ads/policy ads/fee-places-check ads/slabs app-family assistant/faq assistant/settings badges/types boosts/settings
 catalog10k catalog10k/item/{} catalog10k/section/{} connect earn/settings earn/gifts games/tuning glow/discovery glow/premiere glow/trails gst/settings help/categories help/{}/rules i18n i18n/{} kyc/settings
 leads/settings legal media/presets moments money/billing-rules money/country-pricing money/methods money/plans money/plans/{}/meta money/settings money/recon/settings motion/assets motion/catalogue
 notice-words onboarding/art prices/ranges promotions/settings quality/availability quality/crash-free ranking/config retention/policy risk/settings safety/rules safety/words safety/now shop shop/desks/{} shop/desks/{}/{} shop/files/{}.csv shop/places shop/parts search/restricted search/sensitive
 search/synonyms site/settings smart-filters/templates speakup/canned status/notices subscriptions/settings support/contacts support/departments support/hours support/reasons support/routing trust/rules
 web-properties break-glass approvals/settings
 bookings bookings.csv bookings/one bookings/numbers bookings/words
 shop/reports/{} shop/dispatch shop/hubs shop/stores/{}/reconcile"""      # no people in these; the shop's own ask shop_admin.where_of for the places (tests/test_shop_places_guard.py)
OPEN = re.compile("/admin/(?:" + "|".join(re.escape(x).replace(r"\{\}", "[^/]+") for x in (PEOPLE_PAGES + " " + SETTINGS_PAGES).split()) + ")/?")
def may_read(request: Request, path: str) -> bool:
    p = request.path_params
    about_one = "uid" in p or any(path.startswith(a) and n in p for a, n, _ in RECORDS) or path.startswith(("/admin/money/refunds/", "/admin/money/disputes/")) and bool(p)
    return about_one or bool(OPEN.fullmatch(path))
NOT_HERE = "Your admin access covers some states only, and these records are about people everywhere"

def narrow(db: Session, zones: list[str]) -> None:
    from sqlalchemy.orm import with_loader_criteria
    from .db import Base
    near = select(M.User.id).where(M.User.state.in_(zones)); out = []
    for m in Base.registry.mappers:
        if col := LISTS.get(m.class_.__name__): out.append(with_loader_criteria(m.class_, getattr(m.class_, col).in_(near), include_aliases=True))
        elif m.class_.__name__ == "Refund": out.append(with_loader_criteria(m.class_, m.class_.order_id.in_(select(M.Order.id).where(M.Order.user_id.in_(near))), include_aliases=True))
    db.info["staff_near"] = out

@event.listens_for(Session, "do_orm_execute")
def _only_near(st):
    if (near := [*(st.session.info.get("staff_near") or ()), *(st.session.info.get("brand_near") or ())]) and not st.execution_options.get("everywhere") and st.is_select and not st.is_column_load and not st.is_relationship_load: st.statement = st.statement.options(*near)

def report_in_zones(zones: list[str]):
    """Reports about a person, or a post by a person, in these zones. Any other target has no known place and is left to staff without a limit."""
    near = select(M.User.id).where(M.User.state.in_(zones))
    return M.Report.target.in_(near) | M.Report.target.in_(select(M.Post.id).where(M.Post.author_id.in_(near)))

def _module_of(path: str, query_module: str | None) -> str | None:
    """The side of the address; ?module= counts only where the address has none."""
    area = (path.split("/") + ["", "", ""])[2] if path.startswith("/admin/") else ""
    return "hush" if area in HUSH_AREAS else "glow" if area in GLOW_AREAS else query_module if query_module in ("hush", "glow") else None

def _ip_ok(ip: str, allow: str) -> bool:
    nets = [x.strip() for x in (allow or "").split(",") if x.strip()]
    if not nets: return True
    try: a = ipaddress.ip_address(ip)
    except ValueError: return False
    for n in nets:
        try:
            if a in ipaddress.ip_network(n, strict=False): return True
        except ValueError: continue
    return False

# Pages with people's private words, papers or contacts: reading the area isn't enough, one of these is needed, and each opening is logged.
# The auditor role sees everything and changes nothing, so it may read them too.
PRIVATE_READS = [(re.compile("/admin/(?:" + p + ")/?"), need) for p, need in (
    (r"cheers/reports|stickers/[^/]+/responses|addons/b15/cards|addons/b9/confessions|addons/b3/(?:ask|pulse/reports)", ("moderation.write",)),      # anonymous people's names, UPI IDs
    (r"case-files/person/.+", ("moderation.write", "users.write")), (r"child-safety/cases", ("moderation.write", "security.write")),
    (r"users/[^/]+/nominee|guardian-consent", ("privacy.write",)),
    (r"reports/[^/]+|case-files/report/.+", ("moderation.write",)),      # the reported words and pictures, and whose they are
    (r"calls", ("ops.write", "moderation.write")), (r"case-files/ticket/.+", ("support.write", "moderation.write")),
    (r"speakup(?:/(?!queue/?$|report/?$|canned/?$)[^/]+)?|support/tickets/[^/]+/view", ("support.write", "moderation.write")))]

# Analysts work with totals (/admin/bi, /admin/finance/overview), not with one person's money.
PEOPLES_MONEY = re.compile(r"/admin/(?:advertisers(?:/[^/]+/invoice)?|orgs|subscriptions|journal|ledger(?:/.+)?|payouts|kyc|store|books/(?:liability|statements/.+)|money/(?:orders.*|refund-requests)|ads/invoices.*|risk/flags|service-credits/.+)/?")
CONTACT = ("users.write", "support.write", "privacy.write")

def may_see(db: Session, a: M.User, *need: str) -> bool:
    from .perms import user_perms
    return a.role in ("owner", "auditor") or bool(set(need) & user_perms(db, a))

def hide_email(db: Session, a: M.User, rows: list[dict]) -> list[dict]:
    """The whole address only for staff who answer people or change accounts."""
    from .v2common import mask_email
    return rows if may_see(db, a, *CONTACT) else [{**r, "email": mask_email(r["email"])} for r in rows]

def private_read(db: Session, u: M.User, path: str) -> None:
    if u.role == "analyst" and PEOPLES_MONEY.fullmatch(path) and not break_glass_active(db, u): raise HTTPException(403, "Analysts see totals, not one person's money")
    need = next((n for rx, n in PRIVATE_READS if rx.fullmatch(path)), None)
    if not need: return
    from .perms import user_perms
    if u.role != "auditor" and not set(need) & user_perms(db, u): raise HTTPException(403, f"Requires permission: {' or '.join(need)}")
    db.info["private_read"] = path[:200]      # logged once the page's own permission is there too

def log_private_read(db: Session, u: M.User) -> None:
    if path := db.info.pop("private_read", None):
        from .security import audit
        audit(db, u.handle, "staff.private_read", path); db.commit()

def enforce_staff(db: Session, u: M.User, request: Request):
    hours = int(_setting(db, "security.staffSessionHours") or 12)
    if not proved_within(request.headers.get("authorization", ""), hours * 3600):   # no proof time (older session, e-mail change, device sign-in): sign in, the owner too
        raise HTTPException(401, "Admin session expired — sign in again")
    if u.role == "owner": return
    from .ratelimit import client_ip
    if not _ip_ok(client_ip(request), _setting(db, "security.adminIpAllow") or ""):
        raise HTTPException(403, "The admin console isn't available from this network")
    sc = scope(db, u.id)
    from .route_path import route_path
    asked = request.query_params.get("module")
    for mod in (_module_of(route_path(request.scope), asked), _module_of("", asked)):      # both the address and the query must be allowed
        if sc["modules"] and mod and mod not in sc["modules"]: raise HTTPException(403, f"Your admin access doesn't cover {mod.capitalize()}")
    if sc["brands"]:
        from .brand_desk import only_brands; only_brands(db, sc["brands"], request, route_path(request.scope))
    z = request.query_params.get("zone") or request.query_params.get("state")
    if sc["zones"] and z and z not in sc["zones"]: raise HTTPException(403, f"Your admin access doesn't cover {z}")
    if sc["zones"] and route_path(request.scope).startswith("/admin/kv/") and request.path_params.get("ns") not in SETTINGS_KV:
        raise HTTPException(403, NOT_HERE)
    if sc["zones"] and request.method in ("GET", "HEAD") and not may_read(request, route_path(request.scope)): raise HTTPException(403, NOT_HERE)
    if request.method in ("GET", "HEAD") and reported(db, route_path(request.scope), request.path_params)[1] == u.id: raise HTTPException(404, "Not found")      # who reported them stays unknown to them
    if sc["zones"]:
        db.info["staff_zones"] = sc["zones"]
        path = route_path(request.scope)
        for who in (people_named(db, request, path) | (case_of(db, path, request.path_params) if request.method not in ("GET", "HEAD") else set())) - {u.id}:
            if outside_zones(db, sc["zones"], str(who)): raise HTTPException(403, "Your admin access doesn't cover this person's state")
        if request.method in ("GET", "HEAD"): narrow(db, sc["zones"])      # after the questions above: they must see the other people's records
    if request.method not in ("GET", "HEAD") and (path := route_path(request.scope)).startswith("/admin/"): not_about_yourself(db, u, request, path)
    elif request.method == "GET": private_read(db, u, route_path(request.scope))


def break_glass_active(db: Session, u: M.User) -> bool:
    r = db.get(M.KV, (BG_NS, u.id))
    return bool(r and (r.value or {}).get("until", 0) > M.now_ms())


# ---------- API ----------
def _owner_or_security(u: M.User):
    if u.role not in ("owner", "security_admin", "super_admin"): raise HTTPException(403, "Only the owner or a security admin can do that")

class ScopeIn(BaseModel):
    modules: list[str] = Field(default_factory=list, max_length=2); zones: list[str] = Field(default_factory=list, max_length=60)
    districts: list[str] | None = Field(default=None, max_length=100)      # the Shop desks only (shop_admin.Where); None = leave as it is
    brands: list[str] | None = Field(default=None, max_length=50)      # only these brands (brand_desk.py); None = leave as it is
    reason: str = Field(min_length=3, max_length=300)
    # R136 item 6 (enforced while features.staff_scopes is ON)
    campaignIds: list[str] = Field(default_factory=list, max_length=200); readOnly: bool | None = None; draftOnly: bool | None = None; canApprove: bool | None = None
    moneyVisible: bool | None = None; export: bool | None = None; endsAt: int | None = Field(default=None, ge=0)   # None = as today

@router.get("/admin/staff/{uid}/scope")
def get_scope(uid: str, u: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    _owner_or_security(u); s = scope(db, uid); s.pop("set", None); return {"userId": uid, **s, "enforced": scopes_on(db)}

@router.put("/admin/staff/{uid}/scope")
def put_scope(uid: str, b: ScopeIn, u: M.User = Depends(perm("security")), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change", always=True))):
    _owner_or_security(u)
    from .perms import STAFF_ROLES
    t = db.get(M.User, uid)
    if not t or t.role not in STAFF_ROLES or t.role == "owner": raise HTTPException(404, "Staff member not found")
    if t.role in ("super_admin", "security_admin") and u.role != "owner": raise HTTPException(403, "Only the owner limits the access of admins like you")
    if any(m not in ("hush", "glow") for m in b.modules): raise HTTPException(400, "modules: hush and/or glow")
    zones = sorted({z.strip().upper() for z in b.zones if z.strip()})
    if any(len(z) > 12 for z in zones): raise HTTPException(400, "Zone codes are short (e.g. TN, KA)")
    if b.endsAt is not None and b.endsAt <= M.now_ms(): raise HTTPException(400, "endsAt must be in the future")
    if t.id == u.id: raise HTTPException(403, "Somebody else sets your own access")
    before = scope(db, uid); before.pop("set", None)
    cities = sorted(set(b.districts)) if b.districts is not None else [d for d in before["districts"] if not zones or d.split(":")[0] in zones]
    if cities:
        from .geo_india import GeoDistrict
        if bad := [d for d in cities if not db.get(GeoDistrict, d)]: raise HTTPException(400, f"No such district: {bad[0][:40]}")
        zones = sorted({*zones, *(d.split(":")[0] for d in cities)})
    brands = sorted(set(b.brands)) if b.brands is not None else before["brands"]
    if b.brands:
        from .brands import Brand
        if bad := [x for x in brands if not db.get(Brand, x)]: raise HTTPException(400, f"No such brand: {bad[0][:40]}")
    val = {"districts": cities, **({"brands": brands} if brands else {}), "modules": sorted(set(b.modules)), "zones": zones, "campaignIds": sorted({c.strip() for c in b.campaignIds if c.strip()})[:200], "readOnly": b.readOnly,
           "draftOnly": b.draftOnly, "canApprove": False if (b.draftOnly or b.readOnly) else b.canApprove, "moneyVisible": b.moneyVisible, "export": b.export, "endsAt": b.endsAt}
    from .kvutil import kv_put
    kv_put(db, SCOPE_NS, uid, val)
    audit(db, u.handle, "staff.scope", f"{t.handle} {before} → {val} · {b.reason[:120]}"); db.commit()
    return {"userId": uid, **val}

class BreakGlassIn(BaseModel): reason: str = Field(min_length=10, max_length=500); minutes: int = Field(default=30, ge=5, le=BG_MAX_MIN)

@router.post("/admin/break-glass")
def break_glass(b: BreakGlassIn, u: M.User = Depends(perm()), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change", always=True))):
    if u.role != "security_admin": raise HTTPException(403, "Emergency access is for security admins")
    if not u.totp_secret: raise HTTPException(403, "Turn on two-factor sign-in first")
    until = M.now_ms() + b.minutes * 60_000
    val = {"until": until, "reason": b.reason, "at": M.now_ms()}
    from .kvutil import kv_put
    kv_put(db, BG_NS, u.id, val)
    for w in db.scalars(select(M.User).where(M.User.role.in_(("owner", "security_admin")), M.User.id != u.id)):
        db.add(M.Notice(user_id=w.id, kind="security", title=f"Emergency admin access used by {u.handle}", body=f"{b.minutes} min · {b.reason[:200]}"))
    audit(db, u.handle, "staff.break_glass", f"{b.minutes}min · {b.reason[:200]}"); db.commit()
    try:
        from .push import queue
        for w in db.scalars(select(M.User.id).where(M.User.role == "owner")): queue(w, "security", "Emergency admin access used", f"{u.handle}: {b.reason[:120]}", {}, force=True)
    except Exception: pass
    return {"active": True, "until": until}

@router.get("/admin/break-glass")
def break_glass_status(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = db.get(M.KV, (BG_NS, u.id)); v = (r.value or {}) if r else {}
    return {"active": v.get("until", 0) > M.now_ms(), "until": v.get("until"), "reason": v.get("reason")}

@router.delete("/admin/break-glass")
def end_break_glass(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = db.get(M.KV, (BG_NS, u.id))
    if r: r.value = {**(r.value or {}), "until": 0, "endedAt": M.now_ms()}
    audit(db, u.handle, "staff.break_glass_end", ""); db.commit()
    return {"active": False}
