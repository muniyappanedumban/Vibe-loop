"""One list of the automatic jobs for staff (RAJI text, row M13; release 23; switch jobsDesk, OFF): on or off, when it last ran, what went wrong, run it now.

The jobs themselves stay where they are (jobs.py, main.start_loops). This only lets staff hold one back or wake it early:
  off       the job finishes what it is doing and then waits; nothing it keeps is lost, and it goes on from there when it is on again
  run now   its ordinary waiting ends early. It is the same one run by the same one process (jobs.py's lock), with the job's own "already done" checks, so a
            message or a payment can't happen twice. Jobs that take money are never woken by hand.
What protects people, the law and money can't be switched off here (KEPT). With jobsDesk OFF nothing is held and nothing is woken.
KV ("jobctl", "all") {off: {name: {by, at}}, now: {name: ms}}."""
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import jobs, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("jobsDesk", False); META["jobsDesk"] = ("both", "vibeloop2", "high", [])
router = APIRouter(tags=["job-control"]); STAFF = perm("config"); NS, KEY, GAP_MS = "jobctl", "all", 60_000

SAFE, LAW, MONEY, COUNT = "It protects people.", "The law or a promise to people needs it.", "It keeps the money books right.", "Without it, data or files would be lost."
KEPT = {"safe_raise": SAFE, "safe_tell": SAFE, "suspenddays": SAFE, "purge": LAW, "retention": LAW, "leavers": LAW, "adlocation": LAW, "mediascope": LAW, "alerts": SAFE, "dbwatch": SAFE, "walkhome": SAFE, "deadletter": SAFE,
        "recon": MONEY, "payorders": MONEY, "shopmoney": MONEY, "subs": MONEY, "playcheck": MONEY, "addeliv": COUNT, "houseads": COUNT, "storage": COUNT, "members": COUNT}
PAYS = {"subs", "autotopup", "shopmoney"}      # they may take or promise money at their own time only
NAMES = {
    "ideas26": ("Town, family and carts", "Closes old questions, carts and reports, and tells the family about a medicine not ticked"), "crosspost": ("Posts to other apps", "Sends a post to the person's own linked apps"),
    "keywords": ("Post keywords", "Finds keywords and ranking signals for new public posts"), "rajisched": ("RAJI crew schedule", "Runs RAJI crew jobs at their set times"),
    "people3d": ("3D workshop", "Draws what staff asked for, files the rights of our own pictures, clears old files"),
    "outside": ("Health of outside services", "Counts how calls to other services went, and takes over the numbers for trying again"),
    "exports": ("Files made for staff", "Takes away the files staff had made, an hour later"),
    "accountlife": ("Account states", "Ends timed account states when their time is up"),
    "playcheck": ("Google Play plans", "Asks Google about renewals and returned money"),
    "moneybook": ("Bills in the books", "Reminds of bills that are due soon or late"), "creatorrewards": ("Creator rewards", "Works out levels, milestones and seasons"),
    "purge": ("Delete accounts", "Accounts whose last day has passed"), "safe_raise": ("Safe Arrival: late", "Notices that somebody did not arrive"), "safe_tell": ("Safe Arrival: tell", "Tells the people who watch over them"),
    "festivals": ("Festival days", "Greets people on the day, and tells staff of days nobody has checked"), "walkhome": ("Walk me home", "Notices a silent phone or a time that is over, and writes to the friends"), "schedule": ("Planned posts", "Posts go out at their time"), "risk": ("Fraud look", "Looks for accounts that behave oddly"), "subs": ("Plans", "Plans that renew or end"), "recon": ("Nightly money check", "Compares the money books with each other"),
    "alerts": ("Alerts to staff", "Tells staff when something is wrong"), "retention": ("Old data", "Deletes data after the days in the policy"), "softlaunch": ("Soft start", "Posts open to everybody on time"), "leadforms": ("Lead forms", "Looks after the answers to forms"),
    "adlinks": ("Links in ads", "Looks whether the pages of ads still open"), "deadletter": ("Try again", "Notifications and calls to other services that failed"), "hiring": ("Hiring", "Closes jobs past their last day"), "render": ("Videos", "Makes the videos people post"),
    "bizauto": ("Business messages", "Sends the Hush messages of a business's own rules"), "adsdaily": ("Yesterday's ads in Hush", "Sends a business yesterday's ad numbers at 9, if they chose it"), "dbwatch": ("Database watch", "Says so when the database does not answer"), "mediacost": ("Cost of media", "Counts how much is sent"), "leavers": ("Who left", "So a restored backup does not bring them back"), "storage": ("File store", "Copies and deletes files"),
    "members": ("Chat members", "Keeps the list of who is in a chat"), "adoption": ("Use of parts", "Keeps 35 days of counts"), "hushbiz": ("Hush Business offers", "Sends the next part of an offer"), "supportage": ("Help tickets by age", "Moves tickets that wait too long"),
    "followalerts": ("Follow alerts", "Tells people about what they follow, once"), "payorders": ("Payments without an answer", "Asks the payment company again"), "mediascope": ("Who may see a file", "Puts it right after a change"), "addeliv": ("Ad counts", "Writes down what was shown"),
    "houseads": ("Own ad counts", "Writes down our own ads"), "feedpool": ("For You", "Prepares what may be shown"), "rajilinks": ("Shop links of RAJI", "Looks whether they still open"), "callsummary": ("Call summaries", "Sends them at their time"), "callplans": ("Planned calls", "Reminders at their time"),
    "chatdue": ("Planned messages", "Chat messages go out at their time"), "onetap": ("One-tap orders", "Closes orders whose time is over"), "orgverify": ("Checked organisations", "Ends a check that is too old"), "studiojobs": ("Studio", "Makes films, pictures and sounds"), "studiovoice": ("Studio voices", "Reads words aloud, beside the films"),
    "adlocation": ("Places for ads", "Deletes old places"), "autotopup": ("Automatic top-up", "Adds ad money where a business asked for it"), "adholds": ("Ads on hold", "Ends a hold at its time"), "shoplinks": ("Other shops' pages", "Looks at them again each day"),
    "addons-b8": ("Reminders", "Reminds people once"), "addons-b15": ("Wake-up calls and countdowns", "At their time"), "postcolour": ("Colours of photos", "Finds the main colours"), "campaigns": ("Messages to many", "Sends a campaign in parts"), "modulestats": ("Numbers of yesterday", "Counts them once"),
    "shopmoney": ("Store money", "Store plans that end, money that is ready"), "suspenddays": ("End of a suspension", "Opens an account again on its day"), "shop": ("Shop clock", "Orders nobody answered, weekly orders"), "postexpiry": ("Posts that end", "Takes them away on time"), "rji": ("RAJI tasks", "Reminders and summaries at their time")}

_seen: dict = {"at": -1e9, "off": set(), "now": {}}

def _read(db: Session) -> dict: r = db.get(M.KV, (NS, KEY)); return dict((r.value if r else None) or {})

def state(fresh: bool = False) -> dict:
    """What staff asked for, read at most every ten seconds by each process. When it can't be read the last answer stays."""
    if fresh or time.monotonic() - _seen["at"] > 10:
        _seen["at"] = time.monotonic()
        try:
            from .config_resolver import resolve
            from .db import SessionLocal
            with SessionLocal() as db:
                v = _read(db) if resolve(db)["features"].get("jobsDesk") is True else {}; _seen.update(off={n for n in (v.get("off") or {}) if n not in KEPT}, now=dict(v.get("now") or {}))
        except Exception: pass
    return _seen

def held(name: str) -> bool: return name in state()["off"]
def woken(name: str, since_ms: int) -> bool: return name not in PAYS and not held(name) and int(state()["now"].get(name) or 0) >= since_ms


def _list(db: Session) -> dict:
    v = _read(db); off, beats = v.get("off") or {}, jobs.beats(); out = []
    for n in sorted({*jobs._expected, *beats}, key=lambda n: NAMES.get(n, (n,))[0].lower()):
        b = beats.get(n) or {}; t = NAMES.get(n, (n, ""))
        out.append({"id": n, "name": t[0], "does": t[1], "kept": KEPT.get(n), "on": n in KEPT or n not in off, "off": off.get(n) if n not in KEPT else None, "canRun": n not in PAYS, "everySec": b.get("interval"),
                    "lastAt": int(b["at"] * 1000) if b.get("at") else None, "late": bool(b.get("stale")), "fails": int(b.get("fails") or 0), "fault": b.get("err"), "faultAt": int(b["errAt"] * 1000) if b.get("errAt") else None})
    return {"items": out}

def _need(db: Session, name: str) -> None:
    from .config_resolver import resolve
    if resolve(db)["features"].get("jobsDesk") is not True: raise HTTPException(409, "Switch on jobsDesk first")
    if name not in jobs._expected and name not in jobs.beats(): raise HTTPException(404, "No such job")

@router.get("/admin/auto-jobs")
def listing(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    return {"on": resolve(db)["features"].get("jobsDesk") is True, **_list(db)}

class OnIn(BaseModel): on: bool; reason: str = Field(min_length=3, max_length=300)
class WhyIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/auto-jobs/{name}")
def switch(name: str, b: OnIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, name)
    if not b.on and name in KEPT: raise HTTPException(409, f"This job can't be switched off. {KEPT[name]}")
    row = kv_lock(db, NS, KEY, {}); v = dict(row.value or {}); off = dict(v.get("off") or {})
    if b.on: off.pop(name, None)
    else: off[name] = {"by": a.handle, "at": M.now_ms()}
    row.value = {**v, "off": off}; audit(db, a.handle, "job.on" if b.on else "job.off", f"{name}: {b.reason.strip()}"); db.commit(); state(fresh=True); return _list(db)

@router.post("/admin/auto-jobs/{name}/run")
def run_now(name: str, b: WhyIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, name)
    if name in PAYS: raise HTTPException(409, "This job takes money, so it only runs at its own time")
    row = kv_lock(db, NS, KEY, {}); v = dict(row.value or {}); now = M.now_ms()
    if name in (v.get("off") or {}) and name not in KEPT: raise HTTPException(409, "This job is off. Switch it on first")
    if now - int((v.get("now") or {}).get(name) or 0) < GAP_MS: raise HTTPException(429, "It was asked for a moment ago. Wait a minute")
    row.value = {**v, "now": {**(v.get("now") or {}), name: now}}; audit(db, a.handle, "job.run", f"{name}: {b.reason.strip()}"); db.commit(); state(fresh=True); return _list(db)
