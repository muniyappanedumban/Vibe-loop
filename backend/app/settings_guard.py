"""Who may change the money switches through the general settings, and nobody overwriting somebody else's save (vibeloop1, 3 Dec 2026).

An admin page sends back the whole settings layer it loaded. An old page so undid other people's changes, also turning money ON again, and staff with
only the "config" permission could switch money on. Every route that writes a layer, schedules a switch or lifts a stop asks here first.
  hold_settings(db)                     one save at a time: take it before reading what will be changed (kept until the commit)
  tag(value)                   short hash of a layer's content; a page sends back the one it loaded (?was=), "none" when there was no layer
  check(db, a, layer, before, after, was)   409 settings_changed · 403 money_switch | staff_security | protects_people · 401 step_up_required"""
import hashlib, json
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M


STAFF_SECURITY = ("staffMfaRequired", "stepUp", "adminIpAllow", "granularRoles", "staffSessionHours")      # turning one of these off would undo this guard: the owner only

# What protects people: anybody with the settings page may make it stricter; making it weaker needs the permission of those who answer for it (vibeloop5, 3 Dec 2026).
# off = turning it off is weaker · lower = a lower number is weaker · both = either way takes something from people
PROTECT = {**{f"safety.{k}": ("roles.manage", "off") for k in ("ageGate", "parentalConsent", "teenDefaults", "scanUploads", "hashBlocklist")}, "safety.minAge": ("roles.manage", "lower"),
           **{p: ("moderation.write", "off") for p in ("safety.appeals", "features.speakUp", "features.safeSearch", "features.hoodWatch", "features.safetyRules", "features.safetyWords")},
           "limits.walletAdminSingleMax": ("roles.manage", "both"),
           "safety.appealWindowDays": ("moderation.write", "lower"),
           **{f"features.{k}": ("security.write", "off") for k in ("e2ee", "sealed", "piiEncrypted")}, "features.sealedOnly": ("security.write", "both"),
           "security.twoFactor": ("roles.manage", "off"), "features.staff_scopes": ("roles.manage", "off"), **{f"features.{k}": ("roles.manage", "off") for k in ("outbox", "push")},      # off breaks messaging / notifications for everyone (vibeloop1): owner only      # sign-in without the second step, for the owner too; what limits staff
           **{f"security.{k}": ("security.write", "off") for k in ("atoDetection", "newDeviceAlerts", "signupBotCheck")},
           **{f"privacy.{k}": ("privacy.write", "off") for k in ("selfDelete", "selfExport", "nominee")}, "privacy.deletionGraceDays": ("privacy.write", "both")}

def money_switches() -> set:
    from .feature_registry import META
    from .routes_money import FLAGS
    return {*FLAGS, *(k for k, m in META.items() if m[0] == "money")}

def hold_settings(db: Session) -> None:
    from .kvutil import kv_lock
    kv_lock(db, "config_lock", "layers"); db.flush(); db.expire_all()      # what was read before the wait may be old by now

def tag(value) -> str: return "none" if value is None else hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:16]

def refuse(switches: list[str], code: str = "money_switch", who: str = "Only finance staff can change: {}. Use Money settings.") -> None:
    raise HTTPException(403, {"code": code, "switches": switches, "message": who.format(", ".join(switches)) + " Nothing was saved."})

def _finance(db: Session, a: M.User, switches: list[str]) -> None:
    """What Money settings asks for: the finance permission, then proof of identity (the owner too). perm() leaves the request on the session."""
    from .perms import money_step_up, user_perms
    if a.role != "owner" and "finance.write" not in user_perms(db, a): refuse(switches)
    from .makerchecker import _executing
    if _executing.get(): return      # an approved change: the person who approved it has just shown who they are
    req = db.info.get("staff_request")
    if req is None: refuse(switches)
    money_step_up(db, a, req)

# Keys of outside services, by the permission of those who answer for them. With a payment key one could call an order paid or move payouts; with the
# senders of codes or the sign-in one could get into other people's accounts; the others see people's calls and uploads (vibeloop5, 3 Dec 2026).
PLUGS = {**dict.fromkeys(("razorpay", "cashfree", "phonepe", "paytm", "payu", "razorpayx", "cashfreePayouts", "googlePlay"), "finance.write"),
         **dict.fromkeys(("smtp", "msg91", "jioTrueConnect", "googleSignIn", "scanner", "livekit", "turn"), "security.write"),
         **dict.fromkeys(("foodOrders", "cabs"), "security.write")}   # owner 4 Dec: the food and ride partners get people's orders

def plug_key(db: Session, a: M.User, name: str) -> None:
    from .perms import money_step_up, user_perms
    if not (need := PLUGS.get(name)): return
    if a.role != "owner" and need not in user_perms(db, a): refuse([name], "protected_key", "{} can't be changed with your permissions (" + need + ").")
    if (req := db.info.get("staff_request")) is None: refuse([name], "protected_key", "{} can't be changed here.")
    money_step_up(db, a, req)

def need(db: Session, a: M.User, perm: str, what: str) -> None:
    from .perms import user_perms
    if a.role != "owner" and perm not in user_perms(db, a): raise HTTPException(403, f"{what} needs the permission {perm}")

def money_key(db: Session, a: M.User, key: str) -> None:
    """A route about ONE feature that could let a money switch come on (a schedule, a lifted hold or mode, a rollout)."""
    if key.split(".")[-1] in money_switches(): _finance(db, a, [key])

def _weaker(db: Session, a: M.User, paths: list[str]) -> None:
    from .perms import user_perms
    if a.role == "owner": return
    mine = user_perms(db, a)
    if no := [p for p in paths if PROTECT[p][0] not in mine]:
        refuse([p.split(".")[-1] for p in no], "protects_people", "{} can't be made weaker with your permissions (" + ", ".join(sorted({"the owner only" if PROTECT[p][0] == "roles.manage" else PROTECT[p][0] for p in no})) + ").")

def protect_key(db: Session, a: M.User, key: str) -> None:
    """A route about ONE feature that could stop or limit what protects people (a schedule, a hold, a mode, a rollout)."""
    if (p := "features." + key.split(".")[-1]) in PROTECT: _weaker(db, a, [p])

def _weakened(db: Session, before, after, base: bool) -> list[str]:
    from .config_resolver import BASE, layers
    under = {} if base else layers(db).get("base") or {}; out = []
    say = lambda layer, top, k: ((layer.get(top) if isinstance(layer, dict) else None) or {}).get(k)  # noqa: E731
    for path, (_, kind) in PROTECT.items():
        top, k = path.split("."); b, c = say(before, top, k), say(after, top, k)
        if b == c: continue
        below = say(under, top, k); below = (BASE.get(top) or {}).get(k) if below is None else below      # what counts when this layer says nothing
        was, now = below if b is None else b, below if c is None else c
        if kind == "both": weak = was != now or (not base and c is not None)
        elif kind == "off": weak = (was is True and now is not True) or (not base and c is not None and c is not True)      # an OFF put in one country's layer waits there until the base is ON
        else: weak = (was or 0) > (now or 0) or (not base and b is None and (now or 0) <= (was or 0))
        if weak: out.append(path)
    return out

def _part(layer, top: str, base: bool) -> dict:
    """One part of a layer. In the base layer, what is left out means its default; in any other layer it means "as the layer below"."""
    from .config_resolver import BASE
    d = layer.get(top) if isinstance(layer, dict) else None
    return {**(BASE.get(top) or {} if base else {}), **(d if isinstance(d, dict) else {})}

def _changed(before, after, top: str, base: bool) -> set:
    b, c = _part(before, top, base), _part(after, top, base)
    return {k for k in {*b, *c} if b.get(k, "unset") != c.get(k, "unset")}

def check(db: Session, a: M.User, key: str, before, after, was: str | None = None) -> None:
    if was is not None and was != tag(before):
        from .config_resolver import version
        raise HTTPException(409, {"code": "settings_changed", "tag": tag(before), "version": version(db), "message": "Somebody changed these settings after you opened them. Nothing was saved: load them again."})
    base = key == "base"
    fees = _changed(before, after, "fees", base)
    if "platformFee" in fees: refuse(["platformFee"], "money_switch", "The platform fee ({}) is changed in Money settings, where a second person approves it.")
    if fees: _finance(db, a, sorted(fees))      # the other fee switches (companyReviewFee) have no page of their own: like any money switch
    if (sec := _changed(before, after, "security", base) & set(STAFF_SECURITY)) and a.role != "owner": refuse(sorted(sec), "staff_security", "Only the owner can change: {}.")
    # These two are read from Money settings only: changed here they would show ON and do nothing, and no second person would have seen them (vibeloop4, 14 Dec)
    if own := {k for k in _changed(before, after, "features", base) if k in ("platformFees", "adAutoTopup")}: refuse(sorted(own), "money_switch", "{} is changed in Money settings, where a second person approves it.")
    if money := {k for k in _changed(before, after, "features", base) if k.split(".")[-1] in money_switches()}: _finance(db, a, sorted(money))
    if "free" in _changed(before, after, "entitlements", base): _finance(db, a, ["entitlements.free"])      # what is paid and what is free; "off" stays open to everybody with this page: it is the emergency stop
    if weak := _weakened(db, before, after, base): _weaker(db, a, weak)
    if key.startswith("plan:"): no_paywall(before, after)


def _get(layer, path: str):
    """A dotted path inside a layer, any depth (vibeloop4 LOW 2); None when any part is missing."""
    for part in path.split("."):
        layer = layer.get(part) if isinstance(layer, dict) else None
    return layer


def _taken(layer) -> list[str]:
    """What a plan layer would take away that must stay: an essential or protected feature switched off, or any protected setting."""
    from .feature_center import essential
    feats = (layer.get("features") if isinstance(layer, dict) else None) or {}
    out = [k for k, v in feats.items() if v is not True and (essential(k) or f"features.{k}" in PROTECT)]
    return sorted(out + [p for p in PROTECT if not p.startswith("features.") and _get(layer, p) is not None])


def no_paywall(before, after) -> None:
    """L1469: privacy, safety and account recovery are never behind a plan. A plan layer (plan:<id>) may not switch OFF a feature that is
    essential (feature_center.essential: no rule may take it) or protected (PROTECT), nor set any protected setting; for everybody, the
    owner too, also for a change approved earlier (vibeloop4 FIX 1). A save that still holds an old one is refused too, so it gets cleaned
    up (LOW 1); and the resolver ignores them anyway (strip_paywall). Turning such a thing ON for one plan only adds and is allowed."""
    if bad := _taken(after): refuse(bad, "no_paywall", "Privacy, safety and account recovery are never behind a plan: {} can't be changed in a plan layer.")


def strip_paywall(layer: dict) -> dict:
    """For the resolver: a plan layer without what it may not take (see no_paywall). Nothing old or approved can ever paywall them."""
    bad = _taken(layer)
    if not bad: return layer
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in layer.items()}
    for k in bad:
        parts = k.split(".") if "." in k else ["features", k]
        node = out
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict): node = None; break
            node[part] = dict(node[part]); node = node[part]
        if node is not None: node.pop(parts[-1], None)
    return out
