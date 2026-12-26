"""Settings health (R67): settings that are missing, contradict each other, or depend on something that isn't set up. Read-only, staff (config).
Every check repeats a rule the server already applies, so a row here is something people meet in the app. Only "set up" or "not set up" is said about a key, never a value.
Switch: features.settingsHealth (OFF). Key inventory: routes_keys.py. Payment traffic: GET /admin/money/health. Switches nothing reads: admin/src/deadSwitches.ts."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .perms import perm

BASE["features"].setdefault("settingsHealth", False)
router = APIRouter(tags=["settings-health"])
PAID = ("subscriptions", "store", "tips", "ads")


def _row(id: str, level: str, area: str, title: str, detail: str, where: str) -> dict:
    return {"id": id, "level": level, "area": area, "title": title, "detail": detail, "where": where}


def check(db: Session) -> list[dict]:
    from . import config_resolver as R, feature_registry as FR, first_release, sandbox
    from .providers import smtp
    from .routes_integrations import get_config
    from .routes_keys import all_keys
    from .routes_money import usable
    out: list[dict] = []
    cfg = R.resolve(db, None, narrow=False); asked = cfg["features"]
    eff, why = FR.apply(asked, {}, {}, None, {}, cfg.get("modules") or {})       # no rollouts, holds or modes: those are decisions, not mistakes
    on = lambda k: eff.get(k) is True                                            # noqa: E731
    # 1. on, but something it depends on is off (or its value can't be read)
    for k, reason in sorted(why.items()):
        kind, _, what = reason.partition(":")
        if kind in ("dependency", "parent") and asked.get(k) is True:
            out.append(_row(f"depends:{k}", "problem", "switches", f"{k} is on but can't work", f"It needs {what.replace(',', ', ')}, which is off.", "Switch Desk"))
        elif kind.startswith("unreadable"):
            out.append(_row(f"unreadable:{k}", "problem", "switches", f"{k} has a value the server can't read", "It counts as off until it is set again.", "Switch Desk"))
    # 2. a name in the saved settings that no feature has (a typing mistake, or a feature that was removed)
    known = FR._known() | set(FR.ALIASES)
    for layer, v in sorted(R.layers(db).items()):
        fs = (R._expand(v) or {}).get("features") if isinstance(v, dict) else None
        for k in sorted(set(fs or {}) - known) if isinstance(fs, dict) else []:
            out.append(_row(f"unknown:{layer}:{k}", "warning", "switches", f"{str(k)[:60]} is not a feature", f"It is saved in the {layer} settings and does nothing.", "Switch Desk"))
    # 3. money
    paid = [k for k in PAID if on(k)]
    if paid and not on("money"):
        out.append(_row("money:master", "problem", "money", "Paid features are on but Money is off", f"On: {', '.join(paid)}. Nobody can pay until Money is on.", "Money switches"))
    if on("money") and not on("payDirectUpi") and not sandbox.enabled() and not any(usable(db, p) for p in ("razorpay", "cashfree", "phonepe", "paytm", "payu")):
        out.append(_row("money:gateway", "problem", "money", "Money is on but no payment gateway can be used", "Razorpay and Cashfree are each without keys or switched off.", "Plugs"))
    if on("money") and on("subscriptions") and not any(any(isinstance(x, int) and x > 0 for x in (p.prices or {}).values()) for p in db.scalars(select(M.Plan).where(M.Plan.active == True))):  # noqa: E712
        out.append(_row("money:plans", "problem", "money", "Subscriptions are on but no active plan has a price", "There is nothing to buy.", "Backstage Pass"))
    if on("payouts") and on("money") and not sandbox.enabled() and not any(get_config(db, p) for p in ("razorpayx", "cashfreePayouts")):
        out.append(_row("money:payouts", "warning", "money", "Payouts are on but no payout provider is set up", "Creators can ask for a payout; it can't be sent from here.", "Plugs"))
    stored = (R._expand(R.layers(db).get("base") or {}).get("features") or {})
    if first_release.no_payments() and any(stored.get(k) is True for k in first_release.MONEY):
        out.append(_row("money:release", "warning", "money", "Money switches are on but this release has payments closed", "The server setting NO_PAYMENTS wins. Nobody can pay.", "Server settings"))
    # 4. keys a feature needs
    sms = get_config(db, "msg91"); sms_on = bool(sms and sms.get("enabled"))
    if not sms_on: out.append(_row("key:sms", "problem", "sign-in", "Phone codes can't be sent", "MSG91 is not set up or is switched off.", "Plugs"))
    if not sms_on and not smtp.config(db): out.append(_row("key:email", "problem", "sign-in", "Email codes can't be sent", "Neither an email server nor MSG91 is set up and switched on.", "Plugs"))
    if (cfg.get("screens") or {}).get("Live") is True and not get_config(db, "livekit"):
        out.append(_row("key:live", "problem", "calls", "Live is on but the media server is not set up", "Going live answers with an error.", "Plugs"))
    if on("groupCallRooms") and not get_config(db, "livekit"):
        out.append(_row("key:rooms", "warning", "calls", "Large group calls are on but the media server is not set up", "Group calls keep their small limit.", "Plugs"))
    if on("calls") and not get_config(db, "turn"):
        out.append(_row("key:turn", "warning", "calls", "Calls are on without a relay server (TURN)", "Calls fail on some mobile and office networks.", "Plugs"))
    if on("mapGoogle") and not get_config(db, "maps"):      # our own map needs no key
        out.append(_row("key:maps", "warning", "places", "Google Maps is on without a key", "It is not asked; VibeMap answers alone.", "Plugs"))
    # 5. half-finished keys and missing server secrets, as All Keys already finds them
    for x in all_keys(None, db)["items"]:
        if x["id"] == "msg91" and not sms_on: continue                           # said above
        if x["gaps"] and (x["configured"] or x.get("required")):
            out.append(_row(f"gap:{x['id']}", "problem" if x.get("required") else "warning", "keys", f"{x['title']} is not finished", " · ".join(x["gaps"]), "All Keys"))
    return sorted(out, key=lambda r: (r["level"] != "problem", r["area"], r["id"]))


@router.get("/admin/settings/health")
def settings_health(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, a, "settingsHealth"): raise HTTPException(404, "Not available")
    rows = check(db)
    return {"at": M.now_ms(), "problems": sum(r["level"] == "problem" for r in rows), "warnings": sum(r["level"] == "warning" for r in rows), "items": rows}
