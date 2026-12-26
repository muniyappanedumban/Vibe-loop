"""LoopVib Chat, effects engine (owner 26 Dec; vibeloop8): our own mood emoji, send effects and chat mood. Three switches, all OFF, under emojiKeyboard:
  features.chatMoodSet    mood emoji (24 moods x 16 shades x 14 patterns = 5,376), drawn inside chat text, the picker's three tabs, mood reactions
  features.chatSendFx     ONE list of 37 send effects in three groups (arrive, play, hide), each also OFF until the admin switches it on
  features.chatRoomMood   a chat mood recolours that chat for the person who picks it (accent, wallpaper pattern, header picture)
  features.chatMagicWords (child of chatSendFx) a phrase from the admin's list in a new message plays its effect full screen, on arrival only
One config block, chatMoodSet (the admin page "Chat moods and effects"): which moods, shades, patterns and standard-emoji groups are off, which effects are on,
the particles and big-emoji gates, the icon style ("own" or "room") and the sides (hush, glow, web).

Text form: a message body stays plain text; a mood emoji is ":mood-shade-pattern:", an icon ":i_icon-shade-pattern:". The app checks every part
against the lists below (mobile/src/lib/moodSet.ts holds the same lists; test/moodSet.test.ts compares them) and shows an unknown one as text.
Ids are never renamed or removed: old messages keep them. The server stores the text as it came; notices read the moods' names (plain()).
An effect is kept on the message's own meta ({"fx": id}), which goes with the message when it is unsent. No table, no migration.

  PUT  /conv/{cid}/room-mood {mood | null}     chatRoomMood: my view of one chat (kept in the chat's per-member state, like a wallpaper)
  GET  /admin/chat-moods                       the block, the counts (5,376 / 7,616, live) and effect use in the last 30 days
  PUT  /admin/chat-moods {gates, features, was} one Save: the three switches and the block, through the config layers (audited there and here)"""
import re
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, TOP_KEYS
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import limiter, write_limit
from .security import audit

BASE["features"].setdefault("chatMoodSet", False); META["chatMoodSet"] = ("hush", "vibeloop8", "normal", ["emojiKeyboard"])
BASE["features"].setdefault("chatSendFx", False); META["chatSendFx"] = ("hush", "vibeloop8", "normal", ["emojiKeyboard"])
BASE["features"].setdefault("chatRoomMood", False); META["chatRoomMood"] = ("hush", "vibeloop8", "normal", ["emojiKeyboard"])
BASE["features"].setdefault("chatMagicWords", False); META["chatMagicWords"] = ("hush", "vibeloop8", "normal", ["chatSendFx"])
# Owner 27 Dec: long press on a message opens one list beside it, and one message can be put to RAJI. Drawn by the app from the menu's own actions; no server route.
BASE["features"].setdefault("chatMenuList", False); META["chatMenuList"] = ("hush", "vibeloop8", "normal", [])
BASE["features"].setdefault("chatAskRaji", False); META["chatAskRaji"] = ("hush", "vibeloop8", "normal", ["rji", "raji01"])
SWITCHES = ("chatMoodSet", "chatSendFx", "chatRoomMood", "chatMagicWords")
router = APIRouter()

# ---- the lists, in the order they shipped (only ever appended to; mobile/src/lib/moodSet.ts has the same)
MOODS = ("joy", "love", "calm", "party", "hype", "cool", "shy", "silly", "hush", "sleepy", "dreamy", "sad", "lonely", "angry", "grumpy", "shock",
         "nervous", "confused", "sick", "bored", "focus", "proud", "thanks", "mischief")
MOOD_LABELS = ("Sunny", "Smitten", "Calm", "Party", "Hyped", "Cool", "Shy", "Silly", "Hush", "Sleepy", "Dreamy", "Blue", "Lonely", "Fuming", "Grumpy", "Shocked",
               "Nervous", "Puzzled", "Queasy", "Bored", "Locked in", "Proud", "Grateful", "Mischief")
SHADES = ("mango", "tangerine", "coral", "rose", "bubblegum", "orchid", "grape", "indigo", "ocean", "ice", "lagoon", "mint", "lime", "sand", "cocoa", "slate")
PATTERNS = ("plain", "stripes", "dots", "checks", "waves", "zigzag", "grid", "rings", "confetti", "stars", "scales", "diamonds", "camo", "bricks")
ICONS = ("react", "reply", "copy", "pin", "trash", "send", "search", "call", "shield", "attach", "close", "smile", "menu", "palette", "mute", "ban", "check",
         "horn", "chart", "shuffle", "heart", "big", "chat", "ticks", "cursor", "glow", "blink", "drift", "hush", "post", "slam", "pop", "shake", "ripple")
# The chat spec's nine (glow renamed "ember", hush renamed "foggy" before anything shipped) and the social engines page's 28. Append only.
EFFECTS = ("ember", "paper_plane", "origami", "rubber_stamp", "zip_open", "stage_light", "lift_doors", "domino", "heavy", "drift", "slam", "post",
           "popcorn", "jelly", "key_clack", "magnet", "crowd_wave", "heartline", "slot_spin", "sand", "sign_shop", "ink_drop", "sky_lanterns", "kite_tail",
           "rangoli_burst", "word_train", "drum_roll", "blink", "pop", "shake", "ripple",
           "foggy", "scratch_ticket", "two_thumbs", "mirror_note", "candle_read", "ribbon_box")
HIDE = ("foggy", "scratch_ticket", "two_thumbs", "mirror_note", "candle_read", "ribbon_box")      # words hidden until a gesture or a tap opens them
STD_GROUPS = {"Smileys & Emotion": 169, "People & Body": 386, "Animals & Nature": 159, "Food & Drink": 131, "Travel & Places": 218, "Activities": 85,
              "Objects": 264, "Symbols": 224, "Flags": 270}      # 1,906 standard emoji (mobile/src/data/standardEmoji.json)
MOOD_COUNT = len(MOODS) * len(SHADES) * len(PATTERNS)      # 5,376
ICON_COUNT = len(ICONS) * len(SHADES) * len(PATTERNS)      # 7,616
# Magic words: plain samples, every one OFF (the admin switches a row on, and the switch chatMagicWords). "lang" is the admin's label.
MAGIC_SAMPLES = [{"phrase": "happy birthday", "lang": "en", "fx": "rangoli_burst", "on": False}, {"phrase": "congrats", "lang": "en", "fx": "pop", "on": False},
                 {"phrase": "congratulations", "lang": "en", "fx": "pop", "on": False}, {"phrase": "happy new year", "lang": "en", "fx": "drum_roll", "on": False}]
MAGIC_MAX = 100
DEFAULT = {"moodsOff": [], "shadesOff": [], "patternsOff": [], "effectsOn": [], "magic": [dict(r) for r in MAGIC_SAMPLES], "stdOff": [], "particles": True, "jumbo": True, "iconStyle": "own",
           "sides": {"hush": True, "glow": True, "web": True}}
BASE.setdefault("chatMoodSet", {**DEFAULT, "magic": [dict(r) for r in MAGIC_SAMPLES], "sides": dict(DEFAULT["sides"])})      # inside the three switches above, which are OFF
TOP_KEYS["chatMoodSet"] = dict
EFFECT_GAP_SEC = 3      # at most one effect message per 3 s per person (slam and pop are the spam route), besides the message limits
TOKEN = re.compile(r":(i_)?([a-z]+)-([a-z]+)-([a-z]+):")


def valid(icon: bool, a: str, s: str, p: str) -> bool: return a in (ICONS if icon else MOODS) and s in SHADES and p in PATTERNS


def read_token(t: str | None) -> str | None:
    """The token if the whole string is one valid token, else None."""
    m = TOKEN.fullmatch(t or "") if t and len(t) <= 60 else None
    return t if m and valid(bool(m.group(1)), m.group(2), m.group(3), m.group(4)) else None


def plain(text: str | None) -> str:
    """Notices and previews: each valid token reads as its mood's name ("Sunny") or the icon's name; anything else stays as written."""
    if not text or ":" not in text: return text or ""
    def one(m: re.Match) -> str:
        i, a, s, p = bool(m.group(1)), m.group(2), m.group(3), m.group(4)
        if not valid(i, a, s, p): return m.group(0)
        return a.capitalize() if i else MOOD_LABELS[MOODS.index(a)]
    return TOKEN.sub(one, text)


def clean_magic(v) -> list:
    """Magic word rows as the app reads them (mobile moodSet.cleanMagic): a phrase of 1 to 40 characters, a label, an effect outside the hide group."""
    out = []
    for r in (v if isinstance(v, list) else [])[:MAGIC_MAX]:
        if not isinstance(r, dict): continue
        p = " ".join(r["phrase"].split()) if isinstance(r.get("phrase"), str) else ""
        if not p or len(p) > 40 or r.get("fx") not in EFFECTS or r.get("fx") in HIDE: continue
        lang = r["lang"].strip()[:8] if isinstance(r.get("lang"), str) and r["lang"].strip() else "any"
        out.append({"phrase": p, "lang": lang, "fx": r["fx"], "on": r.get("on") is True})
    return out


def clean_gates(v) -> dict:
    """The block as the app reads it: unknown ids dropped, missing parts at their default."""
    o = v if isinstance(v, dict) else {}; sd = o.get("sides") if isinstance(o.get("sides"), dict) else {}
    ids = lambda k, known: [x for x in known if isinstance(o.get(k), list) and x in o[k]]
    return {"moodsOff": ids("moodsOff", MOODS), "shadesOff": ids("shadesOff", SHADES), "patternsOff": ids("patternsOff", PATTERNS), "effectsOn": ids("effectsOn", EFFECTS), "magic": clean_magic(o.get("magic")) if "magic" in o else [dict(r) for r in MAGIC_SAMPLES],
            "stdOff": ids("stdOff", tuple(STD_GROUPS)), "particles": o.get("particles") is not False, "jumbo": o.get("jumbo") is not False,
            "iconStyle": "room" if o.get("iconStyle") == "room" else "own", "sides": {k: sd.get(k) is not False for k in ("hush", "glow", "web")}}


def live_count(g: dict) -> int: return (len(MOODS) - len(g["moodsOff"])) * (len(SHADES) - len(g["shadesOff"])) * (len(PATTERNS) - len(g["patternsOff"]))


def gates(db: Session, u: M.User | None) -> dict:
    from .config_resolver import resolve
    return clean_gates(resolve(db, u).get("chatMoodSet"))


def _sides(c: M.Conv) -> tuple[str, ...]:
    """The sides a message is sent from: the chat's own (hush or glow), and web too from the web app."""
    from .feature_registry import CLIENT
    own = "glow" if (getattr(c, "module", None) or "hush") == "glow" else "hush"
    return (own, "web") if ((CLIENT.get() or {}).get("platform") or "") == "web" else (own,)


def _no(code: int, message: str, why: str = "EFFECT_NOT_PERMITTED"):
    raise HTTPException(code, {"code": why, "message": message})


def check_effect(db: Session, c: M.Conv, u: M.User, effect: str | None, sealed: bool) -> str | None:
    """routes_chat.send_into, before anything is stored: an effect is refused out loud, never dropped. Returns the effect to keep, or None."""
    if effect is None: return None
    if effect not in EFFECTS: _no(400, "That effect doesn't exist")
    from .feature_center import may
    from .realtime import feature
    if feature(db, u, "chatSendFx") is not True or not may(db, u, "chatSendFx"): _no(403, "Send effects are switched off")
    g = gates(db, u)
    if effect not in g["effectsOn"]: _no(403, "This effect is switched off")      # each effect is OFF until the admin switches it on
    if not all(g["sides"][s] for s in _sides(c)): _no(403, "Send effects are switched off here")
    if sealed: _no(400, "Effects aren't in sealed chats yet")      # the effect would sit beside the sealed text, readable to us
    return effect


def effect_gap(u: M.User) -> None:
    """Counted only when the message is really stored (not on a dry check)."""
    if (retry := limiter.hit(f"chatfx:{u.id}", 1, EFFECT_GAP_SEC)):
        raise HTTPException(429, {"code": "EFFECT_TOO_FAST", "message": "One effect every few seconds. Send it plain or wait a moment"}, headers={"Retry-After": str(retry)})


def check_reaction_token(db: Session, u: M.User, tok: str | None) -> str | None:
    """routes_chat.react: a mood emoji as a reaction (chatMoodSet). The number beside it stays for older apps."""
    if tok is None: return None
    from .realtime import feature
    if feature(db, u, "chatMoodSet") is not True: raise HTTPException(403, "Mood reactions are switched off")
    if not read_token(tok): raise HTTPException(400, "That emoji doesn't exist")
    return tok


# ---- chat mood (chatRoomMood): my view of one chat
class RoomMoodIn(BaseModel): mood: str | None = Field(default=None, max_length=12)


@router.put("/conv/{cid}/room-mood")
def set_room_mood(cid: str, b: RoomMoodIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .realtime import feature, publish
    from .routes_chat import set_state
    if feature(db, u, "chatRoomMood") is not True: raise HTTPException(404, "Not available")
    c = db.get(M.Conv, cid[:40])
    if not c or u.id not in (c.members or []): raise HTTPException(404, "Chat not found")
    if b.mood is not None and b.mood not in MOODS: raise HTTPException(400, "That mood doesn't exist")
    set_state(c, u.id, roomMood=b.mood); db.commit(); publish([u.id], {"type": "conv.updated", "convId": c.id})
    return {"mood": b.mood}


def room_mood(db: Session, st: dict, me: M.User) -> dict:
    """For conv_json: {"roomMood": id} while the reader's switch is on and a mood is set; else nothing (the chat looks as today)."""
    m = st.get("roomMood")
    if m not in MOODS: return {}
    from .realtime import feature
    return {"roomMood": m} if feature(db, me, "chatRoomMood") is True else {}


# ---- admin: "Chat moods and effects"
def _usage(db: Session, days: int = 30) -> dict:
    """How often each effect was sent, from the messages themselves (unsent ones drop out with their meta)."""
    since = M.now_ms() - days * 86_400_000; fx = M.ChatMsg.meta["fx"].as_string()
    rows = db.execute(select(fx, func.count()).where(M.ChatMsg.meta.isnot(None), M.ChatMsg.at >= since, fx.in_(EFFECTS)).group_by(fx)).all()
    got = {k: int(n) for k, n in rows}
    return {k: got.get(k, 0) for k in EFFECTS}


def _base(db: Session) -> dict:
    from . import config_resolver as R
    return dict(R.layers(db).get("base") or {})


@router.get("/admin/chat-moods")
def admin_get(days: int = Query(30, ge=1, le=90), a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    b = _base(db); f = b.get("features") or {}; g = clean_gates(b.get("chatMoodSet"))
    return {"switches": {k: f.get(k, BASE["features"][k]) is True for k in SWITCHES}, "parentOn": f.get("emojiKeyboard", BASE["features"]["emojiKeyboard"]) is True,
            "gates": g, "lists": {"moods": list(MOODS), "shades": list(SHADES), "patterns": list(PATTERNS), "icons": list(ICONS), "effects": list(EFFECTS), "std": STD_GROUPS},
            "counts": {"moods": MOOD_COUNT, "icons": ICON_COUNT, "live": live_count(g), "standard": sum(STD_GROUPS.values())}, "usage": _usage(db, days), "days": days}


class AdminIn(BaseModel):
    gates: dict = Field(default_factory=dict)
    switches: dict[str, bool] = Field(default_factory=dict)
    was: str | None = Field(default=None, max_length=20)      # the settings version the page was opened at (another admin's save is not overwritten)
    why: str = Field(default="", max_length=300)


@router.put("/admin/chat-moods")
def admin_put(b: AdminIn = Body(...), a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """One Save. Only these keys of the base layer change; the rest is kept as it is. Goes through the layer save (checks, second-person rule, history, audit)."""
    from .routes_config import save_layer
    if set(b.switches) - set(SWITCHES): raise HTTPException(400, "Unknown switch")
    for k in ("moodsOff", "shadesOff", "patternsOff", "effectsOn", "stdOff"):
        if k in b.gates and (not isinstance(b.gates[k], list) or len(b.gates[k]) > 60 or not all(isinstance(x, str) for x in b.gates[k])): raise HTTPException(400, f"{k} is a list of names")
    known = {"moodsOff": MOODS, "shadesOff": SHADES, "patternsOff": PATTERNS, "effectsOn": EFFECTS, "stdOff": tuple(STD_GROUPS)}
    for k, ids in known.items():
        if bad := [x for x in b.gates.get(k, []) if x not in ids]: raise HTTPException(400, f"Unknown in {k}: {', '.join(bad[:5])}")
    if "iconStyle" in b.gates and b.gates["iconStyle"] not in ("own", "room"): raise HTTPException(400, "iconStyle is own or room")
    if "magic" in b.gates:      # magic words: checked out loud; an empty phrase is dropped (a row being typed)
        m = b.gates["magic"]
        if not isinstance(m, list) or len(m) > MAGIC_MAX or not all(isinstance(r, dict) for r in m): raise HTTPException(400, f"magic is a list of at most {MAGIC_MAX} rows")
        for r in m:
            if not isinstance(r.get("phrase", ""), str) or len(r.get("phrase", "").strip()) > 40: raise HTTPException(400, "A magic phrase is at most 40 characters")
            if not isinstance(r.get("lang", "any"), str) or len(r.get("lang", "any")) > 8: raise HTTPException(400, "A language label is at most 8 characters")
            if r.get("fx") not in EFFECTS or r.get("fx") in HIDE: raise HTTPException(400, f"A magic word plays an effect that arrives or plays: {r.get('fx')!s:.20}")
            if not isinstance(r.get("on", False), bool): raise HTTPException(400, "on is true or false")
    base = _base(db); before = clean_gates(base.get("chatMoodSet")); after = clean_gates({**before, **b.gates})
    feats = {**(base.get("features") or {}), **b.switches}
    out = save_layer(db, a, "base", {**base, "features": feats, "chatMoodSet": after}, b.was, commit=False, why=b.why.strip())
    if not (isinstance(out, dict) and out.get("ok")): db.commit(); return out      # waiting for a second person: the answer says so
    changed = [k for k in after if after[k] != before[k]] + [f"{k}={'on' if v else 'off'}" for k, v in b.switches.items() if (base.get("features") or {}).get(k) is not v]
    audit(db, a.handle, "chatmoods.save", (", ".join(changed) or "no change") + f" · {live_count(after)} of {MOOD_COUNT} live")
    db.commit()
    return {**out, "gates": after, "live": live_count(after)}
