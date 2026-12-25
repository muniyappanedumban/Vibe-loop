"""Owner 12 Dec (#18-23): the things only the owner can enter, as one live checklist. Read-only: it says set or not set and where to
enter it; it never returns a key, a number or an address, and it changes nothing. Keys are typed in Admin → Plugs (kept encrypted) or
live in the server environment, never in the repository.

  GET /admin/owner-setup → {items: [{key, title, done, where, outside, note}], done, total}"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter()
READ = perm("security.read")


def _plug(db: Session, name: str) -> dict:
    from .routes_integrations import public_view
    try: return public_view(db, name)
    except Exception: return {}

def _set(db: Session, path: str):
    from .user_app import setting
    try: return setting(db, path)
    except Exception: return None

def items(db: Session) -> list[dict]:
    from . import gst
    g = gst.settings(db); m = _plug(db, "msg91"); rz, cf = _plug(db, "razorpay"), _plug(db, "cashfree"); ai = _plug(db, "ai")
    gp = db.get(M.Page, "grievance-officer")
    try: cap = int(_set(db, "limits.smsPerDayTotal") or 0)
    except (TypeError, ValueError): cap = 0
    live = [n for n, p in (("Razorpay", rz), ("Cashfree", cf)) if p.get("configured") and p.get("mode") == "live"]
    test = [n for n, p in (("Razorpay", rz), ("Cashfree", cf)) if p.get("configured") and p.get("mode") != "live"]
    return [
        {"key": "paymentKeys", "title": "Payment gateway keys", "done": bool(live), "where": "Admin → Plugs → Razorpay or Cashfree",
         "outside": "The payment company gives you the live keys after it has checked your business papers.",
         "note": f"Live: {', '.join(live)}" if live else f"Test keys only: {', '.join(test)}. No live charge is possible." if test else "No gateway has keys. Payments stay off."},
        {"key": "gstin", "title": "GSTIN and seller details", "done": bool(g.get("gstin")) and bool(g.get("address")), "where": "Admin → GST & invoices",
         "outside": "Your GST registration certificate has the number, legal name and address.",
         "note": "Entered" if g.get("gstin") and g.get("address") else "GSTIN or address is empty. Tax invoices can't be made without them."},
        {"key": "grievance", "title": "Grievance officer page", "done": bool(gp and gp.published), "where": "Admin → Page Studio → grievance-officer",
         "outside": "Name, email and address of the grievance officer in India (IT Rules 2021).",
         "note": "Published" if gp and gp.published else "Draft, not published" if gp else "Not written yet"},
        {"key": "sms", "title": "Sign-in SMS (MSG91)", "done": bool((m.get("channels") or {}).get("sms")) and m.get("mode") == "live", "where": "Admin → Plugs → MSG91",
         "outside": "MSG91: auth key, sender ID, and the DLT template ID approved by the operator.",
         "note": "Live" if (m.get("channels") or {}).get("sms") and m.get("mode") == "live" else "Test mode or SMS template missing. Real SMS is not sent."},
        {"key": "smsCap", "title": "Daily SMS limit", "done": cap > 0, "where": "Admin → Cockpit → Sign-in SMS for the whole service per day",
         "outside": "", "note": f"{cap} a day" if cap > 0 else "No daily total is set."},
        {"key": "adminIps", "title": "Admin panel IP allow-list", "done": bool((_set(db, "security.adminIpAllow") or "").strip()), "where": "Admin → Cockpit → Admin console IP allow-list",
         "outside": "Your home and work public IP addresses. The owner account is never locked out.",
         "note": "Set" if (_set(db, "security.adminIpAllow") or "").strip() else "Empty: the admin panel opens from any address."},
        {"key": "ai", "title": "AI provider key", "done": bool(ai.get("configured")) and bool(ai.get("enabled")), "where": "Admin → Plugs → AI",
         "outside": "The provider's API key. The Hugging Face account for our own models is entered here once that part is built.",
         "note": "On" if ai.get("configured") and ai.get("enabled") else "Off or no key. AI features stay off."},
        {"key": "play", "title": "Play Console and store listing", "done": False, "where": "Outside the admin panel",
         "outside": "Google Play Console: developer account, app listing, data safety form, content rating. Publishing needs your go-ahead.",
         "note": "Checked by hand: the server can't see the Play Console."},
        {"key": "firebaseKey", "title": "Restrict the Firebase key", "done": False, "where": "Outside the admin panel",
         "outside": "Google Cloud console → APIs & Services → Credentials: limit the key to the app's package name and signing certificate, and to the APIs it uses.",
         "note": "Checked by hand: the server can't see the Google Cloud console."},
    ]


@router.get("/admin/owner-setup")
def owner_setup(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    it = items(db); auto = [x for x in it if x["where"] != "Outside the admin panel"]
    return {"items": it, "done": sum(1 for x in auto if x["done"]), "total": len(auto)}
