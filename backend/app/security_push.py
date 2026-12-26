"""A push for every security event the person must hear about, from one table, after the change is committed.

Kind "security" is never held back by quiet hours, focus, the category switch or a retry (push.ALWAYS). The text is fixed: no
name, address, code or device. Events that already send their own push (new device, failed 2-step codes, sign-in approval) are not here.

The same words go by e-mail to a confirmed address (features.securityMail, OFF): a phone that was taken away can't show a push. A new device is mailed from here too."""
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE as _BASE
from . import session_end  # noqa: F401  at import, never first inside a commit (see main.py)

NOT_YOU = "If this wasn't you, open Login & security now."
EVENTS = {  # SecurityEvent.kind -> (title, body)
    "2fa_off": ("Two-factor sign-in was turned off", NOT_YOU), "2fa_on": ("Two-factor sign-in was turned on", NOT_YOU),
    "two_step_pin_off": ("Your two-step PIN was turned off", NOT_YOU), "two_step_pin_on": ("A two-step PIN was turned on", NOT_YOU),      # like 2FA: how the account is protected changed
    "2fa_reset_by_staff": ("Two-factor sign-in was reset by LoopVib support", "If you didn't ask for this, contact support now."),
    "passkey_added": ("A passkey was added to your account", NOT_YOU), "passkey_removed": ("A passkey was removed from your account", NOT_YOU),
    "recovery_codes_new": ("New recovery codes were made", "Your old codes no longer work. " + NOT_YOU), "recovery_code_used": ("A recovery code was used to sign in", NOT_YOU),
    "email_change_started": ("Someone asked to change your sign-in email", NOT_YOU), "email_changed": ("Your sign-in email was changed", NOT_YOU),
    "phone_added": ("A phone number was added to your account", NOT_YOU), "phone_changed": ("Your sign-in phone number was changed", NOT_YOU),
    "own_email_confirmed": ("Your email was confirmed and other devices were signed out", NOT_YOU),
    "password_changed": ("Your password was changed", NOT_YOU), "password_reset": ("Your password was reset", NOT_YOU), "password_forgot_code": ("Someone asked to reset your password", NOT_YOU), "password_reset_issued": ("A password reset code was made for your account", NOT_YOU),
    "refresh_token_reuse": ("We signed out a device to protect you", NOT_YOU), "deletion_scheduled": ("Your account is scheduled to be deleted", "Sign in to cancel. " + NOT_YOU),
    "data_exported": ("A copy of your data was downloaded", NOT_YOU), "account_recovered": ("Your account was recovered", NOT_YOU),
    "suspicious_sign_in": ("Someone signed in after several wrong passwords", NOT_YOU),
    "device_trusted": ("A device is now trusted", "If this wasn't you, sign out your other devices in Settings → Security."),   # R114 trusted devices: a stolen sign-in marking itself trusted is told
    "device_untrusted": ("A device is no longer trusted", "If this wasn't you, sign out your other devices in Settings → Security."),
    "sessions_revoked_by_staff": ("LoopVib signed you out everywhere", "Sign in again. If you need help, contact support."),
    # trusted devices (CAT10K M027): a trusted device survives "sign out untrusted devices", so a change is told like 2-step on/off
}


NEW_DEVICE = ("New sign-in to your account", "Somebody signed in on a device you haven't used before. If this wasn't you, open Your devices now and sign it out.")
_BASE["features"].setdefault("securityMail", False)

def text_for(kind: str, detail: str = ""):
    return EVENTS.get("sessions_revoked_by_staff" if kind == "sessions_revoked" and (detail or "").startswith("by staff") else kind)


@event.listens_for(Session, "pending_to_persistent")
def _track(session, obj):
    if isinstance(obj, M.SecurityEvent) and obj.kind == "new_device":      # its push is start_session's
        from .session_end import after_commit
        after_commit(session, _hand_over_mail, session.get_bind(), obj.id, obj.user_id, *NEW_DEVICE)
    elif isinstance(obj, M.SecurityEvent) and (t := text_for(obj.kind, obj.detail)):
        from .session_end import after_commit
        after_commit(session, _hand_over, session.get_bind(), obj.id, obj.user_id, *t)


def _hand_over(*a):
    """To the push worker: inside after_commit the request still holds its connection, and a second one from a full pool would wait for it."""
    from . import push
    push._submit(_send, *a)


def _send(bind, eid, uid: str, title: str, body: str):
    """After the outermost commit. An event that a savepoint took back, or that went with its erased person, isn't there: nobody is told."""
    from . import push
    try:
        with Session(bind) as db: there = db.scalar(select(M.SecurityEvent.id).where(M.SecurityEvent.id == eid))
    except Exception: there = eid   # can't be looked up: better told than not
    if there is None: return
    push.queue(uid, "security", title, body, {"route": "SecurityCenter"}, force=True)
    _mail(bind, eid, uid, title, body)


def _hand_over_mail(*a):
    from . import push
    push._submit(_mail, *a)


def _mail(bind, eid, uid: str, title: str, body: str) -> bool:
    """The same alert by e-mail, only to an address its owner confirmed. Never more than a push may (push._security_slot: five an hour for one alert, then the next says how many were held).
    It can't stop anything: a mail that fails waits with the pushes that failed (deadletter, 1 minute to 12 hours) and is seen by staff; its letter holds no address."""
    import logging
    try:
        if _to(bind, eid, uid) is None: return False
        from .push import _security_slot
        held = _security_slot(f"mail:{uid}", title)
        if held is None: return False
        p = {"uid": uid, "eid": eid, "title": title, "body": body, "held": held}
        if (why := _post(bind, p)) in (None, "over"): return why is None
        from .deadletter import dead_letter
        with Session(bind) as db: dead_letter(db, "mail", f"{uid}:security", p, why); db.commit()
    except Exception as e: why = type(e).__name__
    logging.getLogger("vibeloop").warning("security mail not sent (%s)", why); return False


def _to(bind, eid, uid: str) -> tuple[dict, str, int] | None:
    """(mail server, address, when it happened), or None when no mail is due: switched off, no confirmed address, no mail server, or the event was taken back or erased with its person."""
    from .providers import smtp
    from .realtime import feature
    with Session(bind) as db:
        at, u = db.scalar(select(M.SecurityEvent.at).where(M.SecurityEvent.id == eid)), db.get(M.User, uid)
        if at is None or u is None or not u.email_verified or "@" not in (u.email or "") or not feature(db, u, "securityMail"): return None
        cfg = smtp.config(db); return (dict(cfg), u.email, at) if cfg else None


def _post(bind, p: dict) -> str | None:
    """None: the mail server took it. "over": nobody to tell any more. Else why it failed."""
    import datetime as dt
    from .providers import smtp
    if (due := _to(bind, p["eid"], p["uid"])) is None: return "over"
    cfg, to, at = due; when = dt.datetime.fromtimestamp(at / 1000, dt.timezone(dt.timedelta(minutes=330))).strftime("%d %b %Y, %H:%M")      # it may arrive hours later
    more = f"\n\n{p['held']} more like this since the last e-mail." if p.get("held") else ""
    try: r = smtp.send_note(cfg, to=to, subject=f"LoopVib: {p['title']}", body=f"{p['title']}.\nWhen: {when} (India time)\n\n{p['body']}{more}\n\nOpen the LoopVib app: Settings, Login & security. We never ask for your password or a code by e-mail.")
    except Exception as e: return type(e).__name__
    return None if r.get("ok") else str(r.get("message") or "refused").replace(to, "the address")


def retry_mail(p: dict) -> bool | str:
    """deadletter's handler for "mail": True sent, "over" not wanted any more, False try again later."""
    from .db import engine
    why = _post(engine, p); return "over" if why == "over" else why is None
