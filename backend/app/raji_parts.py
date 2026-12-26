"""RAJI and the new parts (owner, 16 Dec: "OK all" to the page with 37 parts; release 23). Two things, both by fixed rules, so they work with no model:

rajiParts     (OFF; needs rji + raji01)  a sentence to RAJI opens the right part with the words already filled in: "put 500 in the Goa jar", "focus 30 minutes
              on the report", "make an ad for my tea shop". RAJI changes nothing itself: the person sees the filled page and taps Save there. A part that is
              off for this person is never offered.
rajiOwnTasks  (OFF; needs rji + rjiScheduling)  POST /rji/tasks/read {text}: a task in the person's own words comes back as When / Then / And, so they see what
              RAJI understood BEFORE it starts. Reading stores nothing. Starting it uses the routes that own it: POST /rji/tasks or PUT /rji/rules, with
              their limits and their approval rules. Money is never in a task."""
import datetime as dt
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, raji_said
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .rji_lang import detect
from .security import current_user

router = APIRouter(tags=["raji-parts"])
for _k, _need in {"rajiEverywhere": ["rji", "raji01"], "rajiParts": ["rji", "raji01"], "rajiOwnTasks": ["rji", "rjiScheduling"], "rajiHeatCheck": ["rji"]}.items(): BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "low", _need)

_AMT = r"(?:₹|rs\.?|inr)?\s?(\d[\d,]{0,11})(?:\s?(?:rupees|/-))?"
JAR_IN = re.compile(r"\b(?:put|add|save|saved|keep|kept|note|move)\s+(?:aside\s+)?" + _AMT + r"\s+(?:aside\s+)?(?:in|into|to|for|towards)\s+(?:the |my |our )?(.{2,40}?)(?:\s+(?:savings? )?jar)\W*$", re.I)
JAR_OUT = re.compile(r"\b(?:take|took|remove)\s+(?:out\s+)?" + _AMT + r"\s+(?:out\s+)?(?:of|from)\s+(?:the |my |our )?(.{2,40}?)(?:\s+(?:savings? )?jar)\W*$", re.I)
FOCUS = re.compile(r"\b(?:focus|concentrate|work without (?:noise|calls|notifications))\b(?:.{0,12}?\b(\d{1,3})\s?(?:min|mins|minutes))?(?:.{0,12}?\bon (?:the |my )?(.{2,60}))?|\b(?:start|set)\b.{0,12}\b(?:(\d{1,3})\s?(?:min|mins|minutes)\s)?focus timer\b", re.I)
SCENE = re.compile(r"\b(?:make|create|design|prepare)\b.{0,20}\b(?:3d|three d|3-d)\b|\b3d (?:story|video|invitation|invite|banner)\b", re.I)
PERSON = re.compile(r"\b(?:make|create|prepare)\b.{0,60}\b(?:film|video|clip|greeting|reel)\b.{0,60}\bwith (?:my (?:own )?avatar|a (?:drawn )?person|([a-z]{3,24}))\b", re.I)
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

def _person(db: Session, u: M.User, q: str, m) -> dict | None:
    """A ready-made film with a person, filled in: nothing is made or posted here."""
    from . import avatar_use as U, festival_looks as F
    named = (m[1] or "").lower(); who = "mine" if re.search(r"\bavatar\b", q[m.start():m.end()], re.I) else next((i for i, x in U.offered(db).items() if named and named in (i.lower(), x["name"].lower())), None)
    if named and not who: return None
    fest = None
    if _on(db, u, "festivalLooks"):
        ws = re.findall(r"[a-z]+", q.lower()); fest = next((i for n in (4, 3, 2, 1) for k in range(len(ws) - n + 1) if (n > 1 or len(ws[k]) > 3) and (i := F.find(" ".join(ws[k:k + n]), (u.state or "").upper()) or F.find(" ".join(ws[k:k + n])))), None)
        if fest and F.book()["by"][fest].get("calm"): fest = None      # a quiet day gets no greeting film
    say = m2[1].strip(" .\"'“”") if (m2 := re.search(r"\b(?:saying|that says|with the words)\s+(.{2,300})$", q, re.I)) else ""
    return _part(db, u, ("avatarUse", "studioProjects", "studioTemplates"), "StudioTemplates", "I have put your words in. Choose the person, check every word, then make it. Nothing is posted before you do it.",
                 {"template": "personWish" if fest or re.search(r"\bgreeting\b", q, re.I) else "personTalk", **({"say": say} if say else {}), **({"fest": fest} if fest else {}), **({"who": who} if who else {})})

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
    if (m := PERSON.search(q)) and (got := _person(db, u, q, m)): return got
    if SCENE.search(q) and (got := _part(db, u, ("story3d", "storyMaker"), "StoryMaker", "I've filled in what you said. Check every word, then make it. Nothing is posted before you do it.", {"scene3d": {"ask": q[:300]}})): return got
    if AD.search(q) and (got := _part(db, u, ("adPictures",), "AdPictures", "I've put your words in. Choose the picture you like. Nothing is shown to anybody or paid before you approve it.", {"text": q[:300]})): return got
    for rx, sw, scr, say in _OPENS:
        if rx.search(q) and (got := _part(db, u, sw, scr, say)): return got
    return None


# ---------------------------------------------------------------- a task in the person's own words
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONEY = re.compile(r"\b(?:pay|send|transfer|refund|withdraw|buy|order|book|recharge)\b.{0,30}(?:₹|\brs\b|\brupees\b|\bmoney\b|\bupi\b)|\b(?:pay|transfer|refund|withdraw)\b", re.I)
EVENT = re.compile(r"^(?:when(?:ever)?|if) (?:some ?(?:one|body)|any ?(?:one|body)|a (?:person|customer|follower)|people|i get|there is|a new)? ?(?:a |an |any )?(?:new )?(comment|message|text|write|dm|lead|enquir|inquir|fill)\w*\b", re.I)
CUT = re.compile(r",|\bthen\b", re.I)      # the first comma or "then" parts what happens from what to do; two small steps, so a long text is never slow
WORDS = re.compile(r"[\"“”'‘’]([^\"“”'‘’]{1,40})[\"“”'‘’]|\b(?:with|about|saying|says|containing|the word)\s+([^,]{2,40})", re.I)
AWAY = re.compile(r"\b(?:while|when|if) i(?:'m| am) (?:away|busy|asleep|sleeping|out)\b|\bat night\b", re.I)
SAY = re.compile(r"^(?:reply|answer|say|tell (?:them|him|her)|write back)\b(?: to (?:them|him|her|it))?(?: with| saying| that)?\s*[:,]?\s*(.*)$", re.I | re.S)
REMIND = re.compile(r"\bremind me\b(?:.{0,10}?\bin (\d{1,3})\s?(min|minutes?|hours?|h)\b)?(?:\s+to\s+(.+))?", re.I)

def _card(t: str, m: raji_said.Moment, now: int) -> tuple[str, str]:
    """(the time as POST /rji/tasks takes it, the same in any language; the time as the card shows it)"""
    n, at = divmod(m.due - now, 60_000); hm = f"{m.hour % 12 or 12}{f':{m.minute:02d}' if m.minute else ''} {'am' if m.hour < 12 else 'pm'}"; clock = f"at {m.hour:02d}:{m.minute:02d}"
    date = dt.datetime.fromtimestamp(m.due / 1000, raji_said.IST); name = DAYS[date.weekday()]
    if m.trigger == "at" and not at and (n < 1000 or not n % 60):      # "in 2 hours" counts from the tap on Start
        n, unit = (n // 1440, "day") if not n % 1440 else (n // 60, "hour") if not n % 60 else (n, "minute"); when = f"in {n} {unit}{'s' * (n != 1)}"; said = when.capitalize()
    elif m.trigger != "at": when, said = (clock, f"Every day at {hm}") if m.trigger == "daily" else (f"on {name} {clock}", f"Every {name.title()} at {hm}")
    else: when = date.strftime("on %d-%m-%Y ") + clock; said = (f"On {name.title()}" if m.day is None or 1 < m.day < 7 or name in t.lower() else ("Today", "Tomorrow")[m.day] if m.day < 2 else date.strftime("On %d-%m-%Y")) + f" at {hm}"
    return when, said if (lang := detect(t)) == "en" else raji_said.when_words(m.due, now, lang, m.trigger)

def read_task(text: str) -> dict:
    """{ok, when, then, also, start: {method, path, body}} or {ok: False, say}. Pure: no database, nothing stored."""
    t = " ".join(text.split()).strip(" .")
    now = M.now_ms(); w = None if EVENT.match(t) else raji_said.wish(t, now)      # "remind me to pay the rent" only reminds
    if MONEY.search(t) and not w: return {"ok": False, "say": "I never pay, send money or buy anything by myself. I can remind you, so you do it yourself."}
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
    try: m = w.when if w else raji_said.moment(t, now, soft=True)
    except raji_said.HourlyRepeat: m = None; w = raji_said.Wish("", None, True)
    if not m: return {"ok": False, "say": raji_said.say("hourly", detect(t)) if w and w.hourly else "Tell me when: every morning at 8, on Friday at 6 pm, tomorrow, or “when someone comments …, tell me”."}
    low = t.lower(); when, said = _card(t, m, now); trigger = m.trigger; what = w.text if w else raji_said.trim(m.rest)
    summary = bool(re.search(r"\b(?:tell|show|give|read)\b.{0,12}\b(?:what (?:is )?new|what i missed|summary|my notifications)\b", low))
    what = re.sub(r"^(?:please |raji |and |then |remind me (?:to |about |of )?|tell me (?:to )?)+", "", " ".join(what.split()).strip(" ,.:"), flags=re.I).strip(" ,.:")
    if not summary and not what: return {"ok": False, "say": raji_said.say("what", detect(t))}
    if summary: return {"ok": True, "when": said, "then": "Tell me what is new and what waits for me", "also": "Only you see it.", "start": {"method": "POST", "path": "/rji/tasks", "body": {"action": "summary", "when": when, "text": "", "trigger": trigger}}}
    return {"ok": True, "when": said, "then": f"Remind me: {what[:300]}", "also": "Only you see it.", "start": {"method": "POST", "path": "/rji/tasks", "body": {"action": "remind", "when": when, "text": what[:300], "trigger": trigger}}}

class ReadIn(BaseModel): text: str = Field(min_length=3, max_length=400)

@router.post("/rji/tasks/read")
def read(b: ReadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "rji", "rjiScheduling", "rajiOwnTasks"): raise HTTPException(404, "Not available")
    got = read_task(b.text)
    if got["ok"] and got["start"]["path"] == "/rji/rules" and not _on(db, u, "rjiAutomation"): return {"ok": False, "say": "Tasks that start when someone writes are not switched on for you yet. A time works, like “every morning at 8”."}
    return got
