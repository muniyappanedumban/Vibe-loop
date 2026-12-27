"""The action log with fields of its own (switch auditFields, OFF; booking27 A3): role, value before, value after, the record it is about, the second person's request, and the request it came from.

security.audit() writes the line as before; this fills audit_log.more for changes that staff make. Nobody has to pass the values: what changed in the tables below in the same transaction is
read from the session itself. Only names of settings, states, prices and rules are kept. Never a secret, an address, a number or a name of a person: such a value is written as "changed".
The table stays append-only; a line is written whole and never touched again. Off: no line gets the fields, and those that have them keep them."""
import json, re
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .security import APPROVAL, SOURCE

SWITCH = "auditFields"; BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("core", "vibeloop5", "normal", []))
KV = ("flag", "kill", "settings", "feature", "money", "tax", "gst", "shop", "shoppayout", "commission")
RULES = {"ShopFeeRule": ("kind", "rule", "until_at"), "ShopPlan": ("name", "price", "days", "trial_days", "active", "what"), "ShopOffer": ("state", "rule", "until_at", "most_uses"), "PriceItem": ("price", "amount", "enabled", "active", "status"),
         "Plan": ("price", "active", "hidden"), "MembershipTier": ("price", "active"), "GiftItem": ("price", "active")}      # a new row counts too
STATES = {"ShopSettlement": ("state", "amount"), "ShopStore": ("state",), "ShopCase": ("state", "penalty"), "Order": ("status",), "Refund": ("status",), "Payout": ("status",), "User": ("role", "suspended"), "ApprovalRequest": ("status",), "Campaign": ("status", "budget")}
HIDE = re.compile(r"key|secret|token|pass|pin$|otp|code$|vpa|upi|account|ifsc|phone|mobile|mail|address|holder|pan$|gstin|person|handle|(^|_)by$|url|text|note|why", re.I); ID = re.compile(r"\b[a-z]{1,8}_[A-Za-z0-9]{5,40}\b"); MOST = 40


def on(db: Session) -> bool:
    """Not realtime.feature(): that would name this switch on every page where staff change something."""
    if SWITCH not in db.info:
        from .config_resolver import features_of
        with db.no_autoflush: db.info[SWITCH] = features_of(db, None).get("auditFields") is True
    return db.info[SWITCH]

def _safe(k: str, v):
    if v is None or isinstance(v, bool): return v
    if HIDE.search(k): return "changed"
    if isinstance(v, (int, float)): return v if abs(v) < 10**14 else "changed"
    if isinstance(v, str): return v if len(v) <= 60 and "@" not in v and not re.search(r"\d{9,}", v) else "changed"
    if isinstance(v, (list, tuple)): return [_safe(k, x) for x in v[:20]]
    if isinstance(v, dict): return {str(a)[:60]: _safe(str(a), b) for a, b in list(v.items())[:MOST]}
    return "changed"

def _differ(name: str, a, b, out: dict) -> None:
    """Of a set of settings only what is different, each by its own name."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in list({**a, **b})[:400]:
            if a.get(k) != b.get(k): _differ(f"{name}.{k}", a.get(k), b.get(k), out)
    elif len(out) < MOST: k = name.rsplit(".", 1)[-1]; out[name[:120]] = [_safe(k, a), _safe(k, b)]

def _seen(o, new: bool, info: dict) -> None:
    kind = type(o).__name__
    if kind == "KV": cols = ("value",) if o.ns in KV else ()
    else: cols = RULES.get(kind) or (() if new else STATES.get(kind, ()))
    if not cols: return
    st = inspect(o); got: dict = {}; label = f"{o.ns}.{o.key}" if kind == "KV" else ""
    for c in cols:
        if c not in st.attrs: continue
        h = st.attrs[c].history
        if not h.has_changes(): continue
        a, b = (h.deleted[0] if h.deleted else None), (h.added[0] if h.added else None)
        if a == b: continue
        _differ(label or c, {} if a is None and isinstance(b, dict) else a, b, got)
    if got:
        ref = label or str(getattr(o, "id", "") or ""); box = info.setdefault("audit_seen", {}).setdefault((kind, ref), {})
        for k, (a, b) in got.items(): box[k] = [box[k][0] if k in box else a, b]

@event.listens_for(Session, "before_flush")
def _collect(db, ctx, instances=None):
    lines = [x for x in db.new if isinstance(x, M.Audit) and x.more is not None]
    if not SOURCE.get() and not lines: return
    for o in db.dirty: _seen(o, False, db.info)
    for o in db.new:
        if not isinstance(o, M.Audit): _seen(o, True, db.info)
    if not lines or not (seen := db.info.pop("audit_seen", None)): return
    many = len(seen) > 1; before, after = {}, {}
    for (kind, ref), box in seen.items():
        for k, (a, b) in box.items():
            if len(after) >= MOST: break
            n = f"{ref} {k}" if many and kind != "KV" else k; before[n], after[n] = a, b
    first = next((r for (_, r) in seen if r), "")
    for x in lines: x.more = {**x.more, **{k: v for k, v in (("before", before), ("after", after)) if k not in x.more}, "ref": x.more.get("ref") or first}

@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def _forget(db): db.info.pop("audit_seen", None); db.info.pop(SWITCH, None)

def of(db: Session, actor: str, detail: str, ref: str, before, after) -> dict | None:
    """What one line gets. None: the switch is off, or it isn't staff's doing."""
    src = SOURCE.get()
    if not (src or ref or before is not None) or not on(db): return None
    role = next((o.__dict__.get("role") for o in list(db.identity_map.values()) if isinstance(o, M.User) and o.__dict__.get("handle") == actor), None)
    m = ID.search(detail or ""); out = {"role": role or "system", "ref": (ref or (m.group(0) if m else ""))[:80], "approval": APPROVAL.get(), "request": src[:200]}
    if before is not None or after is not None: out |= {"before": _safe("", before), "after": _safe("", after)}
    return out

def shown(x: M.Audit) -> dict: return {k: v for k, v in (x.more or {}).items() if v not in (None, "", {})}
COLS = ["role", "ref", "before", "after", "approval", "request"]
def cells(x: M.Audit) -> list: m = x.more or {}; return [v if isinstance(v := m.get(k), str) else "" if v is None else json.dumps(v, ensure_ascii=False) for k in COLS]
def where(ref: str, role: str) -> list: return [c for c in ((M.Audit.more["ref"].as_string() == ref) if ref else None, (M.Audit.more["role"].as_string() == role) if role else None) if c is not None]
