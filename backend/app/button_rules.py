"""Single buttons on/off (owner 16 Dec: "all buttons on and off; mandatory things stay mandatory, everything else optional").

app-config `buttons` = {screen or "*": {"English words of the button": false}}. Nothing saved = every button shows, as today.
Must-have buttons never go off, whatever a layer says: law, safety, sign-in, the person's own data and money, and the plain
way-out buttons (Back, Cancel, Save...) without which a page is a dead end. So does everything on screen_rules.ESSENTIAL.
Hiding a button only takes away the way in, in the app and the Ads Manager website. It is not a security boundary: the feature's
own switch closes the server's side. The list of buttons (data/app_buttons.json) is made by mobile/scripts/list-buttons.mjs.
"""
import functools, json, pathlib, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .perms import perm
from .db import get_db
from .screen_rules import ESSENTIAL
from .security import current_user

router = APIRouter(tags=["buttons"])
WEB = "AdsWebsite"
MAX_SCREENS, MAX_PER_SCREEN, MAX_WORDS = 500, 400, 120
_SCREEN = re.compile(r"^(\*|[A-Za-z][A-Za-z0-9_]{0,63})$")
# Over-protects on purpose: a button that only looks like one of these stays on.
MUST = re.compile(
    r"\b(report\w*|block\w*|unblock\w*|delet\w*|eras\w*|sign(ed)?[ -]?(in|out|up)|log ?(in|out)|passwords?|passkeys?|pin|otp|verif\w*|security|secure|safe|safety|"
    r"privacy|accounts?|consent\w*|accept|decline|reject|agree|terms|polic\w+|legal|grievance|complain\w*|appeal\w*|copyright|takedown|nominee|guardian|parent\w*|child\w*|"
    r"cancel\w*|close|back|done|save|confirm|continue|next|ok|okay|yes|no|try|retry|again|skip|not now|later|got it|dismiss|undo|finish|submit|send code|resend|"
    r"refund\w*|payouts?|withdraw\w*|cash ?out|invoices?|receipts?|statements?|billing|kyc|gst\w*|tax|pan|bank|upi|unsubscribe|opt out|stop\w*|turn off|switch off|leave|exit|end|hang up|"
    r"mute\w*|restrict\w*|remove\w*|hide|help\w*|support|contact|emergency|sos|112|ambulance|police|age|birth\w*|my data|unlock|lock|revoke|discard|off|only me|two-factor|allow|deny|settings|permission\w*)\b", re.I)


def must_have(screen: str, words: str) -> bool:
    return screen in ESSENTIAL or bool(MUST.search(words))


def validate(v) -> str | None:
    if v is None: return None
    if not isinstance(v, dict) or len(v) > MAX_SCREENS: return f"buttons maps screens to buttons (at most {MAX_SCREENS} screens)"
    for screen, bs in v.items():
        if not isinstance(screen, str) or not _SCREEN.match(screen): return "Button screens are screen names or *"
        if not isinstance(bs, dict) or len(bs) > MAX_PER_SCREEN: return f"buttons.{screen} maps a button's words to on or off (at most {MAX_PER_SCREEN})"
        for words, on in bs.items():
            if not isinstance(words, str) or not words.strip() or len(words) > MAX_WORDS: return f"A button's words are 1 to {MAX_WORDS} letters"
            if not isinstance(on, bool): return f"buttons.{screen}: {words} is on or off only"
            if not on and must_have(screen, words): return f'"{words}" is a must-have button (law, safety, sign-in, money or the way out of a page) and stays on'
    return None


def clean(v) -> dict:
    """What the app gets: only the buttons that are off, never a must-have one."""
    out: dict = {}
    for screen, bs in (v.items() if isinstance(v, dict) else ()):
        if not isinstance(screen, str) or not _SCREEN.match(screen) or not isinstance(bs, dict): continue
        for words, on in bs.items():
            if on is False and isinstance(words, str) and words.strip() and len(words) <= MAX_WORDS and not must_have(screen, words): out.setdefault(screen, {})[words] = False
    return out


@functools.lru_cache(maxsize=1)
def listed() -> list[dict]:
    raw = json.loads((pathlib.Path(__file__).parent / "data" / "app_buttons.json").read_text())
    # "*:ChatRoom" in the list: a part that sits on many pages; its buttons are saved under "*" and go off everywhere at once
    return [{"screen": s.split(":")[0], "part": s.split(":")[-1], "essential": s in ESSENTIAL, "buttons": [{"words": w, "must": must_have(s, w)} for w in ws]} for s, ws in raw.items()]


@router.get("/admin/buttons")
def admin_buttons(a: M.User = Depends(perm("config"))): return {"screens": listed()}


# ---------------------------------------------------------------- the person's own (owner 20 Dec: "complete admin control and user control")
# features.myButtons, OFF: each person may hide buttons they never use, on top of what the admin hides. Must-haves never go off.
# Only the way in is hidden, as for the admin's; the admin's own hides stay whatever the person saves.
# the switch is registered in look_compact.py: config_resolver imports this module
MINE_MAX = 300

def mine(db: Session, uid: str) -> dict:
    r = db.get(M.KV, ("myButtons", uid)); return clean(r.value) if r is not None else {}

def merged(admin: dict | None, own: dict) -> dict:
    """The admin's off buttons plus the person's own: the app reads one table, as before."""
    out = {s: dict(v) for s, v in (admin or {}).items()}
    for s, v in own.items(): out.setdefault(s, {}).update(v)
    return out

class MineIn(BaseModel): screen: str; words: str; on: bool

@router.get("/me/buttons")
def my_buttons(q: str = "", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's hidden buttons, and with q (2+ letters) up to 40 buttons they may hide: never a must-have one, never an admin page's."""
    from .realtime import feature
    if not feature(db, u, "myButtons"): raise HTTPException(404, "Not available")
    w = q.strip().lower()[:40]; found = []
    if len(w) >= 2:
        for sc in listed():
            if sc["screen"] == WEB or sc["essential"]: continue
            found += [{"screen": sc["screen"], "part": sc["part"], "words": b["words"]} for b in sc["buttons"] if not b["must"] and w in b["words"].lower()]
            if len(found) >= 40: break
    return {"off": mine(db, u.id), "max": MINE_MAX, "found": found[:40]}

@router.put("/me/buttons")
def set_my_button(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .kvutil import kv_lock
    if not feature(db, u, "myButtons"): raise HTTPException(404, "Not available")
    if err := validate({b.screen: {b.words: b.on}}): raise HTTPException(422, err)
    row = kv_lock(db, "myButtons", u.id, {}); v = clean(row.value or {})
    if b.on: v.get(b.screen, {}).pop(b.words, None); v = {s: x for s, x in v.items() if x}
    else:
        if sum(len(x) for x in v.values()) >= MINE_MAX: raise HTTPException(422, f"At most {MINE_MAX} hidden buttons")
        v.setdefault(b.screen, {})[b.words] = False
    row.value = v; db.commit(); return {"off": v}
