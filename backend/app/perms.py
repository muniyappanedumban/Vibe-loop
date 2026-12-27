"""Granular admin roles: a server-side role -> permission map.

Every admin route depends on `perm("<area>")` (read for GET/HEAD, write otherwise) or `perm("<area>.<read|write>")`.
`owner` always holds every permission; the other staff roles read their grants from the `staff_roles` table
(falling back to DEFAULT_MATRIX). Only the owner edits the matrix (`roles.manage`, not grantable).
Switch `security.granularRoles` (global): off -> staff checks fall back to owner-only."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

# EM-19: platform/Hush/Glow/regional admins, support manager vs agent, ads/brand/verification/creator managers, config,
# devops and compliance roles. Module (Hush/Glow) and zone scope live in staff_security (kv ns "staff_scope").
NEW_ROLES = ("custom", "hush_admin", "glow_admin", "regional_admin", "support_manager", "ads_manager", "brand_manager", "verification_manager",
             "creator_manager", "config_manager", "devops_admin", "compliance_officer", "translator", "campaign_reviewer", "read_only",
             "finance_viewer", "pricing_editor", "finance_approver", "refund_operator", "payout_approver", "ads_operator")
STAFF_ROLES = ("owner", "super_admin", "ops_admin", "moderator", "security_admin", "finance_admin", "marketing_admin", "analyst", "support", "rights_reviewer", "auditor", "admin") + NEW_ROLES
EDITABLE_ROLES = ("super_admin", "ops_admin", "moderator", "security_admin", "finance_admin", "marketing_admin", "analyst", "support", "rights_reviewer", "auditor") + NEW_ROLES
ROLE_LABELS = {"super_admin": "Platform Admin", "support": "Support Agent", "support_manager": "Support Manager", "read_only": "Read-only", "campaign_reviewer": "Campaign Reviewer"}
LEGACY = {"admin": "super_admin"}  # pre-matrix role name keeps working with super_admin grants

AREAS = {
    "users": "Members: look up / suspend accounts", "moderation": "Reports, appeals, safety checks and extra features",
    "content": "Pages, blog, announcements", "support": "Reviews, Speak Up, help desk", "finance": "Payouts, refunds, reconciliation, store, plans",
    "marketing": "Promos, Boosts (sponsored cards), campaigns",
    "config": "Switches, app settings, zones, languages, integrations", "security": "Sessions, 2FA, abuse, E2EE",
    "privacy": "Privacy requests, retention", "ops": "Realtime, calls, push, uploads, health", "audit": "Paper trail",
    "analytics": "Dashboards and stats", "roles": "See the role matrix", "rights": "Media rights registry, licences, upload rights review",
    "languages": "Translations and language packs", "pricing": "Prices: prepare a new price (publishing is a separate right)",
    "refunds": "Refund requests (to decide on one, a person also needs the right to approve refunds)", "payouts": "Creator payouts (to send one, a person also needs the right to approve payouts)", "adreview": "Review ad campaigns and creatives (approve / reject / remove)",
    "papers_final": "Papers: the final yes (a store, a driver, a vehicle, a check, payout details). Whoever only checks papers does not have it",
    "shop_stores": "Shop: stores, products, links, orders and offers", "shop_drivers": "Shop: delivery people and their papers",
    "shop_money": "Shop: fees, plans, wallets and money to stores", "shop_help": "Shop: tickets, warnings and help",
    "staff_people": "Our team: people who work for the brands, their days, leave and expenses (pay needs Finance, write)",
    "income_rules": "Creators' income: limits, budgets and what counts", "income_rates": "Creators' income: amounts for views, ads and people",
    "income_review": "Creators' income: look at one person's earnings", "income_adjust": "Creators' income: a change by hand, with a reason", "income_approve": "Creators' income: close and approve a month",
    "income_fraud": "Creators' income: views that need a look, hold and free", "income_reports": "Creators' income: reports and what we owe",
    "joining": "Joining and fees: who waits, a place to check, opening or closing one account, what each kind of account gets (amounts need Pricing, rules need Finance)",
    "trust_docs": "Trust & Seals: open ID documents (with a reason) and decide checks. The owner gives this to one named person at a time",
    "campaigns": "Creator campaigns: the staff desk (look first, allow, refuse, take down) and the agency links between creators",
}
READ_ONLY = {"audit", "analytics", "roles"}
PERMISSIONS = [f"{a}.{x}" for a in AREAS for x in (("read",) if a in READ_ONLY else ("read", "write"))]
# EM-19-024 action-level permissions: delete / approve / export can be granted or withheld separately from area write.
# Backward compatible: a role that holds <area>.write and lists no action for that area (and no "<area>.limited" marker)
# keeps every action, exactly as before. Listing any action — or the marker — makes that area's actions explicit.
ACTIONS = ("delete", "approve", "export")
ACTION_PERMS = [f"{a}.{x}" for a in AREAS if a not in READ_ONLY for x in ACTIONS] + ["users.suspend"]      # suspending and opening an account: part of users.write unless the role says users.no_suspend
LIMITED = [f"{a}.limited" for a in AREAS if a not in READ_ONLY] + ["users.no_suspend"]
ALL = set(PERMISSIONS) | set(ACTION_PERMS) | set(LIMITED)

def expand_actions(grants: set[str]) -> set[str]:
    out = set(grants)
    for a in AREAS:
        if a in READ_ONLY or f"{a}.write" not in grants: continue
        explicit = f"{a}.limited" in grants or any(f"{a}.{x}" in grants for x in ACTIONS)
        if not explicit: out |= {f"{a}.{x}" for x in ACTIONS}
    if "users.write" in grants and "users.no_suspend" not in grants: out.add("users.suspend")
    if "finance.read" in out: out |= {"pricing.read", "refunds.read", "payouts.read"}   # roles that could read money pages before the split keep reading them
    out |= {f"joining.{x}" for x in ("read", "write") if f"finance.{x}" in out}      # joining and fees was part of finance: whoever had it keeps it
    if "moderation.read" in out: out.add("adreview.read")      # whoever could read the ad review lists before they had a permission of their own keeps reading them
    out |= {f"campaigns.{x}" for x in ("read", "write") if f"moderation.{x}" in out}      # the campaign desk asked for moderation until 27 Dec: whoever ran it keeps it
    return {g for g in out if not g.endswith((".limited", ".no_suspend"))}
OWNER_ONLY = "roles.manage"

INCOME = tuple(a for a in AREAS if a.startswith("income_"))
def _rw(*areas): return [f"{a}.{x}" for a in areas for x in (("read",) if a in READ_ONLY else ("read", "write"))]
DEFAULT_MATRIX: dict[str, list[str]] = {
    "super_admin": [p for p in PERMISSIONS if not p.startswith("trust_docs.")],   # R123: ID documents only for people the owner names
    "ops_admin": _rw("config", "ops", "content", "languages") + ["users.read", "moderation.read", "support.read", "analytics.read", "audit.read"],
    "moderator": _rw("moderation", "adreview") + ["users.read", "content.read", "support.read"],
    "security_admin": _rw("security", "privacy", "users") + ["moderation.read", "ops.read", "audit.read"],
    "finance_admin": _rw("finance", "pricing", "refunds", "payouts", *INCOME) + ["users.read", "analytics.read", "audit.read", "marketing.read"],
    "marketing_admin": _rw("marketing", "content") + ["analytics.read", "users.read"],
    "analyst": ["analytics.read", "users.read", "finance.read", "moderation.read", "ops.read"],
    "support": _rw("support") + ["users.read", "moderation.read", "privacy.read", "content.read"],
    "rights_reviewer": _rw("rights") + ["content.read", "moderation.read", "users.read", "audit.read"],
    "auditor": [p for p in PERMISSIONS if p.endswith(".read") and not p.startswith(("trust_docs.", "staff_people."))],  # read-only auditor: sees everything, changes nothing
    # EM-19 roles (scope by module/zone is added per person in Staff security):
    "custom": [],   # EM-19-020: the person's named custom role (kv ns "custom_role") decides; nothing by default
    "hush_admin": _rw("moderation", "support", "ops") + ["users.read", "content.read", "analytics.read", "audit.read"],
    "glow_admin": _rw("moderation", "content", "support") + ["users.read", "marketing.read", "analytics.read", "audit.read"],
    "regional_admin": _rw("moderation", "support", "content") + ["users.read", "analytics.read"],
    "support_manager": _rw("support", "users") + ["moderation.read", "privacy.read", "content.read", "analytics.read", "audit.read"],
    "ads_manager": _rw("marketing", "adreview") + ["finance.read", "analytics.read", "users.read", "content.read"],
    "brand_manager": ["marketing.read", "marketing.write", "content.read", "analytics.read", "campaigns.read", "campaigns.write"],      # the campaign desk is their own desk
    "verification_manager": _rw("users") + ["finance.read", "moderation.read", "audit.read"],
    "creator_manager": _rw("content", "rights") + ["users.read", "finance.read", "analytics.read"],
    "config_manager": _rw("config", "languages") + ["ops.read", "audit.read"],
    "devops_admin": _rw("ops") + ["config.read", "security.read", "audit.read", "analytics.read"],
    "compliance_officer": _rw("privacy") + ["audit.read", "users.read", "security.read", "finance.read", "moderation.read"],
    # India-only admin spec §14 (vibeloop6 request): translator, campaign reviewer, read-only
    "translator": _rw("languages") + ["content.read"],
    "campaign_reviewer": _rw("adreview") + ["marketing.read", "analytics.read"],   # reviews only — no marketing.write (policy) or finance (spend)
    # India pricing/payments spec §9: finance roles. Maker-checker stays in the money code (a different person approves);
    # "X.limited" withholds delete/approve/export so editors and operators can prepare but never sign off.
    "finance_viewer": ["finance.read", "pricing.read", "refunds.read", "payouts.read", "analytics.read"],
    "pricing_editor": _rw("pricing") + ["pricing.limited", "finance.read"],
    "finance_approver": _rw("pricing", "refunds", "payouts", "income_approve") + ["pricing.approve", "refunds.approve", "payouts.approve", "finance.read", "analytics.read", "audit.read"],
    "refund_operator": _rw("refunds") + ["refunds.limited", "finance.read", "support.read", "users.read"],
    "payout_approver": _rw("payouts") + ["payouts.approve", "payouts.delete", "payouts.limited", "finance.read", "users.read"],
    "ads_operator": _rw("marketing") + ["marketing.limited", "adreview.read", "analytics.read"],   # runs campaigns; can't approve its own or touch money
    "read_only": [p for p in PERMISSIONS if p.endswith(".read") and p.split(".")[0] not in ("audit", "security", "finance", "payouts", "refunds", "trust_docs", "shop_money", "shop_drivers", "joining", *INCOME)],
}

def granular_on(db: Session, u) -> bool:
    from .user_app import setting
    return bool(setting(db, "security.granularRoles", u))

def role_perms(db: Session, role: str) -> set[str]:
    role = LEGACY.get(role, role)
    if role == "owner": return (ALL - set(LIMITED)) | {OWNER_ONLY}
    if role not in EDITABLE_ROLES: return set()
    row = db.get(M.StaffRole, role)
    return expand_actions(set(row.perms if row else DEFAULT_MATRIX[role]) & ALL)

def user_perms(db: Session, u) -> set[str]:
    if u.role == "owner": return (ALL - set(LIMITED)) | {OWNER_ONLY}
    if u.role not in STAFF_ROLES or not granular_on(db, u): return set()
    from .staff_security import break_glass_active
    if break_glass_active(db, u): return {p for p in {*PERMISSIONS, *ACTION_PERMS} if not p.startswith("trust_docs")} | role_perms(db, u.role)   # not ID documents (R123: people the owner names) · time-boxed emergency access (audited, owner notified)
    if u.role == "custom": return custom_perms(db, u.id)
    return role_perms(db, u.role)

# ---------- EM-19-020 custom roles · EM-19-021 permission groups ----------
CUSTOM_NS = "custom_role"          # key "def:<name>" → {perms, label, by, at};  key "user:<uid>" → {name}
PERMISSION_GROUPS = {              # named bundles the owner composes custom roles from
    "moderation": _rw("moderation"), "support_desk": _rw("support") + ["users.read"], "content_publishing": _rw("content"),
    "marketing": _rw("marketing") + ["analytics.read"], "finance_view": ["finance.read", "analytics.read"], "finance_ops": _rw("finance"),
    "configuration": _rw("config"), "operations": _rw("ops"), "privacy_desk": _rw("privacy") + ["users.read"],
    "rights_review": _rw("rights"), "shop_manager": _rw("shop_stores", "shop_drivers", "shop_help"), "shop_finance": _rw("shop_money"), "shop_support": _rw("shop_help") + ["shop_stores.read"],
    "shop_papers": _rw("shop_stores", "shop_drivers"), "read_only_audit": [p for p in PERMISSIONS if p.endswith(".read")],
    "hr": _rw("staff_people") + ["users.read"], "department_manager": _rw("staff_people") + ["staff_people.limited", "staff_people.approve"],      # pay stays with finance (employees.py)
}

def custom_perms(db: Session, uid: str) -> set[str]:
    a = db.get(M.KV, (CUSTOM_NS, f"user:{uid}"))
    d = db.get(M.KV, (CUSTOM_NS, f"def:{(a.value or {}).get('name')}")) if a else None
    return expand_actions(set((d.value or {}).get("perms", [])) & ALL) if d else set()

def action_of(request: Request) -> str | None:
    """EM-19-024: which action an admin request is, applied centrally so every route gets it without per-route edits:
    DELETE → delete; …/approve, …/decide, …/review → approve; any path segment containing "export" → export."""
    from .route_path import route_path
    path = route_path(request.scope).rstrip("/")
    if request.method == "DELETE": return "delete"
    last = path.rsplit("/", 1)[-1]
    if request.method in ("POST", "PUT") and last in ("approve", "decide", "review", "verify"): return "approve"
    if "export" in path or path.endswith(".csv") or request.query_params.get("format", "").lower() == "csv": return "export"
    return None

MONEY_AREAS = {"finance", "pricing", "refunds", "payouts", "shop_money", "joining"}

ROUTINE = ("/admin/money/methods", "/admin/money/plans", "/admin/money/plan-slots", "/admin/money/settings", "/admin/money/pay-modes", "/admin/finance/burn-rate", "/admin/costs/")      # settings only: no refund, payout, key, UPI ID or "paid" mark

def money_step_up(db: Session, u, request: Request):
    """Same rule as stepup.require_step_up("payment"): off unless security.stepUp; a sign-in < 5 min old or a valid
    X-Step-Up token for scope "payment" passes; otherwise 401 step_up_required."""
    from . import stepup
    if not stepup._on(db): return
    if stepup.fresh(request.headers.get("authorization", "")): return
    tok = request.headers.get("x-step-up", "")
    from .route_path import route_path
    if tok and stepup._token_ok(tok, u, "payment", routine=route_path(request.scope).startswith(ROUTINE)): return      # owner 26 Dec: ordinary settings ask once in 30 minutes, everything that moves money still in 5
    raise HTTPException(401, {"code": "step_up_required", "scope": "payment", "methods": stepup.methods(db, u), "message": "Confirm it's you to continue"})

def may_suspend(db: Session, u) -> None:
    if u.role != "owner" and "users.suspend" not in user_perms(db, u): raise HTTPException(403, "Requires permission: users.suspend")

def is_staff(u) -> bool: return bool(u) and u.role in STAFF_ROLES

def staff_with(db: Session, *rights: str) -> list:
    """Who of the staff is told: the owner, and whoever holds one of these rights, also through a role of their own. The one place for this question: a list of role names left the shop's own roles out."""
    from sqlalchemy import select
    want = set(rights); rows = db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES), M.User.suspended.is_(False)).order_by(M.User.id).limit(500)).all()
    return [x for x in rows if x.role == "owner" or user_perms(db, x) & want]

def _refused(u: M.User, need: str, request: Request) -> None:
    """For the fraud page (staffCheck, OFF). Never in the way of the answer."""
    try: from .risk_more import refused; refused(u.id, need, request.method)
    except Exception: __import__("logging").getLogger("vibeloop.risk").exception("refused change not noted")

def perm(key: str | None = None):
    """Dependency. key=None: any staff role. 'area': read on GET/HEAD else write. 'area.read'/'area.write': exact.
    'area.delete' / 'area.approve' / 'area.export': action-level (EM-19-024; implied by area.write unless the role limits it)."""
    def dep(request: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
        if u.role not in STAFF_ROLES and u.role != "owner": raise HTTPException(403, "Staff only")
        db.info["staff_request"] = request      # settings_guard asks for proof of identity on the same request
        from .user_app import setting
        if not u.totp_secret and setting(db, "security.staffMfaRequired", u):
            raise HTTPException(403, "Turn on two-factor sign-in (Settings → Login & security) to use the admin console")
        from .staff_security import enforce_staff
        db.info.pop("private_read", None); enforce_staff(db, u, request)   # staff session lifetime, admin IP allow-list, module/zone scope (EM-19)
        from .staff_security import enforce_scope
        enforce_scope(db, u, request, key)   # R136 item 6: read-only / draft-only / approve / money / export / campaigns / end date (features.staff_scopes)
        if key and request.method not in ("GET", "HEAD") and key.split(".")[0] in MONEY_AREAS:
            money_step_up(db, u, request)   # India pricing/payments §9: every staff money change re-confirms identity (owner too)
        if u.role == "owner": return u
        if not granular_on(db, u): raise HTTPException(403, "Staff roles are switched off — owner only")
        from .staff_security import log_private_read
        if key is None: log_private_read(db, u); return u
        need = key if "." in key else f"{key}.{'read' if request.method in ('GET', 'HEAD') else 'write'}"
        mine = user_perms(db, u)
        if need not in mine: _refused(u, need, request); raise HTTPException(403, f"Requires permission: {need}")
        act = action_of(request) if need.endswith((".write", ".read")) else None
        if act and not (act == "export" and u.role == "auditor") and f"{need.split('.')[0]}.{act}" in ALL and f"{need.split('.')[0]}.{act}" not in mine:
            _refused(u, f"{need.split('.')[0]}.{act}", request); raise HTTPException(403, f"Requires permission: {need.split('.')[0]}.{act}")
        log_private_read(db, u); return u
    return dep
