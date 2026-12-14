"""A push for every security event the person must hear about, from one table, after the change is committed.

Kind "security" is never held back by quiet hours, focus, the category switch or a retry (push.ALWAYS). The text is fixed: no
name, address, code or device. Events that already send their own push (new device, failed 2-step codes, sign-in approval) are not here."""
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from . import models as M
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


def text_for(kind: str, detail: str = ""):
    return EVENTS.get("sessions_revoked_by_staff" if kind == "sessions_revoked" and (detail or "").startswith("by staff") else kind)


@event.listens_for(Session, "pending_to_persistent")
def _track(session, obj):
    if isinstance(obj, M.SecurityEvent) and (t := text_for(obj.kind, obj.detail)):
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
