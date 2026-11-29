"""Shapes of the JSON kept in users.settings and users.social. One place, used twice:

  problem()  on write: a known key with the wrong type is refused (422). Unknown keys are stored as before.
  clean()    on read:  Clean is the column type, so EVERY read (ORM, select of the column, any module) gets a value of the right shape.
                       A wrong part is left out, so readers fall back to their own default and never fail on it.

Add a key here when code starts reading it. Validated routes (/me/hush-settings, /me/focus, …) keep their own stricter rules."""
import math
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

BAD = object()


class T:
    """ok(v): right type. clean(v): v made safe, or BAD to leave it out. None always means "not set"."""
    def __init__(self, ok): self._ok = ok
    def ok(self, v): return v is None or self._ok(v)
    def clean(self, v): return v if v is not None and self._ok(v) else BAD


class L(T):
    def __init__(self, item): self.item = item
    def ok(self, v): return v is None or (isinstance(v, list) and all(x is not None and self.item.ok(x) for x in v))
    def clean(self, v): return [c for x in v if (c := self.item.clean(x)) is not BAD] if isinstance(v, list) else BAD


class D(T):
    """Fixed fields; others are kept as they are. every= applies one type to all values instead."""
    def __init__(self, fields=None, every=None): self.fields, self.every = fields or {}, every
    def _t(self, k): return self.every or self.fields.get(k)
    def ok(self, v): return v is None or (isinstance(v, dict) and all((t := self._t(k)) is None or t.ok(x) for k, x in v.items()))
    def clean(self, v):
        if not isinstance(v, dict): return BAD
        out = {}
        for k, x in v.items():
            t = self._t(k); c = x if t is None else t.clean(x)
            if c is not BAD: out[k] = c
        return out


B = T(lambda v: isinstance(v, bool))
S = T(lambda v: isinstance(v, str) and "\x00" not in v)
N = T(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e15)
def I(lo, hi): return T(lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi)  # noqa: E743
IDS, HOUR, TZ = L(S), I(0, 23), I(-720, 840)
FLAGS = D(every=B)
ANY = D()

SETTINGS = {
    "hush": D({"typingVisible": B, "photoVisibility": S, "whoCanCall": S, "callDataSaver": B, "notif": FLAGS, "defaultFadeSec": I(0, 10**9),
               "bubbleTheme": S, "fontSize": S, "enterToSend": B, "autoDownload": FLAGS, "chatLock": B}),
    "quietHours": D({"on": B, "from": HOUR, "to": HOUR, "tzOffsetMin": TZ}),
    "push": FLAGS, "activity": FLAGS,
    "privacyRules": D({"hideOnlineFrom": IDS, "hideLastSeenFrom": IDS, "typingOffChats": IDS, "receiptsOffChats": IDS}),
    "notifRules": D({"priority": IDS, "mentionOnly": IDS, "sounds": D(every=D({"sound": S, "vibration": S})), "digest": D({"on": B, "everyMin": I(1, 100_000)})}),
    "focus": D({"active": S, "until": N, "stats": D(every=I(0, 10**9)), "modes": D(every=D({
        "mute": FLAGS, "allowContacts": IDS, "allowChats": IDS, "allowGroups": IDS, "name": S,
        "schedule": D({"on": B, "from": HOUR, "to": HOUR, "tzOffsetMin": TZ, "days": L(I(0, 6))})}))}),
    "storageTools": D({"warnBytes": N, "overrides": D(every=FLAGS)}),
    "personalization": D({"activity": B, "crossModule": B, "at": N, "resetAt": N}),
    "nominee": D({"name": S, "relationship": S, "contact": S, "at": N}),
    "safeSearch": B, "allowDuets": B, "recallClearedAt": N, "minPayout": N,
    # written by the server only
    "restrictedUntil": N, "suspendedAt": N, "deleteAt": N, "deleteRequestedAt": N, "deletedAt": N, "deletedBy": S, "guardianConsent": ANY,
    "totpLastStep": N, "totpPending": S,
}
SOCIAL = {
    "privacy": D({"privateAccount": B, "teenSpace": B, "hideLikes": B, "commentGuard": B, "msgRequests": B, "searchEngines": B, "guardWords": IDS}),
    "reactionPack": L(N), "lessons": IDS, "reminders": IDS, "profileMood": N, "interests": IDS, "vibe": S,
    "feedDial": D({"friends": N, "hype": N, "boosts": B}), "adPrefs": D({"personalized": B, "hidden": IDS}), "onboarding": D({"step": S, "doneAt": N}),
}
SHAPES = {"settings": D(SETTINGS), "social": D(SOCIAL)}


def problem(kind: str, d: dict) -> str | None:
    """The first known key with the wrong type. Never includes the value."""
    fields = SHAPES[kind].fields
    return next((k for k, v in d.items() if k in fields and not fields[k].ok(v)), None)


def clean(kind: str, v):
    if v is None: return None
    c = SHAPES[kind].clean(v)
    return {} if c is BAD else c


class Clean(TypeDecorator):
    impl, cache_ok, comparator_factory = JSON, True, JSON.Comparator
    def __init__(self, kind: str): super().__init__(); self.kind = kind
    def process_result_value(self, value, dialect): return clean(self.kind, value)


# Kept by their own validated, audited routes. The free-form writers leave them alone (dropped, not refused: older builds echo everything back).
OWN_ROUTE = {"settings": {"nominee", "personalization"}, "social": {"adPrefs"}}


def accept(kind: str, d: dict) -> dict:
    """What a free-form write may store. Raises 422 for a wrong type."""
    from fastapi import HTTPException
    d = {k: v for k, v in d.items() if k not in OWN_ROUTE[kind]}
    # Early app builds keep quiet hours as a plain yes/no in their local store; the server keeps {on, from, to}, changed in Hush settings.
    if kind == "settings" and isinstance(d.get("quietHours"), bool): d.pop("quietHours")
    if bad := problem(kind, d): raise HTTPException(422, f"{bad}: wrong type")
    return d
