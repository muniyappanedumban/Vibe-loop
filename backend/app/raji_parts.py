"""RAJI and the new parts (owner, 16 Dec: "OK all" to the page with 37 parts; release 23). Two things, both by fixed rules, so they work with no model:

rajiParts     (OFF; needs rji + raji01)  a sentence to RAJI opens the right part with the words already filled in: "put 500 in the Goa jar", "focus 30 minutes
              on the report", "make an ad for my tea shop". RAJI changes nothing itself: the person sees the filled page and taps Save there. A part that is
              off for this person is never offered.
rajiOwnTasks  (OFF; needs rji + rjiScheduling)  POST /rji/tasks/read {text}: a task in the person's own words comes back as When / Then / And, so they see what
              RAJI understood BEFORE it starts. Reading stores nothing. Starting it uses the routes that own it: POST /rji/tasks or PUT /rji/rules, with
              their limits and their approval rules. Money is never in a task."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["raji-parts"])
for _k, _need in {"rajiEverywhere": ["rji", "raji01"], "rajiParts": ["rji", "raji01"], "rajiOwnTasks": ["rji", "rjiScheduling"], "rajiHeatCheck": ["rji"]}.items(): BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "low", _need)

_AMT = r"(?:₹|rs\.?|inr)?\s?(\d[\d,]{0,11})(?:\s?(?:rupees|/-))?"
JAR_IN = re.compile(r"\b(?:put|add|save|saved|keep|kept|note|move)\s+(?:aside\s+)?" + _AMT + r"\s+(?:aside\s+)?(?:in|into|to|for|towards)\s+(?:the |my |our )?(.{2,40}?)(?:\s+(?:savings? )?jar)\W*$", re.I)
JAR_OUT = re.compile(r"\b(?:take|took|remove)\s+(?:out\s+)?" + _AMT + r"\s+(?:out\s+)?(?:of|from)\s+(?:the |my |our )?(.{2,40}?)(?:\s+(?:savings? )?jar)\W*$", re.I)
FOCUS = re.compile(r"\b(?:focus|concentrate|work without (?:noise|calls|notifications))\b(?:.{0,12}?\b(\d{1,3})\s?(?:min|mins|minutes))?(?:.{0,12}?\bon (?:the |my )?(.{2,60}))?|\b(?:start|set)\b.{0,12}\b(?:(\d{1,3})\s?(?:min|mins|minutes)\s)?focus timer\b", re.I)
SCENE = re.compile(r"\b(?:make|create|design|prepare)\b.{0,20}\b(?:3d|three d|3-d)\b|\b3d (?:story|video|invitation|invite|banner)\b", re.I)
HEAD = re.compile(r"^(?:raji[, ]+)?(?:please )?(?:empty my head|sort (?:this|these|it all) out|sort my thoughts)\W*(.*)$", re.I | re.S)
AD = re.compile(r"\b(?:make|create|design|prepare)\b.{0,16}\b(?:ad|ads|advert|advertisement)\b\s*(?:picture |image |poster )?(?:for|about|of)\b.{2,}", re.I)
# (what the person may say, the switches that must be on for them, the screen, RAJI's line). The first that fits and is on wins.
OPENS = [
    (r"\b(?:morning brief|read (?:me )?my day|how does my day look|my day today)\b", ("myDay", "myDayBrief"), "MyDayBrief", "Here is your morning brief. Tap Listen and I'll read it to you."),
    (r"\b(?:plan|order|sort)\b.{0,24}\bby (?:my )?energy\b|\bwhen (?:am i|do i work) (?:at my )?best\b", ("myDay", "myDayEnergy"), "MyDayEnergy", "Tell me what you have to do, and I'll put the hard things in your strong hours."),
    (r"\b(?:morning|evening|bed ?time|night) routines?\b", ("myDay", "myDayRoutines"), "MyDayRoutines", "Your routines are here. Tap Start and go step by step."),
    (r"\bmy (?:little )?(?:plant|friend malli)\b|\blittle friend\b", ("myDay", "myDayFriend"), "MyDayFriend", "Your little friend is here."),
    (r"\bmy year\b.{0,20}\b(?:garden|mood|flowers?)\b|\byear garden\b", ("myDay", "myDayVibe", "myDayGarden"), "MyDayVibe", "Your year is here, one flower for each day you noted."),
    (r"\b(?:my |open |show |tick )(?:my )?habits?\b|\bhabit rings?\b", ("myDay", "myDayHabits"), "MyDayHabits", "Your habits for today are here."),
    (r"\b(?:savings?|money) jars?\b|\bmy jars?\b|\bnew jar\b", ("myDay", "myDayJars"), "MyDayJars", "Your jars are here. LoopVib holds no money: a jar is your own note."),
]
_OPENS = [(re.compile(p, re.I), sw, scr, say) for p, sw, scr, say in OPENS]


def _on(db: Session, u: M.User, *keys: str) -> bool:
    from .realtime import feature
    return all(feature(db, u, k) is True for k in keys)

def _part(db: Session, u: M.User, switches: tuple, screen: str, say: str, params: dict | None = None) -> dict | None:
    return {"kind": "part", "say": say, "open": screen, **({"params": params} if params else {})} if _on(db, u, *switches) else None

def part_answer(db: Session, u: M.User, q: str) -> dict | None:
    """The part this sentence asks for, filled in, or None: then RAJI goes on as before."""
    if not _on(db, u, "rajiParts"): return None
    q = " ".join(q.split())
    for rx, sign in ((JAR_IN, 1), (JAR_OUT, -1)):
        if m := rx.search(q):
            n = int(m[1].replace(",", "") or 0); jar = re.sub(r"^(?:savings?|money)$", "", m[2].strip(), flags=re.I)
            if 0 < n <= 100_000_000: return _part(db, u, ("myDay", "myDayJars"), "MyDayJars", f"I've filled in ₹{n:,}{' for ' + jar if jar else ''}. Check it and tap Save. It is only a note: no money moves.", {"amount": n * sign, **({"jar": jar[:40]} if jar else {})})
    if m := HEAD.search(q): return _part(db, u, ("myDay", "myDayHead"), "MyDayHead", "Put everything here and I'll sort it into things to do, dates, shopping and ideas. Nothing is kept until you tap Save.", {"text": m[1].strip()[:2000]} if m[1].strip() else None)
    if m := FOCUS.search(q):
        n = int(m[1] or m[3] or 30); what = (m[2] or "").strip(" .?!")
        return _part(db, u, ("myDay", "myDayTimer"), "MyDayTimer", f"The timer is ready for {max(5, min(n, 180))} minutes. Tap Start when you are.", {"min": max(5, min(n, 180)), **({"text": what[:60]} if what else {})})
    if SCENE.search(q) and (got := _part(db, u, ("story3d", "storyMaker"), "StoryMaker", "I've filled in what you said. Check every word, then make it. Nothing is posted before you do it.", {"scene3d": {"ask": q[:300]}})): return got
    if AD.search(q) and (got := _part(db, u, ("adPictures",), "AdPictures", "I've put your words in. Choose the picture you like. Nothing is shown to anybody or paid before you approve it.", {"text": q[:300]})): return got
    for rx, sw, scr, say in _OPENS:
        if rx.search(q) and (got := _part(db, u, sw, scr, say)): return got
    return None


# ---------------------------------------------------------------- a task in the person's own words
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PART_OF_DAY = {"morning": "08:00", "afternoon": "14:00", "evening": "19:00", "night": "21:00"}
MONEY = re.compile(r"\b(?:pay|send|transfer|refund|withdraw|buy|order|book|recharge)\b.{0,30}(?:₹|\brs\b|\brupees\b|\bmoney\b|\bupi\b)|\b(?:pay|transfer|refund|withdraw)\b", re.I)
EVENT = re.compile(r"^(?:when(?:ever)?|if) (?:some ?(?:one|body)|any ?(?:one|body)|a (?:person|customer|follower)|people|i get|there is|a new)? ?(?:a |an |any )?(?:new )?(comment|message|text|write|dm|lead|enquir|inquir|fill)\w*\b", re.I)
CUT = re.compile(r",|\bthen\b", re.I)      # the first comma or "then" parts what happens from what to do; two small steps, so a long text is never slow
WORDS = re.compile(r"[\"“”'‘’]([^\"“”'‘’]{1,40})[\"“”'‘’]|\b(?:with|about|saying|says|containing|the word)\s+([^,]{2,40})", re.I)
AWAY = re.compile(r"\b(?:while|when|if) i(?:'m| am) (?:away|busy|asleep|sleeping|out)\b|\bat night\b", re.I)
SAY = re.compile(r"^(?:reply|answer|say|tell (?:them|him|her)|write back)\b(?: to (?:them|him|her|it))?(?: with| saying| that)?\s*[:,]?\s*(.*)$", re.I | re.S)
REMIND = re.compile(r"\bremind me\b(?:.{0,10}?\bin (\d{1,3})\s?(min|minutes?|hours?|h)\b)?(?:\s+to\s+(.+))?", re.I)

def _time(text: str) -> str | None:
    """'08:00' from 'at 8 in the morning', '6.30 pm', 'every evening'. None: no time was said."""
    low = text.lower(); part = next((p for p in PART_OF_DAY if re.search(rf"\b{p}s?\b", low)), None)
    m = re.search(r"\b(?:at|by)\s+(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", low) or re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", low)
    if not m: return PART_OF_DAY.get(part or "")
    h, mi, ap = int(m[1]), int(m[2] or 0), (m[3] or "")[:1]
    if h > 23 or mi > 59: return None
    if (ap == "p" or (not ap and part in ("afternoon", "evening", "night"))) and h < 12: h += 12
    if ap == "a" and h == 12: h = 0
    return f"{h:02d}:{mi:02d}"

def _clock(t: str) -> str: h, m = map(int, t.split(":")); return f"{h % 12 or 12}{f':{m:02d}' if m else ''} {'am' if h < 12 else 'pm'}"

def read_task(text: str) -> dict:
    """{ok, when, then, also, start: {method, path, body}} or {ok: False, say}. Pure: no database, nothing stored."""
    t = " ".join(text.split()).strip(" .")
    if MONEY.search(t): return {"ok": False, "say": "I never pay, send money or buy anything by myself. I can remind you, so you do it yourself."}
    if (m := EVENT.match(t)) and (c := CUT.search(t, m.end())) and t[c.end():].strip():
        kind = {"c": "comment", "l": "lead", "e": "lead", "i": "lead", "f": "lead"}.get(m[1][0].lower(), "dm"); about, do = t[m.end():c.start()], t[c.end():].strip()
        kws = [(a or b).strip(" .?!").lower() for a, b in WORDS.findall(about)]; kws = [k for x in kws for k in re.split(r" (?:or|and) |/", x) if k][:20]; away = bool(AWAY.search(about))
        rule = {"kind": kind, "mode": "approve", "when": "keywords" if kws and kind != "lead" else "away" if away else "always", "keywords": kws if kind != "lead" else [], "text": "", "on": True, "then": "notify"}
        what = {"comment": "Someone comments on my post", "dm": "Someone writes to me", "lead": "A new lead comes in"}[kind] + (f" with “{'” or “'.join(kws)}”" if rule["keywords"] else " while I am away" if away and kind != "lead" else "")
        if r := REMIND.search(do):
            mins = max(5, min(int(r[1] or 60) * (60 if (r[2] or "").startswith("h") else 1), 10080)); rule.update(then="remind", inMin=mins, text=(r[3] or "").strip()[:200]); then = f"Remind me after {mins if mins % 60 else mins // 60} {'minutes' if mins % 60 else 'hour' if mins == 60 else 'hours'}" + (f" to {rule['text']}" if rule["text"] else "")
        elif (s := SAY.match(do)) and kind != "lead":
            rule.update(then="reply", text=s[1].strip(" \"“”'‘’")[:600]); then = f"Prepare this reply: “{rule['text']}”" if rule["text"] else "Prepare a reply"
        elif SAY.match(do): return {"ok": False, "say": "Replies to leads are set on the Leads page. Here I can tell you, or remind you."}
        else: then = "Tell me"
        return {"ok": True, "when": what, "then": then, "also": "Nothing is sent before you say yes." if rule["then"] == "reply" else "Only you see it.", "start": {"method": "PUT", "path": "/rji/rules", "body": rule}}
    low = t.lower(); day = next((d for d in DAYS if re.search(rf"\b{d}s?\b", low)), None); daily = bool(re.search(r"\b(?:every ?day|daily|every (?:morning|afternoon|evening|night)|each (?:day|morning|evening|night))\b", low)); weekly = bool(day and re.search(rf"\b(?:every|each)\s+{day}\b|\b{day}s\b|\bweekly\b", low))
    soon = re.search(r"\bin (\d{1,3}) ?(min|minutes?|hours?|hrs?|days?)\b", low); clock = _time(t); tomorrow = "tomorrow" in low
    if not (daily or day or soon or clock or tomorrow): return {"ok": False, "say": "Tell me when: every morning at 8, on Friday at 6 pm, tomorrow, or “when someone comments …, tell me”."}
    if soon: n, unit = soon[1], "minutes" if soon[2].startswith("min") else "hours" if soon[2].startswith("h") else "days"; when, said, trigger = f"in {n} {unit}", f"In {n} {unit if n != '1' else unit[:-1]}", "at"
    else:
        clock = clock or "09:00"; trigger = "daily" if daily else "weekly" if weekly else "at"
        when = (f"on {day} " if day and not daily else "tomorrow " if tomorrow and not daily else "") + f"at {clock}"
        said = ("Every day" if daily else f"Every {day.title()}" if weekly else f"On {day.title()}" if day else "Tomorrow" if tomorrow else "Today, or tomorrow if the time has passed") + f" at {_clock(clock)}"
    what = re.sub(r"\b(?:every ?day|daily|(?:every|each|this|on|in the|at)\s+(?:day|morning|afternoon|evening|night|" + "|".join(DAYS) + r")s?|tomorrow|today)\b|\b(?:at|by)\s+\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?|\b\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)\b|\bin \d{1,3} ?(?:min|minutes?|hours?|hrs?|days?)\b", " ", t, flags=re.I)
    summary = bool(re.search(r"\b(?:tell|show|give|read)\b.{0,12}\b(?:what (?:is )?new|what i missed|summary|my notifications)\b", low))
    what = re.sub(r"^(?:please |raji |and |then |remind me (?:to |about |of )?|tell me (?:to )?)+", "", " ".join(what.split()).strip(" ,.:"), flags=re.I).strip(" ,.:")
    if not summary and not what: return {"ok": False, "say": "What should I remind you of?"}
    if summary: return {"ok": True, "when": said, "then": "Tell me what is new and what waits for me", "also": "Only you see it.", "start": {"method": "POST", "path": "/rji/tasks", "body": {"action": "summary", "when": when, "text": "", "trigger": trigger}}}
    return {"ok": True, "when": said, "then": f"Remind me: {what[:300]}", "also": "Only you see it.", "start": {"method": "POST", "path": "/rji/tasks", "body": {"action": "remind", "when": when, "text": what[:300], "trigger": trigger}}}

class ReadIn(BaseModel): text: str = Field(min_length=3, max_length=400)

@router.post("/rji/tasks/read")
def read(b: ReadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "rji", "rjiScheduling", "rajiOwnTasks"): raise HTTPException(404, "Not available")
    got = read_task(b.text)
    if got["ok"] and got["start"]["path"] == "/rji/rules" and not _on(db, u, "rjiAutomation"): return {"ok": False, "say": "Tasks that start when someone writes are not switched on for you yet. A time works, like “every morning at 8”."}
    return got
