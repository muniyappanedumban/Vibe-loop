"""A push for every security event the person must hear about, from one table, after the change is committed.

Kind "security" is never held back by quiet hours, focus, the category switch or a retry (push.ALWAYS). The text is fixed: no
name, address, code or device. Events that already send their own push (new device, failed 2-step codes, sign-in approval) are not here."""
from sqlalchemy import event
from sqlalchemy.orm import Session
from . import models as M

NOT_YOU = "If this wasn't you, open Login & security now."
EVENTS = {  # SecurityEvent.kind -> (title, body)
    "2fa_off": ("Two-factor sign-in was turned off", NOT_YOU), "2fa_on": ("Two-factor sign-in was turned on", NOT_YOU),
    "2fa_reset_by_staff": ("Two-factor sign-in was reset by VibeLoop support", "If you didn't ask for this, contact support now."),
    "recovery_codes_new": ("New recovery codes were made", "Your old codes no longer work. " + NOT_YOU), "recovery_code_used": ("A recovery code was used to sign in", NOT_YOU),
    "email_change_started": ("Someone asked to change your sign-in email", NOT_YOU), "email_changed": ("Your sign-in email was changed", NOT_YOU),
    "password_changed": ("Your password was changed", NOT_YOU), "password_reset": ("Your password was reset", NOT_YOU), "password_reset_issued": ("A password reset code was made for your account", NOT_YOU),
    "refresh_token_reuse": ("We signed out a device to protect you", NOT_YOU), "deletion_scheduled": ("Your account is scheduled to be deleted", "Sign in to cancel. " + NOT_YOU),
    "data_exported": ("A copy of your data was downloaded", NOT_YOU), "account_recovered": ("Your account was recovered", NOT_YOU),
    "suspicious_sign_in": ("Someone signed in after several wrong passwords", NOT_YOU),
    "sessions_revoked_by_staff": ("VibeLoop signed you out everywhere", "Sign in again. If you need help, contact support."),
}


def text_for(kind: str, detail: str = ""):
    return EVENTS.get("sessions_revoked_by_staff" if kind == "sessions_revoked" and (detail or "").startswith("by staff") else kind)


@event.listens_for(Session, "pending_to_persistent")
def _track(session, obj):
    if isinstance(obj, M.SecurityEvent) and (t := text_for(obj.kind, obj.detail)): session.info.setdefault("vl_sec_push", []).append((obj.user_id, *t))


@event.listens_for(Session, "after_commit")
def _send(session):
    items = session.info.pop("vl_sec_push", None)
    if not items: return
    from . import push
    for uid, title, body in items:
        try: push.queue(uid, "security", title, body, {"route": "SecurityCenter"}, force=True)
        except Exception: push.log.warning("security push could not be queued")   # the change itself is already saved


@event.listens_for(Session, "after_rollback")
def _drop(session): session.info.pop("vl_sec_push", None)
