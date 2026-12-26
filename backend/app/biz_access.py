"""Vibe Reach §03 / §21 — advertiser team roles and brand-level permissions (vibeloop4, vlq #303).

A business account (Advertiser) is used by its owner and by the members of its organisation workspace (#292). Each member
has one role; every /business/* request needs a permission, decided centrally from the method + path (RULES), so all
existing and future /business endpoints are covered without editing each one. Money changes and exports also need a
fresh identity check (step-up) when security.stepUp is on.

  role               permissions
  owner / admin      everything (team changes stay owner/admin in /org)
  campaign_manager   campaigns + creatives (read/write), reports, leads (read)
  creative_editor    campaigns (read), creatives (read/write)
  analyst            campaigns + creatives (read), reports (read + export)
  lead_operator      campaigns (read), leads (read/write/export)
  billing_manager    billing (read/write: wallet, recharge, invoices, billing profile), campaigns + reports (read)
  read_only / viewer campaigns, creatives, reports, billing (read)
  marketing_manager  campaigns + creatives + brands (read/write), reports (read + export), leads (read)   — R169 §9, given while features.partnerHubRoles is on
  customer_support   leads (read/write), campaigns (read): answers the people who wrote in, never money or reports   — R169 §9, same switch
  manager            = campaign_manager (earlier #292 role) · member = campaigns (read)
"""
import contextvars, re
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import Headers
from . import models as M

AD_ROLES = ("campaign_manager", "creative_editor", "analyst", "lead_operator", "billing_manager", "read_only", "marketing_manager", "customer_support")
NEW_ROLES = ("marketing_manager", "customer_support")      # R169 §9: given only while features.partnerHubRoles is on (OFF); a role given earlier keeps working
ALL = {"campaigns.read", "campaigns.write", "creatives.read", "creatives.write", "reports.read", "reports.export",
       "leads.read", "leads.write", "leads.export", "billing.read", "billing.write", "measure.write", "brands.read", "brands.write"}
GRANTS = {
    "owner": ALL, "admin": ALL,
    "campaign_manager": {"campaigns.read", "campaigns.write", "creatives.read", "creatives.write", "reports.read", "leads.read", "measure.write", "brands.read", "brands.write"},
    "creative_editor": {"campaigns.read", "creatives.read", "creatives.write", "brands.read"},
    "analyst": {"campaigns.read", "creatives.read", "reports.read", "reports.export", "brands.read"},
    "lead_operator": {"campaigns.read", "leads.read", "leads.write", "leads.export", "brands.read"},
    "billing_manager": {"billing.read", "billing.write", "campaigns.read", "reports.read", "brands.read"},
    "read_only": {"campaigns.read", "creatives.read", "reports.read", "billing.read", "brands.read"},
    "marketing_manager": {"campaigns.read", "campaigns.write", "creatives.read", "creatives.write", "reports.read", "reports.export", "leads.read", "brands.read", "brands.write"},
    "customer_support": {"campaigns.read", "leads.read", "leads.write", "brands.read"},
}
GRANTS["viewer"] = GRANTS["read_only"]; GRANTS["manager"] = GRANTS["campaign_manager"]; GRANTS["member"] = {"campaigns.read", "brands.read"}

# (methods, path regex, permission). First match wins; anything else under /business needs owner/admin.
R = re.compile
RULES = [
    ({"GET"}, R(r"^/business/(ad-bundles|hood-sponsor/[^/]+)$"), "campaigns.read"),
    ({"POST", "DELETE"}, R(r"^/business/hood-sponsor/[^/]+$"), "campaigns.write"),
    ({"GET"}, R(r"^/business/account$"), "campaigns.read"),
    ({"GET"}, R(r"^/business/ads-plan$"), "campaigns.read"),      # is Ads Manager open, and until when (ads_plan)
    ({"GET"}, R(r"^/business/notifications$"), "campaigns.read"),          # R176 35: the business notices (business_notices.py)
    ({"POST"}, R(r"^/business/notifications/[^/]+/read$"), "campaigns.read"),
    ({"GET"}, R(r"^/business/brands(/[^/]+)?$"), "brands.read"),                       # A01 brands under one advertiser (#490)
    ({"POST", "PUT"}, R(r"^/business/brands(/[^/]+(/archive)?)?$"), "brands.write"),
    ({"POST"}, R(r"^/business/(wallet/topup|billing/recharge)$"), "billing.write"),
    ({"PUT"}, R(r"^/business/billing$"), "billing.write"),
    ({"GET"}, R(r"^/business/(billing|invoices)(/.*)?$"), "billing.read"),
    ({"GET"}, R(r"^/business/leads(\.csv|/export.*)$"), "leads.export"),
    ({"PUT"}, R(r"^/business/list-app$"), "leads.export"),      # leads go to the business's own customer list (lead_list): like an export, with a fresh check; the route itself asks for the owner
    ({"GET"}, R(r"^/business/list-app$"), "leads.read"),
    ({"GET"}, R(r"^/business/leads(/.*)?$"), "leads.read"),
    ({"POST", "PUT", "PATCH", "DELETE"}, R(r"^/business/leads(/.*)?$"), "leads.write"),
    ({"GET"}, R(r"^/business/.*(\.csv|\.pdf|/export)$"), "reports.export"),
    ({"GET"}, R(r"^/business/campaigns/[^/]+/(report|measurement|audience|versions|two-versions)$"), "reports.read"),
    ({"GET"}, R(r"^/business/(measure|experiments)(/.*)?$"), "reports.read"),
    ({"POST"}, R(r"^/business/(measure/keys|experiments)(/.*)?$"), "measure.write"),
    ({"GET"}, R(r"^/business/(campaigns/[^/]+/creatives|creatives/.*)$"), "creatives.read"),
    ({"POST", "PUT", "DELETE"}, R(r"^/business/(campaigns/[^/]+/creatives|creatives/.*)$"), "creatives.write"),
    ({"GET"}, R(r"^/business/creatives$"), "creatives.read"),                          # the library: every campaign's creatives in one list
    ({"GET"}, R(r"^/business/campaigns/[^/]+/(billing-events|bill-preview)$"), "billing.read"),   # audit 12 Dec: money pages, not for every campaign reader
    ({"GET"}, R(r"^/business/festivals$"), "campaigns.read"),      # festival planner (ad_tools)
    ({"GET"}, R(r"^/business/week$"), "campaigns.read"),      # posts, ads, messages and banners of one week (biz_week)
    ({"GET"}, R(r"^/business/ads/options$"), "campaigns.read"),      # small-shop ads (shop_ads)
    ({"POST"}, R(r"^/business/ads/easy$"), "campaigns.write"),
    ({"GET"}, R(r"^/business/(campaigns(/.*)?|audiences)$"), "campaigns.read"),         # a saved audience is only targeting choices, no people
    ({"POST", "DELETE"}, R(r"^/business/audiences(/[^/]+)?$"), "campaigns.write"),
    ({"POST", "PUT", "PATCH", "DELETE"}, R(r"^/business/campaigns(/.*)?$"), "campaigns.write"),
]
PART = "You work on part of this company. Open the company panel instead"
STEP_UP = {"billing.write": "payment", "leads.export": "export", "reports.export": "export"}

_need: contextvars.ContextVar[tuple | None] = contextvars.ContextVar("biz_need", default=None)


def need_for(method: str, path: str) -> str:
    for ms, rx, perm in RULES:
        if method in ms and rx.match(path): return perm
    return "owner"

class BusinessAccessMiddleware:
    """Pure ASGI: every request passes here, and a BaseHTTPMiddleware costs each one a task group and two streams."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        from .route_path import route_path
        if scope["type"] != "http" or not (path := route_path(scope)).startswith("/business/"): return await self.app(scope, receive, send)
        h = Headers(scope=scope); tok = _need.set((need_for(scope["method"], path.rstrip("/")), h.get("authorization", ""), h.get("x-step-up", ""), scope["method"], path.rstrip("/")))
        try: await self.app(scope, receive, send)
        finally: _need.reset(tok)


def role_in(db: Session, u: M.User):
    """(advertiser, role) for the owner or a workspace member; (None, None) if neither. Somebody who may see only part of a company (enterprise.py) is neither here:
    every page that shows the whole business is closed to them unless it asks for membership() and applies their part itself."""
    a, role = membership(db, u)
    if a and role != "owner":
        from .enterprise import limited
        if limited(db, a.id, u.id, role): return None, None
    return a, role

def membership(db: Session, u: M.User):
    """(advertiser, role) as stored, also for somebody with only part of a company. Only /ent uses it, and the messages below."""
    from . import models_ads as A
    a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))
    if a: return a, "owner"
    seat = db.get(M.KV, ("org_seat", u.id)); oid = (seat.value or {}).get("orgId") if seat else None
    if not oid or not (a := db.get(A.Advertiser, oid)): return None, None
    org = db.get(M.KV, ("org", oid)); mem = ((org.value or {}).get("members") or {}).get(u.id) if org else None
    return (a, mem.get("role")) if mem else (None, None)

def resolve(db: Session, u: M.User):
    """Used by routes_advertisers.my_adv: the business this person may act for, checked against the request's permission."""
    a, role = role_in(db, u)
    if not a and membership(db, u)[0]: raise HTTPException(403, PART)
    if not a: raise HTTPException(404, "No business account — create one first")
    from .enterprise import stopped
    ctx = _need.get()
    if ctx is not None and not ctx[0].endswith(".read") and stopped(db, a.id): raise HTTPException(403, "This company is frozen. Ask LoopVib support.")
    if ctx is None: return a                                   # called outside a /business request (internal use)
    perm, auth, x_step, method, path = ctx
    if perm == "owner":
        if role not in ("owner", "admin"): raise HTTPException(403, "Only the business owner or an admin can do that")
    elif perm not in GRANTS.get(role, set()):
        raise HTTPException(403, f"Your role ({role.replace('_', ' ')}) can't do this — ask the business owner")
    from .ads_plan import must; must(db, a, perm, method, path)      # Ads Manager by plan (OFF)
    if perm in STEP_UP: _step_up(db, u, STEP_UP[perm], auth, x_step)
    return a

def _step_up(db: Session, u: M.User, scope: str, auth: str, x_step: str):
    from . import stepup
    if not stepup._on(db): return
    if stepup.fresh(auth): return
    if x_step and stepup._token_ok(x_step, u, scope): return
    raise HTTPException(401, {"code": "step_up_required", "scope": scope, "methods": stepup.methods(db, u), "message": "Confirm it's you to continue"})


# ---------- explicit helpers for code outside /business/* (e.g. #269 lead-form export) ----------
def biz_can(db: Session, u: M.User, adv_id: str, perm: str) -> bool:
    """True when `u` is the owner of business `adv_id` or a workspace member whose role grants `perm` (see GRANTS)."""
    a, role = role_in(db, u)
    return bool(a and a.id == adv_id and perm in GRANTS.get(role, set()))

def require_biz(db: Session, u: M.User, adv_id: str, perm: str, authorization: str = "", x_step_up: str = ""):
    """403 unless biz_can; for money/export permissions also runs the step-up check (pass the request's Authorization and
    X-Step-Up headers). 404 when the person has nothing to do with that business, so ids don't leak."""
    a, role = role_in(db, u)
    if not a or a.id != adv_id: raise HTTPException(404, "Not found")
    if perm not in GRANTS.get(role, set()): raise HTTPException(403, f"Your role ({(role or '').replace('_', ' ')}) can't do this — ask the business owner")
    if perm in STEP_UP: _step_up(db, u, STEP_UP[perm], authorization, x_step_up)
