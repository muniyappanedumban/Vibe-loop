"""All Keys (owner 27 Nov 2026; home of master spec §10 "Vibe Connect"): one read-only inventory of every key and secret
the platform depends on, grouped into sections, with where each one is controlled:
  admin   — Admin → Plugs (encrypted in the DB; edit via PUT /admin/integrations, audited)
  server  — server environment (.env from Secrets Manager); only "set / missing" is shown, never a value or length
  build   — build/store systems (EAS, Play Console, App Store Connect); tracked here so nothing is forgotten
Values are never returned: plugs show the same masked hint as Plugs (••••last4), server secrets only a set/missing flag.
"""
import datetime as dt, os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import STAFF_ROLES, perm
from .security import audit

# Owner 16 Dec 2026: no outside key is mandatory. What people get while a key is empty, in plain words for the All Keys page.
WITHOUT = {
    **dict.fromkeys(("razorpay", "cashfree", "payu", "phonepe", "paytm"), "Everything free works. Nobody can pay until one payment company is set."),
    **dict.fromkeys(("razorpayx", "cashfreePayouts"), "Earnings are still counted. Your team pays creators by bank transfer."),
    "msg91": "People sign in another way. Codes by SMS need this key.", "jioTrueConnect": "Nothing changes.", "smtp": "Email codes go through another sender, if one is set.", "expo": "Push works.",
    "maps": "VibeMap, place search and places work from our own open map data.", "turn": "Calls work on most networks. A few strict ones can't connect.", "scanner": "No outside scan runs. Reports go to your team.",
    "livekit": "One-to-one calls work. Glow Live and big group calls need your own LiveKit server or this key.", "googleSignIn": "People sign in another way.", "ai": "RAJI answers from its rules and our own free model.",
    "weather": "No weather is shown.", "foodOrders": "One Tap asks LoopVib shops, or opens the other app.", "cabs": "Opens the cab app.",
    **dict.fromkeys(("stays", "trains", "buses", "flights"), "People see stations, stops, airports and lines on the map, and about how long a trip takes. No live times and no booking."),
    "travelBooking": "Booking stays closed; people see how to book on the official sites.",
    **dict.fromkeys(("googleAnalytics", "googleAds", "metaAds"), "Nothing changes. LoopVib counts its own ads and visits itself."),
}

router = APIRouter()

# plug name → (section, title, what breaks without it)
PLUGS = {
    "razorpay": ("payments", "Razorpay (checkout)", "Paid plans, boosts and store checkout"),
    "cashfree": ("payments", "Cashfree (checkout)", "Alternative checkout"),
    "payu": ("payments", "PayU (checkout)", "Used only when chosen in Connect; the payer needs an email"),
    "phonepe": ("payments", "PhonePe (checkout)", "Used only when chosen in Connect"),
    "paytm": ("payments", "Paytm (checkout)", "Used only when chosen in Connect"),
    "razorpayx": ("payouts", "RazorpayX (creator payouts)", "Sending creator payouts"),
    "cashfreePayouts": ("payouts", "Cashfree Payouts", "Alternative payout rail"),
    "msg91": ("messaging", "MSG91 (SMS + email codes)", "Phone sign-in and email codes"),
    "jioTrueConnect": ("messaging", "Jio TrueConnect", "Stored only — not called yet"),
    "smtp": ("messaging", "SMTP (email codes)", "Email codes through your own mail server"),
    "expo": ("push", "Expo push access token", "Optional: push works without it"),
    "maps": ("maps", "Maps (Google / Mapbox)", "Location search and maps"),
    "turn": ("calls", "TURN relay", "Calls behind strict networks"),
    "scanner": ("safety", "Content scanner webhook", "Automatic upload scanning (CSAM provider still to choose)"),
    "livekit": ("calls", "LiveKit (Glow Live, group calls)", "Live video and big group calls"),
    "googleSignIn": ("messaging", "Sign in with Google", "Optional way to sign in"),
    "ai": ("ai", "AI provider", "Assistant / chatbot features"),
}
PLUGS |= {"googleAnalytics": ("ads", "Google Analytics", "Only the key check so far; nothing about people is sent"), "googleAds": ("ads", "Google Ads", "Only the key check so far; nothing about people is sent"),
          "metaAds": ("ads", "Meta ads (Facebook and Instagram)", "Only the key check so far; nothing about people is sent")}
from .routes_integrations import PARTNERS
PLUGS |= {k: ("travel", f"{t} (travel partner)", "Stored only — not called yet") for k, t in PARTNERS.items()}
SERVER = [  # (env, section, title, required in prod)
    ("JWT_SECRET", "server", "Sign-in token secret", True), ("OTP_SECRET", "server", "Code hashing secret", True),
    ("APPROVAL_SECRET", "server", "Approval signing secret", True), ("MASTER_KEY", "server", "Plug encryption master key", True),
    ("METRICS_TOKEN", "server", "Metrics scrape token", False), ("SENTRY_DSN", "server", "Error reporting (Sentry)", False),
    ("S3_BUCKET", "storage", "Media bucket", False), ("TURN_SECRET", "calls", "TURN shared secret (coturn)", False),
]
BUILD = [  # (id, section, title, note)
    ("android-keystore", "build", "Android release keystore", "Kept by EAS / Play App Signing — not on this server"),
    ("apple-api-key", "build", "App Store Connect API key (.p8)", "iOS release (#42) — needs the Apple Developer account"),
    ("eas-token", "build", "Expo / EAS access token", "CI builds; kept in the build system"),
]
SECTIONS = ["payments", "payouts", "messaging", "push", "maps", "travel", "calls", "safety", "ai", "ads", "storage", "server", "build"]


def _gaps(name: str, view: dict) -> list[str]:
    """Known half-configured states the owner should see."""
    g = []
    if name == "msg91":
        ch = view.get("channels") or {}
        if not ch.get("sms"): g.append("SMS template ID missing — phone codes can't be sent")
        if not ch.get("email"): g.append("Email template / sender missing")
    if name in ("razorpay", "cashfree", "phonepe", "paytm", "payu", "razorpayx", "cashfreePayouts") and view.get("configured") and view.get("mode") == "test":
        g.append("Test mode — live keys not entered")
    return g


# ---- the last day of a key and who looks after it: typed by staff, kept apart from the key itself (two rows: the person's goes when they do)
DAY, WHO, SOON = "keylastday", "keyperson", 30

def _staff(u: M.User | None) -> bool: return bool(u and (u.role in STAFF_ROLES or u.role == "owner") and not u.suspended and not (u.settings or {}).get("deletedAt"))

def _ids() -> set[str]:
    from .routes_integrations import SPEC
    return {*SPEC, *(x[0] for x in SERVER), *(x[0] for x in BUILD)}

def _care(db: Session, items: list[dict]) -> None:
    from sqlalchemy import select
    rows = {(r.ns, r.key): r.value for r in db.scalars(select(M.KV).where(M.KV.ns.in_((DAY, WHO))))}; today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
    people = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({v["by"] for (n, _), v in rows.items() if n == WHO})))}
    for x in items:
        day = (rows.get((DAY, x["id"])) or {}).get("day"); w = rows.get((WHO, x["id"])); u = people.get(w["by"]) if w else None
        x["lastDay"] = day; x["person"] = {"handle": u.handle, "name": u.name} if _staff(u) else None
        if w and not x["person"]: x["gaps"].append("The person who looked after it no longer works here")
        if day and (n := (dt.date.fromisoformat(day) - today).days) <= SOON: x["gaps"].append("Its last day has passed" if n < 0 else "Ends today" if n == 0 else f"Ends in {n} day{'' if n == 1 else 's'}")

class CareIn(BaseModel): lastDay: dt.date | None = None; person: str | None = Field(None, max_length=60); reason: str = Field(min_length=3, max_length=200)

@router.put("/admin/keys/{kid}/care")
def care(kid: str, b: CareIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Empty takes it away. Only a note: a key doesn't stop on that day."""
    from sqlalchemy import select
    if kid not in _ids(): raise HTTPException(404, "No such key")
    h = (b.person or "").strip().lstrip("@"); u = db.scalar(select(M.User).where(M.User.handle.in_((h, "@" + h)))) if h else None
    if h and not _staff(u): raise HTTPException(400, "That isn't the handle of one of your staff")
    for ns, v in ((DAY, {"day": b.lastDay.isoformat()} if b.lastDay else None), (WHO, {"by": u.id} if u else None)):
        r = db.get(M.KV, (ns, kid))
        if v: db.merge(M.KV(ns=ns, key=kid, value=v))
        elif r: db.delete(r)
    audit(db, a.id, "keys.care", f"{kid}: last day {b.lastDay or 'none'}, looked after by {u.handle if u else 'nobody'} ({b.reason})"[:300]); db.commit(); return {"ok": True}


@router.get("/admin/keys")
def all_keys(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .routes_integrations import SPEC, public_view
    from .config import ENV
    items = []
    for name in SPEC:
        sec, title, need = PLUGS.get(name, ("other", name, ""))
        v = public_view(db, name); _, secret, _ = SPEC[name]
        items.append({"id": name, "section": sec, "title": title, "controlledIn": "admin", "editable": True, "configured": bool(v.get("configured")),
                      "enabled": v.get("enabled"), "mode": v.get("mode"), "updatedAt": v.get("updatedAt"), "usedFor": need, "optional": True, "without": WITHOUT.get(name, ""),
                      "secrets": {k: v.get(k) for k in secret}, "gaps": _gaps(name, v)})
    for env, sec, title, req in SERVER:
        have = bool(os.environ.get(env, "").strip())
        items.append({"id": env, "section": sec, "title": title, "controlledIn": "server", "editable": False, "configured": have,
                      "required": req and ENV == "prod", "gaps": [] if have or not (req and ENV == "prod") else ["Missing — the API refuses to start in prod"]})
    for kid, sec, title, note in BUILD:
        items.append({"id": kid, "section": sec, "title": title, "controlledIn": "build", "editable": False, "configured": None, "usedFor": note, "gaps": []})
    _care(db, items); order = {s: i for i, s in enumerate(SECTIONS)}
    items.sort(key=lambda x: (order.get(x["section"], 99), x["title"]))
    summary = {"total": len(items), "configured": sum(1 for x in items if x["configured"]), "missing": sum(1 for x in items if x["configured"] is False),
               "gaps": sum(len(x["gaps"]) for x in items)}
    return {"env": ENV, "sections": SECTIONS, "items": items, "summary": summary}
