"""All Keys (owner 27 Nov 2026; home of master spec §10 "Vibe Connect"): one read-only inventory of every key and secret
the platform depends on, grouped into sections, with where each one is controlled:
  admin   — Admin → Plugs (encrypted in the DB; edit via PUT /admin/integrations, audited)
  server  — server environment (.env from Secrets Manager); only "set / missing" is shown, never a value or length
  build   — build/store systems (EAS, Play Console, App Store Connect); tracked here so nothing is forgotten
Values are never returned: plugs show the same masked hint as Plugs (••••last4), server secrets only a set/missing flag.
"""
import os
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

# Owner 16 Dec 2026: no outside key is mandatory. What people get while a key is empty, in plain words for the All Keys page.
WITHOUT = {
    **dict.fromkeys(("razorpay", "cashfree", "payu", "phonepe", "paytm"), "Everything free works. Nobody can pay until one payment company is set."),
    **dict.fromkeys(("razorpayx", "cashfreePayouts"), "Earnings are still counted. Your team pays creators by bank transfer."),
    "msg91": "People sign in another way. Codes by SMS need this key.", "jioTrueConnect": "Nothing changes.", "smtp": "Email codes go through another sender, if one is set.", "expo": "Push works.",
    "maps": "VibeMap, place search and places work from our own open map data.", "turn": "Calls work on most networks. A few strict ones can't connect.", "scanner": "No outside scan runs. Reports go to your team.",
    "livekit": "One-to-one calls work. Glow Live and big group calls need your own LiveKit server or this key.", "googleSignIn": "People sign in another way.", "ai": "RAJI answers from its rules and our own free model.",
    "weather": "No weather is shown.", "foodOrders": "One Tap asks LoopVib shops, or opens the other app.", "cabs": "Opens the cab app.",
    **dict.fromkeys(("stays", "trains", "buses", "flights"), "Ways to go shows about how long it takes and opens the official site. No live seats or prices."),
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
SECTIONS = ["payments", "payouts", "messaging", "push", "maps", "travel", "calls", "safety", "ai", "storage", "server", "build"]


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
    order = {s: i for i, s in enumerate(SECTIONS)}
    items.sort(key=lambda x: (order.get(x["section"], 99), x["title"]))
    summary = {"total": len(items), "configured": sum(1 for x in items if x["configured"]), "missing": sum(1 for x in items if x["configured"] is False),
               "gaps": sum(len(x["gaps"]) for x in items)}
    return {"env": ENV, "sections": SECTIONS, "items": items, "summary": summary}
