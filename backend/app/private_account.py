"""Is this account private? ONE answer, for every place that shows something of a person to someone else.

Two switches promised "Only approved followers see your posts": Hush's (profile.social_private, which the server asks) and Glow's
(social.privacy.privateAccount, which nobody asked). Both count. A stored privateAccount counts until that person turns "private" off themselves,
which clears both; an app that only echoes its settings can make an account private, never public."""
from fastapi import HTTPException
from sqlalchemy import cast, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session
from . import models as M


def is_private(u: M.User | None) -> bool:
    """Read through the column types, so a value that can't be read counts as private (user_json)."""
    if not u: return False
    from .settings_registry import held      # VibeControl: an admin rule that holds on "Private account" wins over the stored choice
    if held(u, "profile.social_private", None) is True: return True      # a rule may only ADD privacy: never makes anyone (a teen least of all) public
    prof, soc = u.profile or {}, u.social or {}
    if not isinstance(prof, dict) or not isinstance(soc, dict): return True          # unreadable: private
    pv = soc.get("privacy") or {}
    if not isinstance(pv, dict): return True
    return bool(prof.get("social_private")) or pv.get("privateAccount") not in (None, False)   # anything but a plain "no" is private

def private_rows():
    """The same question for many people in SQL. What user_json can't read there counts as private, as above."""
    pv = cast(M.User.social, JSONB)["privacy"]; kind = func.jsonb_typeof
    return or_(cast(M.User.profile, JSONB).contains({"social_private": True}), cast(M.User.social, JSONB).contains({"privacy": {"privateAccount": True}}),
               kind(pv).not_in(("object", "null")), kind(pv["privateAccount"]).not_in(("boolean", "null")))

def private_ids(db: Session) -> set[str]: return set(db.scalars(select(M.User.id).where(private_rows())))

def fresh(db: Session, u: M.User, staff: bool = False) -> M.User:
    """First thing in a route that writes u.profile or u.social: those are one JSON each, written whole, so a save that read them before another one
    wrote would put the old values back ("private" off again, after a mood). From here on the row is this transaction's and read anew.
    What was changed on u before this call would be lost: call it first.
    The account was erased while this one waited: 401, as fresh_settings; no name, bio or birthday is written into what is left of it."""
    return _taken(db, u, {}, staff)

def _taken(db: Session, u: M.User | None, what: dict, staff: bool, whole: bool = False) -> M.User:
    """ONE way to take the row for a write: an account that was erased (or is gone) by the time the row is ours is refused, and nothing is written into what is left of it."""
    gone = lambda: HTTPException(409 if staff else 401, "This account has been deleted")
    if u is None: raise gone()
    try: db.refresh(u, with_for_update=True if whole else {"key_share": True}, **what)
    except InvalidRequestError: db.rollback(); raise gone()      # the row itself is gone
    if erased(u): db.rollback(); raise gone()
    return u

def fresh_settings(db: Session, u: M.User, staff: bool = False, whole: bool = False) -> M.User:
    """Before u.settings is read in order to be written: it is one JSON, written whole, and holds the deletion date, the restriction and every privacy choice. From here on the row is
    this transaction's and the settings are read anew, so a save that began earlier can't put any of them back. What was set on u before is kept (only the settings are read again).
    The account was erased while this one waited: 401, and nothing is written into what is left of it (staff: 409).
    whole: FOR UPDATE at once, when an erasure may follow (raising the lock later would be a circle with whoever points at the person and wants the row)."""
    if u is not None: db.flush()
    return _taken(db, u, {"attribute_names": ["settings"]}, staff, whole)

def erased(u: M.User) -> bool: return bool((u.settings or {}).get("deletedAt"))

def set_private(u: M.User, on: bool):
    """The person's own decision, in words that say so: the profile switch or a privacy preset."""
    u.profile = {**(u.profile or {}), "social_private": on}
    if not on and (pv := (u.social or {}).get("privacy")) and "privateAccount" in pv: u.social = {**u.social, "privacy": {k: v for k, v in pv.items() if k != "privateAccount"}}


# What today's app sends before it has heard from the server (useSocial.ts). It is nobody's choice.
DEMO = {"privateAccount": False, "teenSpace": False, "hideLikes": False, "commentGuard": True, "guardWords": ["spam", "fake followers"], "msgRequests": True}
DEMO_OTHER = {"reactionPack": [7, 42, 118, 203, 77, 311], "lessons": [], "profileMood": 118, "bio": "Comedy shorts about office chai life · testing everything in Loops first"}

def echoed(s: dict, stored: dict) -> dict:
    """PUT /social-prefs: what may be taken from this body. An app sends all its settings whatever was changed, so nothing in an echo may loosen anything."""
    s = dict(s); pv = s.get("privacy")
    if isinstance(pv, dict):
        demo = pv == DEMO   # never loaded: only what differs from the demo, or protects, was chosen by somebody
        pv = {k: v for k, v in pv.items() if not (k in ("privateAccount", "teenSpace") and v is not True)}   # only ever on from here
        if pv.get("guardWords") == DEMO["guardWords"] and stored.get("guardWords") is not None: pv.pop("guardWords")   # never instead of the person's own words
        if demo:
            pv = {k: pv[k] for k in ("commentGuard", "guardWords") if k in pv}
            s = {k: v for k, v in s.items() if not (k in DEMO_OTHER and v == DEMO_OTHER[k])}
        s["privacy"] = pv
    if s.get("bio") == DEMO_OTHER["bio"]: s.pop("bio")
    return s

def for_app(u: M.User) -> dict | None:
    """What /bootstrap answers. Complete: today's app replaces its whole block with this and reads guardWords without asking whether it is there."""
    pv = (u.social or {}).get("privacy")
    return {**DEMO, **pv, "privateAccount": is_private(u)} if pv else {**DEMO, "privateAccount": True} if is_private(u) else None

NEW_DAYS = 7      # B8 (HARDCODED_AUDIT_7DEC): the admin's privacy.guardNewDays (1-90, default 7)


def new_days(db: Session) -> int:
    from .user_app import setting
    try: return max(1, min(90, int(setting(db, "privacy.guardNewDays") or NEW_DAYS)))
    except (TypeError, ValueError): return NEW_DAYS

def holds(db: Session, author: M.User, by: M.User, text: str) -> bool:
    """Does this comment wait for the Drop's author? The one question for a new comment and for an edited one. Their own never waits: nobody could let it through."""
    if author.id == by.id: return False
    if guard_words_hit(author, text): return True      # the words the screen shows
    if db.get(M.Edge, (author.id, "restrict", by.id)) is not None or guarded(db, author, by): return True
    from . import ai_spam; return ai_spam.should_hold(db, author, text)      # R71: spam/scam (features.ai_spam OFF)

def guard_words_hit(author: M.User | None, text: str) -> bool:
    """The author's own guard words are in this text (the one hold the writer is told about: they can change their words)."""
    g = ((author.social if author else None) or {}).get("privacy") or {}
    return bool(g.get("commentGuard", True)) and any(w.lower() in (text or "").lower() for w in g.get("guardWords", DEMO["guardWords"]))

def writer_told(db: Session, author_id: str, uid: str, held: bool, text: str) -> bool:
    """What the writer sees as "held". L1045 Quiet Restrict and the spam model (ai_spam: "the writer isn't told") are silent; the author's
    other filters too. Only a hold for the author's guard words is shown, so the writer can change their words."""
    return held and author_id != uid and guard_words_hit(db.get(M.User, author_id), text)

def guarded(db: Session, author: M.User, by: M.User) -> bool:
    """Audit C4 (features.commentFilters OFF): the author asked to review comments of people who don't follow them, or of accounts younger than a week.
    Friends are never held. The same hold as for guard words: the author lets a comment through or not. Emojis are guard words."""
    from .realtime import feature
    from .social_more import keeps_away
    if keeps_away(db, author, by): return True      # a quiet time from strangers (features.calmTime)
    pv = (author.social or {}).get("privacy") or {}
    if not (pv.get("guardStrangers") is True or pv.get("guardNew") is True) or not feature(db, author, "commentFilters"): return False
    from .v2common import are_friends
    if are_friends(db, author.id, by.id): return False
    if pv.get("guardNew") is True and M.now_ms() - (by.created_at or 0) < new_days(db) * 86_400_000: return True
    return pv.get("guardStrangers") is True and db.get(M.Edge, (by.id, "follow", author.id)) is None
