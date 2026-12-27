"""R135 §6: the ONE entitlement check. It is a facade over what already exists, not a second engine:
  platform plans      M.Plan + M.Subscription + kv plan_features (routes_subs.has_feature), team seats (plan_extras)
  one-time purchases  kv ent:<uid> = {key: {until, order, source}}: grant()/revoke() here, idempotent per order, ended by a refund
  creator access      creator memberships (routes_earn tiers; members_posts.may_see for posts): creator_member(db, u, creator_id, min_tier)
Every server decision asks has(db, user, key): the admin's master switch for the key first, then "free for everyone" (admin), then a plan,
a seat or a one-time grant. A user's own preference never widens it (callers ask has() first, then the preference).

Keys: routes_subs.FEATURE_KEYS plus the R135 ones below. ADMIN_FREE: config entitlements.free = [keys] the admin makes free for all.
Ledger: LEDGER_KINDS names the separate category of every kind of money (§9/§11); ledger.LedgerEntry.kind holds it (14 characters)."""
from sqlalchemy.orm import Session
from . import models as M

R135_KEYS = ("studio_video", "studio_audio", "hd_export", "uhd_export", "watermark_free", "exclusive_access", "community_boost")      # community_boost: R164 group boosts (group_boost)
COMPLETE = ("studio_video", "studio_audio", "hd_export", "uhd_export", "watermark_free")
LEDGER_KINDS = {      # category -> LedgerEntry.kind (<= 14 chars); one category per kind of money, never mixed
    "subscription": "subscription", "studio_sub": "studio_sub", "hd_export": "hd_export", "exclusive": "exclusive",
    "creator_membership": "membership", "creator_fee": "creator_fee", "user_badge": "badge_user", "creator_badge": "badge_creator",
    "advertiser_badge": "badge_adv", "campaign_badge": "badge_campaign", "campaign_fee": "campaign", "lead_fee": "lead_fee",
    "install_fee": "install_fee", "download_fee": "download_fee", "refund": "refund", "adjustment": "adjustment", "payout": "payout",
    "tip": "tip", "gift": "gift", "digital": "digital",
}
NS = "ent"


def keys() -> tuple:
    from .routes_subs import FEATURE_KEYS
    return tuple(dict.fromkeys((*FEATURE_KEYS, *R135_KEYS)))


def _admin(db: Session, u) -> dict:
    from .config_resolver import resolve
    return resolve(db, u).get("entitlements") or {}


def master_on(db: Session, u, key: str) -> bool:
    """The admin's emergency switch per key: config entitlements.off = [keys] turns a key off for everybody, paid or not."""
    return key not in set(_admin(db, u).get("off") or [])


def has(db: Session, u: M.User | None, key: str, rules: bool = True) -> bool:
    """rules: the admin's access rules and the person's own "off" (access.py) decide first, while features.access_v2 is ON."""
    if not u or key not in keys() or u.suspended: return False
    if not master_on(db, u, key): return False
    if rules:
        from .realtime import feature
        if feature(db, u, "access_v2"):
            from .access import ADULT_ONLY, own_pref, ruling
            from .adult import is_known_adult
            if key in ADULT_ONLY and not is_known_adult(u): return False
            r = ruling(db, u, key)
            if not r and (h := ruling(db, u, key, "hush")) and h.model == "free": r = h      # who asks has no section: given in one is given; refused in Hush alone isn't refused in Glow
            if (r and r.model == "denied") or own_pref(db, u, key) is False: return False
            if r and r.model == "free": return True      # "partial" names parts only its own screen knows: the plan decides here
    if key in set(_admin(db, u).get("free") or []): return True
    from .routes_subs import has_feature, FEATURE_KEYS
    if key in FEATURE_KEYS and has_feature(db, u, key): return True
    if key in FEATURE_KEYS:
        from .plan_extras import seat_sub
        from .routes_subs import entitled, plan_features
        if (ss := seat_sub(db, u.id)) and entitled(ss) and key in plan_features(db, ss.plan_id): return True
    if key in COMPLETE:      # LoopVib's own tools belong to the Complete plan too; other creators' content and group boosts don't
        from .routes_subs import current_sub, entitled, settle_time
        settle_time(db, u.id)
        if (s := current_sub(db, u.id)) and s.plan_id.split("--")[0] == "std_all" and entitled(s): return True
    g = ((db.get(M.KV, (NS, u.id)) or M.KV(value={})).value or {}).get(key) or {}
    if bool(g) and (g.get("until") is None or g["until"] > M.now_ms()): return True
    from .special_accounts import gives; return key not in FEATURE_KEYS and gives(db, u, key)      # the plan keys were asked in has_feature


def grant(db: Session, uid: str, key: str, order_id: str, until: int | None, source: str) -> bool:
    """A one-time purchase (or an admin grant): idempotent per order. Returns False when this order was already applied, or was refunded (a late or
    repeated payment message never gives back what a refund ended). Each order keeps its own end; "until" is worked out from the orders left."""
    if key not in keys(): raise ValueError(f"unknown entitlement {key}")
    r = db.get(M.KV, (NS, uid), with_for_update=True)
    v = dict((r.value if r else None) or {}); cur = v.get(key) or {}; orders = dict(cur.get("orders") or {})
    if order_id in orders or order_id in (cur.get("refunded") or []): return False
    v[key] = _ent({**orders, order_id: until}, cur.get("refunded") or [], source)
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=uid, value=v)); db.flush()
    return True


def _ent(orders: dict, refunded: list, source: str | None) -> dict:
    ends = list(orders.values())
    return {"orders": orders, "refunded": refunded, "source": source, "until": 0 if not ends else None if None in ends else max(ends)}     # None = for ever, 0 = nothing left


def revoke(db: Session, uid: str, key: str, order_id: str | None = None):
    """A refund of that order (or an admin revoke of everything when order_id is None). A refund that arrives before its purchase is remembered too."""
    if key not in keys(): raise ValueError(f"unknown entitlement {key}")
    r = db.get(M.KV, (NS, uid), with_for_update=True)
    v = dict((r.value if r else None) or {}); cur = v.get(key) or {}; orders = dict(cur.get("orders") or {})
    gone = list(orders) if order_id is None else [order_id]
    if not gone: return
    for o in gone: orders.pop(o, None)
    v[key] = _ent(orders, sorted({*(cur.get("refunded") or []), *gone}), cur.get("source"))
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=uid, value=v)); db.flush()


def creator_member(db: Session, u: M.User | None, creator_id: str, min_tier: str | None = None) -> bool:
    """Creator-scoped access (exclusive content, creator subscriptions): a paid-up membership of that creator (active, or cancelled but paid
    until renews_at), at least min_tier by price. The same rule as members_posts.may_see (R105)."""
    if not u: return False
    if u.id == creator_id: return True
    return _tier_ok(db, u, creator_id, min_tier)


def _tier_ok(db: Session, u: M.User, creator_id: str, min_tier: str | None) -> bool:
    from sqlalchemy import select
    from .routes_earn import E
    rows = db.execute(select(E.Membership.tier_id).where(E.Membership.member_id == u.id, E.Membership.creator_id == creator_id,
                                                         E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at > M.now_ms())).all()
    if not rows: return False
    if not min_tier: return True
    need = db.get(E.MembershipTier, min_tier)
    if not need or need.creator_id != creator_id: return False      # a deleted tier, or another creator's, never opens anything
    return any((t := db.get(E.MembershipTier, tid)) and (t.price or 0) >= (need.price or 0) for (tid,) in rows)


def ledger_kind(category: str) -> str:
    if category not in LEDGER_KINDS: raise ValueError(f"unknown money category {category}")
    return LEDGER_KINDS[category]


# ---------------- admin config (§4 watermark, §5 HD export, §6 free / emergency off) ----------------
DEFAULT = {"free": [], "off": []}
WATERMARK = {"enabled": True, "brand": True, "custom": False, "position": "bottom_right", "opacity": 0.6, "size": 0.12,
             # owner 16 Dec (watermark.py draws them): name = the admin's own words; person = the creator's @ID in front; design; the posting date or time;
             # a place (the admin's words, or the one the creator put on the post, only if the creator agrees); from/to = days it runs (India);
             # choice = each creator may switch their own mark off and pick its parts
             "name": "LoopVib", "person": True, "design": "pill", "date": "off", "place": "off", "placeText": "", "from": "", "to": "", "choice": False}
EXPORTS = {"hdPaid": True, "uhdPaid": True}
# Glow media downloads (media_rights.py). cleanFree: the no-watermark download is free for everyone the author lets save (no purchase).
# watermarkRequired: a standard download by someone else carries the watermark (False: it doesn't). The author always gets their own
# file clean. Hush media is never downloadable: there is no key for it.
DOWNLOADS = {"cleanFree": False, "watermarkRequired": True}
POSITIONS = ("top_left", "top_right", "bottom_left", "bottom_right", "center")


def validate(override: dict) -> str | None:
    e = override.get("entitlements")
    if e is not None:
        if not isinstance(e, dict) or set(e) - {"free", "off"}: return "entitlements has free and off"
        for k in ("free", "off"):
            v = e.get(k, [])
            if not isinstance(v, list) or any(x not in keys() for x in v): return f"entitlements.{k}: a list of {', '.join(keys())}"
    w = override.get("watermark")
    if w is not None:
        if not isinstance(w, dict) or set(w) - set(WATERMARK): return f"watermark has {', '.join(WATERMARK)}"
        for k in ("enabled", "brand", "custom", "person", "choice"):
            if k in w and not isinstance(w[k], bool): return f"watermark.{k} must be true/false"
        if "position" in w and w["position"] not in POSITIONS: return f"watermark.position: {', '.join(POSITIONS)}"
        for k, lo, hi in (("opacity", 0.1, 1.0), ("size", 0.04, 0.3)):
            if k in w and (not isinstance(w[k], (int, float)) or isinstance(w[k], bool) or not lo <= w[k] <= hi): return f"watermark.{k}: {lo}-{hi}"
        from .watermark import problem
        if err := problem(w): return err
    x = override.get("exports")
    if x is not None:
        if not isinstance(x, dict) or set(x) - set(EXPORTS) or any(not isinstance(v, bool) for v in x.values()): return "exports has hdPaid and uhdPaid (true/false)"
    d = override.get("downloads")
    if d is not None:
        if not isinstance(d, dict) or set(d) - set(DOWNLOADS) or any(not isinstance(v, bool) for v in d.values()): return "downloads has cleanFree and watermarkRequired (true/false)"
    return None


def watermark_for(db: Session, u: M.User, asked: str | None) -> dict:
    """What an export will carry; told to the person BEFORE the job is made (never removed silently).
    asked: brand | custom | none. 'none' needs the watermark_free entitlement; 'custom' needs the admin to allow custom watermarks."""
    from .config_resolver import resolve
    w = {**WATERMARK, **(resolve(db, u).get("watermark") or {})}
    from .watermark import closed
    if why := closed(w, u): return {"mark": "none", "why": why}
    if asked == "none":
        if has(db, u, "watermark_free"): return {"mark": "none", "why": "your plan includes no watermark"}
        raise PermissionError("Removing the watermark is part of a plan")
    if asked == "custom":
        if not w["custom"]: raise PermissionError("Custom watermarks are switched off")
        return {"mark": "custom", "position": w["position"], "opacity": w["opacity"], "size": w["size"]}
    return {"mark": "brand" if w["brand"] else "none", "position": w["position"], "opacity": w["opacity"], "size": w["size"]}


def export_allowed(db: Session, u: M.User, quality: str) -> str | None:
    """§5: HD (1080p) and above are paid when the admin says so; None = allowed, else the reason."""
    from .config_resolver import resolve
    x = {**EXPORTS, **(resolve(db, u).get("exports") or {})}
    if quality in ("2k", "4k") and x["uhdPaid"] and not has(db, u, "uhd_export"): return "2K and 4K exports are part of a plan"
    if quality == "1080p" and x["hdPaid"] and not (has(db, u, "hd_export") or has(db, u, "uhd_export")): return "HD exports are part of a plan"
    return None
