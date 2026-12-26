"""Shapes of the JSON kept in users.settings and users.social. One place, used twice:

  problem()  on write: a known key with the wrong type is refused (422). Unknown keys are stored as before.
  clean()    on read:  Clean is the column type, so EVERY read (ORM, select of the column, any module) gets a value of the right shape.

A value of the wrong shape never reaches a reader:
  * ordinary values are left out, so the reader's own default applies; valid parts beside them stay
  * values that PROTECT someone (who sees a photo, who may call, hide lists, private account, consents) read as the private choice
  * restrictions (restrictedUntil, suspendedAt, delete*, totpLastStep, …) read as "in force", and what was stored is written back unchanged

Add a key here when code starts reading or writing it, and say who may write it (CLIENT, OWN_ROUTE or SERVER).
tests/test_user_json.py fails for a key that is in none of them."""
import math
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

BAD = object()
FAR = 10 ** 14   # a time far in the future, in ms: an unreadable limit has not run out


class HideAll(list):
    """A hide list that could not be read: hides from everyone. Stored as ["*"], so it stays closed until the person sets it again."""
    def __init__(self, *_): super().__init__(["*"])
    def __contains__(self, x): return True
    def __deepcopy__(self, memo): return HideAll()


class KeptInt(int): raw = None
class KeptStr(str): raw = None
class KeptDict(dict): raw = None


def kept(v, raw):
    k = {int: KeptInt, str: KeptStr, dict: KeptDict}[type(v)](v); k.raw = raw; return k


class T:
    """ok(v): right type. clean(v): v made safe, or BAD to leave it out. None always means "not set"."""
    def __init__(self, ok): self._ok = ok
    def ok(self, v): return v is None or self._ok(v)
    def clean(self, v): return v if v is not None and self._ok(v) else BAD


class L(T):
    """A list. Items of the wrong type are left out; the others stay."""
    def __init__(self, item): super().__init__(None); self.item = item
    def ok(self, v): return v is None or (isinstance(v, list) and all(x is not None and self.item.ok(x) for x in v))
    def clean(self, v): return [c for x in v if (c := self.item.clean(x)) is not BAD] if isinstance(v, list) else BAD


class Hide(L):
    def clean(self, v): return HideAll() if not isinstance(v, list) or "*" in v else super().clean(v)


class D(T):
    """Fixed fields; others are kept as they are. every= gives unlisted fields one type. closed= field -> what it reads as when it is
    present but wrong; when the whole object is wrong, all of them apply."""
    def __init__(self, fields=None, every=None, closed=None): super().__init__(None); self.fields, self.every, self.closed = fields or {}, every, closed or {}
    def _t(self, k): return self.fields.get(k, self.every)
    def ok(self, v): return v is None or (isinstance(v, dict) and all((t := self._t(k)) is None or t.ok(x) for k, x in v.items()))
    def fallback(self):
        out = {k: self.closed[k]() if callable(self.closed[k]) else self.closed[k] for k in self.closed}
        for k, t in self.fields.items():
            if k not in out and isinstance(t, D) and (f := t.fallback()) is not BAD: out[k] = f
        return out or BAD
    def clean(self, v):
        if not isinstance(v, dict): return self.fallback()
        out = {}
        for k, x in v.items():
            if x is None: 
                if self._t(k) is None: out[k] = x
                continue
            t = self._t(k); c = x if t is None else t.clean(x)
            if c is BAD and k in self.closed: c = self.closed[k]() if callable(self.closed[k]) else self.closed[k]
            if c is not BAD: out[k] = c
        return out


B = T(lambda v: isinstance(v, bool))
S = T(lambda v: isinstance(v, str) and "\x00" not in v)
N = T(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e15)
def I(lo, hi): return T(lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi)  # noqa: E743
def E(*vals): return T(lambda v: isinstance(v, str) and v in vals)
IDS, HIDE, HOUR, TZ = L(S), Hide(S), I(0, 23), I(-720, 840)
def F(*names, **kw): return D({n: B for n in names}, **kw)   # on/off switches; a sub-key this code does not know yet is kept as it is
ANY = D()
WHO = E("everyone", "friends", "nobody")

SETTINGS = {
    "lift": D({"off": L(S)}),     # the kinds of lift this person switched off (lift.py)
    "loopPassport": D({"design": E("classic", "card", "bold"), "who": D({p: E("everyone", "friends", "me") for p in ("profile", "store", "rides")}), "money": B, "trips": B}),     # how the Passport looks and who sees each page (loop_passport.py)
    "shop": D({"off": L(S)}),     # the shop's parts this person switched off (shop_me.py)
    "travel": D({"off": L(S)}),   # R154: places and travel switches the person turned off
    "watermark": D({"on": B, "person": B, "date": B, "place": B, "design": S}),      # my own choices about the mark on my posts (watermark.py)
    "notifyLook": D({"source": B, "actions": B, "group": B, "badge": B, "privacy": S, "kindsOff": L(S)}),   # my notification look: parts I turned on, lock-screen privacy, kinds I switched off
    "placesForYou": D({"on": B, "clearedAt": N, "recent": L(D({"id": S, "name": S, "what": S, "where": S, "lat": N, "lng": N}))}),   # places picked for me: a yes or no, when it was cleared, the last five opened
    "hush": D({"mood": D({"post": B, "audience": E("friends", "close", "public", "selected"), "hours": I(0, 72), "glow": B, "city": B, "seen": B, "react": WHO, "reply": WHO},
                         closed={"audience": "close", "glow": False, "city": False, "seen": False, "react": "nobody", "reply": "nobody"}),
               "photoVisibility": WHO, "photoHideFrom": HIDE, "whoCanCall": WHO, "whoCanAdd": E("everyone", "friends", "ask", "nobody"), "silenceUnknown": B, "typingVisible": B, "privateReactions": B, "allowUrgent": E("nobody", "friends"), "callDataSaver": B, "callChat": B, "callEmoji": B, "callSayName": B, "callEffects": B, "callSummaryShare": B, "hideCallAddress": B, "callParts": F("callRinging", "callQuickReply", "callWaiting", "callMini", "callAddPeople", "callNoAnswer"), "notif": F("messages", "groups", "calls", "moods", "previews", "senders", closed={"previews": False, "senders": False}), "defaultFadeSec": I(0, 10**9),
               "bubbleTheme": S, "fontSize": S, "enterToSend": B, "blinkUnseen": B, "autoDownload": F("wifi", "cellular"), "chatLock": B, "doubleTap": B, "pullReply": B, "marks": E("ticks", "rings", "face", "words", "loop"), "blockScreenshots": B},
              closed={"photoVisibility": "friends", "whoCanCall": "friends", "whoCanAdd": "ask", "typingVisible": False, "blinkUnseen": True, "privateReactions": True, "allowUrgent": "nobody", "hideCallAddress": True}),
    "quietHours": D({"on": B, "from": HOUR, "to": HOUR, "tzOffsetMin": TZ, "weekend": D({"on": B, "from": HOUR, "to": HOUR}), "days": D(every=D({"off": B, "from": HOUR, "to": HOUR}))}),
    "push": D({**{n: B for n in ("messages", "calls", "social", "money", "location", "account", "sound")}, "budgetPerHour": I(1, 1000)}), "pushPausedUntil": N, "aiEnabled": B, "digest": ANY, "postDefaults": D({"likesOff": B, "commentsOff": B}), "privateChats": ANY, "gamesOff": L(S), "discovery": D({"useLocation": B, "state": S, "langs": L(S)}),   # CAT10K M028: hashes, audit, unlock (private_chats)
 "chatLists": L(D({"id": S, "name": S})), "starLabels": D(every=S), "activity": D(every=B),   # activity: kind -> on/off
    "privacyRules": D({k: HIDE for k in ("hideOnlineFrom", "hideLastSeenFrom", "typingOffChats", "receiptsOffChats")},
                      closed={k: HideAll for k in ("hideOnlineFrom", "hideLastSeenFrom", "typingOffChats", "receiptsOffChats")}),
    "notifRules": D({"priority": IDS, "mentionOnly": IDS, "sounds": D(every=D({"sound": S, "vibration": S})), "digest": D({"on": B, "everyMin": I(1, 100_000), "atCount": I(0, 50)})}),
    "focus": D({"active": S, "until": N, "stats": D(every=I(0, 10**9)), "modes": D(every=D({
        "mute": F("hush", "glow"), "allowContacts": IDS, "allowChats": IDS, "allowGroups": IDS, "name": S,
        "schedule": D({"on": B, "from": HOUR, "to": HOUR, "tzOffsetMin": I(-10**6, 10**6), "days": L(I(0, 6))})}))}),
    "storageTools": D({"warnBytes": N, "overrides": D(every=F("photos", "videos"))}),
    "personalization": D({"activity": B, "crossModule": B, "at": N, "resetAt": N}, closed={"activity": False, "crossModule": False}),
    "myAlgo": D({"on": B, "more": IDS, "less": IDS, "at": N}, closed={"on": False}),   # /me/algorithm (my_algorithm.py): unreadable = not used
    "blinkStrangers": B, "profileNotes": D({"show": B}), "search": D({"historyPaused": B, "personalized": B}, closed={"historyPaused": True}),   # unreadable: no strangers' Blinks (blink_order), nothing is remembered (search_pause)
    "mediaPrefs": D({"autoplay": S}),   # /me/media-prefs: always | wifi | never
    "passport": D({"visibility": S}),   # R78 /me/passport: public | friends | private (competitions.py)
    "nominee": D({"name": S, "relationship": S, "contact": S, "at": N}),
    "trustedDevices": L(S), "safeSearch": B, "allowDuets": B, "moreTools": B, "ownLook": D({"plain": B, "facesOff": B, "makeLeft": B, "videoSide": B}), "lowBattery": E("off", "on", "auto"), "repostsDefault": B, "downloadsDefault": B, "snapScoreWho": E("nobody", "friends", "everyone"), "showSettingsSearch": B, "recallClearedAt": N, "minPayout": N, "lang": S, "language": S, "talkMode": E("auto", "english", "hinglish", "tanglish", "script"), "autoSaveOwn": B, "blinkRepostsOff": B,
    "restrictedUntil": N, "suspendedAt": N, "deleteAt": N, "deleteRequestedAt": N, "deleteMovedAt": N, "deletedAt": N, "deletedBy": S, "life": ANY, "guardianConsent": ANY, "upiIdEnc": S, "plan": S,
    "totpLastStep": N, "totpPending": S, "totpPin": S,
    "savedSearches": L(ANY), "stories": D({"suggestions": B}),   # FSI-6/7 search prefs + saved searches · story suggestions (own routes)
}
# Unreadable = still in force; the stored value is kept as it is. suspendedAt: the appeal window counts as not yet over.
RESTRICTIONS = {"restrictedUntil": FAR, "suspendedAt": FAR, "deleteAt": FAR, "deleteRequestedAt": FAR, "deleteMovedAt": FAR, "deletedAt": FAR, "deletedBy": "unknown",
                "guardianConsent": {}, "totpLastStep": FAR}
SOCIAL = {
    "privacy": D({"privateAccount": B, "teenSpace": B, "hideLikes": B, "commentGuard": B, "msgRequests": B, "searchEngines": B, "guardWords": IDS, "guardStrangers": B, "guardNew": B, "hideViews": B, "hideShares": B, "hideCommentCount": B},
                 closed={"privateAccount": True, "teenSpace": True, "hideLikes": True, "commentGuard": True, "searchEngines": False}),
    "reactionPack": L(N), "lessons": IDS, "reminders": IDS, "profileMood": N, "interests": IDS, "onboarding": D({"step": S, "doneAt": N}),
    "vibe": D({"key": S, "title": S, "blurb": S}), "vibeQuiz": D({"answers": D(every=S), "at": N}),
    "feedDial": D({"friends": N, "hype": N, "boosts": B}, closed={"boosts": False}), "adPrefs": D({"personalized": B, "hidden": IDS}, closed={"personalized": False}),
    "screenProtect": D({"glow": B}),   # R44 item 3 (screen_protect)
    "savedSearches": D({"glow": L(D({"q": S, "at": N})), "hush": L(D({"q": S, "at": N}))}),  # ONE LIST 923 (routes_saved_search)
}
SHAPES = {"settings": D(SETTINGS, closed={"snapScoreWho": "nobody", "allowDuets": False, "repostsDefault": False, "downloadsDefault": False, "aiEnabled": False, "blinkStrangers": False}), "social": D(SOCIAL)}

# The registry: every key server code reads or writes is in exactly one of these. Anything else a client sends is stored and echoed, and
# no server code may use it (tests/test_user_json.py reads the source and fails otherwise).
# SERVER: kept by the server. Clients can neither write nor see them ("totp…" and "_…" names are always server-only).
SERVER = {"settings": {"restrictedUntil", "suspendedAt", "deleteAt", "deleteRequestedAt", "deleteMovedAt", "deletedAt", "deletedBy", "life", "guardianConsent", "privateChats", "upiIdEnc", "plan"}, "social": set()}  # upiIdEnc: chat_upi keeps the UPI ID encrypted on the server; /me never sends it
# privateChats (CAT10K M028 lock PIN / recovery / unlock hashes) is SERVER: never echoed in /me or settings answers, never in a data export; private_chats.py writes it.
# OWN_ROUTE: written only by their validated, audited routes; the free-form writers drop them (not refuse: older builds echo everything back).
OWN_ROUTE = {"settings": {"myAlgo", "loopPassport", "repostsDefault", "blinkRepostsOff", "downloadsDefault", "snapScoreWho", "lift", "shop", "travel", "placesForYou", "notifyLook", "watermark", "trustedDevices", "mediaPrefs", "nominee", "personalization", "hush", "push", "privacyRules", "notifRules", "focus", "storageTools", "safeSearch", "allowDuets", "recallClearedAt", "pushPausedUntil", "chatLists", "starLabels", "postDefaults", "digest", "gamesOff", "discovery", "passport", "aiEnabled", "search", "savedSearches", "stories", "blinkStrangers", "profileNotes"}, "social": {"adPrefs", "savedSearches", "screenProtect"}}
CLIENT = {"settings": {"quietHours", "activity", "minPayout", "lang", "language", "showSettingsSearch", "talkMode", "autoSaveOwn", "lowBattery", "moreTools", "ownLook"},
          "social": {"privacy", "reactionPack", "lessons", "reminders", "profileMood", "interests", "onboarding", "vibe", "vibeQuiz", "feedDial"}}


def problem(kind: str, d: dict) -> str | None:
    """The first known key with the wrong type. Never includes the value."""
    fields = SHAPES[kind].fields
    return next((k for k, v in d.items() if k in fields and not fields[k].ok(v)), None)


def clean(kind: str, v):
    if v is None: return None
    out = SHAPES[kind].clean(v)
    if out is BAD: return {}
    if kind == "settings" and isinstance(v, dict):
        for k, strict in RESTRICTIONS.items():
            if v.get(k) is not None and not SETTINGS[k].ok(v[k]): out[k] = kept(strict, v[k])
    return out


class Clean(TypeDecorator):
    impl, cache_ok, comparator_factory = JSON, True, JSON.Comparator
    def __init__(self, kind: str): super().__init__(); self.kind = kind
    def process_result_value(self, value, dialect): return clean(self.kind, value)
    def process_bind_param(self, value, dialect):
        """Restrictions that could not be read go back exactly as they were."""
        return {k: x.raw if isinstance(x, (KeptInt, KeptStr, KeptDict)) else x for k, x in value.items()} if isinstance(value, dict) else value


def accept(kind: str, d: dict) -> dict:
    """What a free-form write may store. Raises 422 for a wrong type."""
    from fastapi import HTTPException
    # aiEnabled: an old app's echo must not switch AI on again, but a "no" counts from wherever it comes.
    d = {k: v for k, v in d.items() if k not in OWN_ROUTE[kind] or (kind == "settings" and k == "aiEnabled" and v is False)}
    # Early app builds keep quiet hours as a plain yes/no in their local store; the server keeps {on, from, to}, changed in Hush settings.
    if kind == "settings" and isinstance(d.get("quietHours"), bool): d.pop("quietHours")
    if bad := problem(kind, d): raise HTTPException(422, f"{bad}: wrong type")
    return d
