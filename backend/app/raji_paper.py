"""Numbers 11, 12 and 13 of the 16 parts the owner approved on 16 Dec 2026 ("OK all"; release 23). All OFF; each person may also put each one away.

  rajiTalkOver  a person may speak over RAJI in Talk to RAJI. It happens on the phone (mobile lib/rajiTalk.ts, heardOver); here is only the switch.
  rajiPaper     RAJI reads a paper from a photo: what it is, the last day, the amount; and offers a reminder. POST /raji/paper/read {url}, POST /raji/paper/remind {text, at}
  rajiHelp      Help by RAJI also shows three things to try, my tickets and a person (mobile screens/RajiHelpMore.tsx). Here is only the switch.

A paper is read by read_text.py, a free program on our own server. The photo is deleted after the reading and the words are kept nowhere: they go back to the person's phone.
RAJI pays nothing and saves nothing by itself: the reminder is made when the person taps. A day or an amount that is not clear is asked, never guessed."""
import re
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_center import USER_OFF
from .feature_registry import META
from .ratelimit import write_limit
from .rji_extra import IST
from .security import current_user

for _k, _needs in (("rajiTalkOver", ["rji", "rjiChat", "rjiVoice", "rajiTalk"]), ("rajiPaper", ["rji", "rjiScheduling"]), ("rajiHelp", ["rji", "rjiSupport"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "normal", _needs); USER_OFF.add(_k)
router = APIRouter(tags=["raji"])
KINDS = (("Electricity bill", r"electric|\bkwh\b|\btneb\b|tangedco|bescom|units consumed"), ("Water bill", r"water (?:bill|tax|charges)|jal board"), ("Gas bill", r"\blpg\b|gas (?:bill|cylinder)"), ("School fee", r"school|college|tuition"),
         ("Insurance", r"insurance|premium due|policy no"), ("Phone or internet bill", r"broadband|postpaid|mobile (?:no|number|bill)|internet"), ("Rent", r"\brent\b"), ("Doctor's visit", r"appointment|hospital|clinic|\bdr\.? "), ("Loan payment", r"\bemi\b|\bloan\b"), ("Bill", r"\bbill\b|invoice"))
DUE = r"due (?:date|on|by)|last (?:date|day)(?: (?:for|of|to) \w+)?|pay(?:able)? (?:by|before|on or before)|on or before|appointment(?: date| on)?|valid (?:till|until|up ?to)|expir\w+(?: date| on)?|renew(?:al)? (?:date|by|on)"
SUM = r"(?:total )?amount (?:due|payable)|net (?:amount|payable)|total payable|amount to be paid|bill amount|grand total|total|amount"
MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
DAY = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[-/. ]{1,2}(\d{1,2}|[A-Za-z]{3,9})[-/., ]{1,3}(\d{4}|\d{2})(?!\d)")

def days(text: str) -> list[date]:
    """Day first, as India writes it. A two digit year is this century. What is no day of the calendar is left out."""
    out = []
    for m in DAY.finditer(text):
        try: out.append(date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[2]) if m[2].isdigit() else MON.get(m[2][:3].lower(), 0), int(m[1])))
        except ValueError: pass
    return out

def facts(text: str, now: datetime) -> dict:
    """{kind, due, amount (paise), others, remind}. `due` only after words that say so; otherwise the days that are still to come are offered in `others`."""
    low = text.lower(); kind = next((k for k, w in KINDS if re.search(w, low)), None); due = amount = None
    for m in re.finditer(DUE, low):
        if d := days(text[m.end():m.end() + 45]): due = d[0]; break
    for m in re.finditer(SUM, low):
        if a := re.match(r"[^\d\n]{0,18}?(?:₹|rs\.?|inr)?\s?(\d[\d,]{0,11})(?:\.(\d{2}))?(?![\d/-])", low[m.end():m.end() + 45]): amount = int(a[1].replace(",", "")) * 100 + int(a[2] or 0); break
    today = now.date(); return {"kind": kind, "due": due.isoformat() if due else None, "amount": amount or None, "others": [d.isoformat() for d in dict.fromkeys(days(text)) if d > today and d != due][:4], "remind": remind_at(due, now) if due else None}

def remind_at(due: date, now: datetime) -> int | None:
    """Nine in the morning of the day before; of the same day when that has passed; none when that has passed too."""
    for d in (due - timedelta(1), due):
        t = datetime(d.year, d.month, d.day, 9, tzinfo=IST)
        if t > now: return int(t.timestamp() * 1000)
    return None

def says(f: dict, now: datetime) -> str:
    w = lambda d: f"{d.day} {d.strftime('%B')}"; k = f["kind"] or "This paper"; a = f" The amount is ₹{f['amount'] / 100:,.0f}." if f["amount"] else ""  # noqa: E731
    if f["due"] and f["remind"]: t = datetime.fromtimestamp(f["remind"] / 1000, IST); return f"{k}: the last day is {w(date.fromisoformat(f['due']))}.{a} Shall I remind you on {w(t)} at 9 am?"
    if f["due"]: return f"{k}: the last day was {w(date.fromisoformat(f['due']))}.{a}" if date.fromisoformat(f["due"]) < now.date() else f"{k}: the last day is today.{a}"
    return (f"{k}.{a} " if f["kind"] or a else "") + ("Is one of these the last day?" if f["others"] else "I can't see a last day on it. You can choose one yourself.")

def _door(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiPaper") is not True: raise HTTPException(404, "Not available")

class ReadIn(BaseModel): url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$")

@router.post("/raji/paper/read")
def read(b: ReadIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import photo_paper_extras as PP, read_text, render
    from .perms import is_staff
    from .rji_ai import count_use, usage
    from .rji_extra import config
    _door(db, u); m = PP._mine(db, u, b.url, "image"); most = int(config(db)["papersPerDay"])
    if not is_staff(u) and int(usage(db, u.id).get("paper") or 0) >= most: raise HTTPException(429, f"RAJI reads {most} papers a day for you. Come back tomorrow.")
    db.commit(); path = render.path_of(b.url)
    if not path: raise HTTPException(409, "This photo isn't ready yet. Try again in a moment")
    try:
        t = read_text.words(_straight(path) or path)
    finally: render.release(path)
    m = db.get(M.MediaFile, m.id); PP._gone(db, m)      # read or not, the photo goes; one that is used in a chat or a post stays there
    if t is None: db.commit(); raise HTTPException(503, "I can't read photos just now. Please type it yourself")
    count_use(db, u.id, "paper"); db.commit(); now = datetime.now(IST); f = facts(t, now)
    if len(re.findall(r"\w{2,}", t)) < 3: return {**f, "say": "I can't read this photo. Put the paper in good light and take it again.", "text": "", "read": False}
    return {**f, "say": says(f, now), "text": t[:4000], "read": True}

def _straight(path: str) -> bytes | None:
    """The page seen from above, in memory; None: the photo as it is."""
    try:
        import cv2
        from .photo_paper_extras import flat
        img = cv2.imread(path); ok, out = cv2.imencode(".png", flat(img, "bw")[0]) if img is not None else (False, None); return out.tobytes() if ok else None
    except Exception: return None      # OpenCV can't open it: the reader tries the photo itself

class RemindIn(BaseModel): text: str = Field(min_length=1, max_length=300); at: int = Field(gt=0)

@router.post("/raji/paper/remind")
def remind(b: RemindIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_chat import add_reminder
    _door(db, u); now = M.now_ms()
    if not now < b.at < now + 400 * 86_400_000: raise HTTPException(422, "Choose a time that is still to come, at most a year from now")
    it = add_reminder(db, u, b.text.strip(), None, due=b.at); db.commit(); return it
