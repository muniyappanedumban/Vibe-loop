"""RAJI writing help (R192, owner decision 10 / roadmap L1723 "AI assistance"): summary, suggested reply, polish, tone, reminders and action items
from text the person chooses to send. features.rjiAssist OFF; admin + the person's RAJI switch gate it.

Runs on the free model layer (rji_models.generate, server first): no outside AI spend. With no model it says so (available: false) and guesses
nothing. One part needs no model: "reminders" also returns the times found by the plain-words parser (rji_auto.parse_when), marked as such.
The server never reads a chat for this: Hush chats are end-to-end encrypted, so the app sends only the text the person picked, and nothing
here is stored. Translation is rji_translate; voice to text is speech; documents are RAJI chat's. Not repeated here.
  POST /rji/assist {kind: summary|reply|polish|tone|reminders|actions, text, tone?, lang?}   ·   GET /rji/assist/capabilities"""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .rji_lang import WRITE, wbase
from .security import current_user

BASE["features"].setdefault("rjiAssist", False); META["rjiAssist"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
TONES = ("friendly", "formal", "short", "polite", "confident")
KEEP = "Reply in the same language and script as the text. Keep names, numbers, dates and @handles exactly. Add no facts."
PROMPTS = {"summary": "Summarise the text in at most 4 short lines. " + KEEP,
           "reply": "Write one short reply the reader could send to the last message in the text. Only the reply. " + KEEP,
           "polish": "Fix spelling and grammar and make the text clearer. Same meaning, same length or shorter. Only the rewritten text. " + KEEP,
           "tone": "Rewrite the text in a {tone} tone. Same meaning. Only the rewritten text. " + KEEP,
           "reminders": "List each thing in the text that must be done at a time, one per line as: what - when. If there is none, reply NONE. " + KEEP,
           "actions": "List the action items in the text, one per line, each starting with a verb. If there is none, reply NONE. " + KEEP}

# "draft": a whole piece from the person's own points. With no model, or when the model adds a number, the plain layout is given with the points in it
# and [brackets] where the person must fill in; nothing is made up.
DOCS = {"email": ("an e-mail with a subject line", "Subject: [what this is about]\n\nHello [name],\n\n{points}\n\nThank you,\n[your name]"),
        "letter": ("a formal letter", "[Your name and address]\n[Date]\n\nTo\n[Name and address]\n\nSubject: [what this is about]\n\nDear Sir or Madam,\n\n{points}\n\nYours faithfully,\n[Your name]"),
        "coverLetter": ("a short cover letter for a job", "Dear [hiring manager],\n\nI am applying for the role of [role] at [company].\n\n{points}\n\nMy resume is attached. I would be glad to speak with you.\n\nSincerely,\n[Your name]"),
        "proposal": ("a short business proposal with the headings Need, What we offer, Price and time, Next step", "Need\n[what the customer needs]\n\nWhat we offer\n{points}\n\nPrice and time\n[price] · [time]\n\nNext step\n[how to say yes]"),
        "script": ("a short video script with the parts Start, Middle and End. The Start has four short lines about the same thing: Say (no greeting), Words on the video (six at most), First picture, First sound",
                   "Start (first 3 seconds)\nSay: [one line that makes people stay]\nWords on the video: [six words at most]\nFirst picture: [what people see at once]\nFirst sound: [what people hear at once]\n\nMiddle\n{points}\n\nEnd\n[one thing the viewer should do]"),
        "caption": ("one social post caption of at most three lines, with no more than three hashtags", "{points}"),
        "week": ("a plan of the week for posts and work, Monday to Sunday, one or two short lines for each day", "{points}")}
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

def week_of(points: list[str]) -> str:
    """The person's own points spread over the seven days, in their order. A point that names a day goes to that day. A day with nothing stays open."""
    days: list[list[str]] = [[] for _ in DAYS]; rest = []
    for p in points:
        hit = next((i for i, d in enumerate(DAYS) if re.search(rf"\b{d}\b", p, re.I)), None)
        rest.append(p) if hit is None else days[hit].append(re.sub(rf"^{DAYS[hit]}\s*[:,-]\s*", "", p, flags=re.I) or p)
    for i, p in enumerate(rest): days[i * 7 // len(rest) if len(rest) <= 7 else i % 7].append(p)
    return "\n\n".join(f"{d}\n" + ("\n".join(f"- {x}" for x in days[i]) or "[free]") for i, d in enumerate(DAYS))

def keeps_numbers(text: str, given: str) -> bool:
    from .rji_biz import keeps_to_facts
    return keeps_to_facts(text, given)

def draft_of(db: Session, u: M.User, doc: str, text: str, lang: str | None, tone: str | None) -> dict:
    from . import rji_models
    from .rji_plans import tier_of
    what, layout = DOCS[doc]; points = [x.strip(" -•*") for x in text.splitlines() if x.strip()]
    plain = week_of(points) if doc == "week" else layout.format(points="\n".join((f"- {x}" for x in points) if len(points) > 1 and doc != "caption" else points))
    rule = (f"Write {what} from the person's points" + (f", in a {tone} tone" if tone else "") + (f", in {WRITE[wbase(lang)][0]}" if lang else ", in the same language as the points") +
            ". Use only these points. Where a name, price, date or address is missing, put it in [square brackets] for the person to fill in. Never invent one. Only the text itself.")
    try: out = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": rule}, {"from": "user", "text": text}], prefer="server")
    except Exception: out = None
    t = ((out or {}).get("text") or "").strip()[:4000]; ok = bool(t) and keeps_numbers(t, text)
    return {"kind": "draft", "doc": doc, "available": True, "text": t if ok else plain, "items": [], "model": out.get("model") if ok and out else None,
            "note": "A draft by RAJI. Fill in the [brackets] and check every line before you use it." if ok else "A plain layout with your own points. Fill in the [brackets]."}

def _gate(db: Session, u: M.User):
    from .ai_stop import switch_off
    from .realtime import feature
    from .rji_ai import on_for, settings_of
    if not on_for(db, u) or feature(db, u, "rjiAssist") is not True: raise HTTPException(404, "Not available")
    if settings_of(db, u)["switches"].get("chat", True) is False: raise switch_off("chat", "RAJI chat is off in your RAJI settings")

class AssistIn(BaseModel):
    kind: Literal["summary", "reply", "polish", "tone", "reminders", "actions", "draft"]; text: str = Field(min_length=2, max_length=4000)
    doc: Literal["email", "letter", "coverLetter", "proposal", "script", "caption", "week"] | None = None      # draft only
    tone: Literal[TONES] | None = None; lang: str | None = Field(default=None, max_length=10)  # type: ignore[valid-type]
    source: Literal["voiceNote"] | None = None      # where the text came from: a voice note's transcript needs features.rjiVoiceActions

BASE["features"].setdefault("rjiVoiceActions", False); META["rjiVoiceActions"] = ("core", "vibeloop-rji", "low", ["rji", "rjiAssist"])   # Curated 084: "Make action list" under a voice note's transcript
ACTION_WORDS = re.compile(r"\b(please|pls|plz|need to|needs to|have to|has to|must|should|don'?t forget|remember to|make sure|send|call|pay|buy|bring|book|order|deliver|pick up|"
                          r"check|confirm|reply|share|remind|schedule|fix|update|karna|karo|kar do|kar dena|bhejo|bhej do|bhejna|lana|le aana|dena|de do|yaad|bula|batao|bata do)\b", re.I)

def keyword_actions(text: str) -> list[str]:
    """Lines of the text that read like something to do. Plain keywords in English and Hinglish; no model, nothing invented or reworded."""
    out = []
    for line in [x.strip(" -•*") for x in re.split(r"[\n.!?।]+", text) if x.strip()]:
        if 3 <= len(line) <= 200 and ACTION_WORDS.search(line) and line not in out: out.append(line)
    return out[:20]


# rajiMarks (OFF): "Make it better" shows each word it would change, next to the person's own, and they take or leave each one
BASE["features"].setdefault("rajiMarks", False); META["rajiMarks"] = ("rji", "vibeloop15", "low", ["rji", "rjiAssist"])
FACT = re.compile(r"\d+(?:[.,:]\d+)*|@\w+")

def marks(was: str, now: str) -> list[dict]:
    """[{op: same|change|add|gone, was, now}], word by word. Joined, the "now" parts are the new text and the "was" parts the old one, letter by letter, however long they are."""
    from difflib import SequenceMatcher
    a, b = (re.findall(r"\s*\S+|\s+$", x) for x in (was, now)); key = lambda L: [x.strip() for x in L]
    if a == b: return [{"op": "same", "was": was, "now": now}] if was else []
    if max(len(a), len(b)) > 900:      # too many words to compare one by one: the equal start and end, and one change between them
        i, m = 0, min(len(a), len(b))
        while i < m and a[i] == b[i]: i += 1
        j = 0
        while j < m - i and a[-1 - j] == b[-1 - j]: j += 1
        cut = lambda L: ("".join(L[:i]), "".join(L[i:len(L) - j]), "".join(L[len(L) - j:])); x, y = cut(a), cut(b)
        return [r for r in ({"op": "same", "was": x[0], "now": y[0]}, {"op": "change" if x[1] and y[1] else "gone" if x[1] else "add", "was": x[1], "now": y[1]}, {"op": "same", "was": x[2], "now": y[2]}) if r["was"] or r["now"]]
    return [{"op": {"equal": "same", "replace": "change", "insert": "add", "delete": "gone"}[op], "was": "".join(a[i:j]), "now": "".join(b[k:n])} for op, i, j, k, n in SequenceMatcher(None, key(a), key(b), autojunk=False).get_opcodes()]

def facts_changed(was: str, now: str) -> list[str]:
    """Numbers, times and @names that are in only one of the two texts: a better spelling never changes these."""
    return sorted(set(FACT.findall(was)) ^ set(FACT.findall(now)))

NO_BIG = re.compile(r"https?:|www\.|[\w-]+\.[a-z]|[@#/]|\w*@|(?:i|e)(?:phone|pad|pod|os|mail|book|bay|commerce|sim|kyc|visa)s?\b", re.I | re.A)      # a link, a tag, an address, "iPhone": never a capital at the start
SHORT = re.compile(r"(?:\b(?:e\.g|i\.e|a\.m|p\.m|etc|vs|mr|mrs|ms|dr|st|no|rs|sr|jr|co|ltd|pvt|approx|min|max|dept|fig|vol|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)|\b[a-z]|\.\.)\.$", re.I)      # a full stop that ends no sentence
def tidy(text: str) -> str:
    """Without a model only what is sure: a word written twice, two spaces, a space before a comma, a small letter at the start of an English sentence."""
    t = re.sub(r"(?<=\S)[ \t]{2,}(?=\S)", " ", text); t = re.sub(r"(?<=\w) ([,.;!?])(?=\s|$)", r"\1", t)      # spaces at the start of a line are the person's own layout
    t = re.sub(r"(?<!\S)(the|a|an|to|of|and|for|with|we|I|this) \1(?!\S)", r"\1", t, flags=re.I)      # "is is", "it it", "in in", "on on" and "you you" can be right
    if not t.isascii(): return t
    def big(m):
        word = m[2]; before = t[:m.end(1)].rstrip()
        if NO_BIG.match(word) or word != word.lower() or before and SHORT.search(before): return m[0]
        return m[1] + word[0].upper() + word[1:]
    return re.sub(r"(^|(?<=[a-z0-9)\"'][.!?]) )([a-z][^\s]*)", big, t)


@router.post("/rji/assist")
def assist(b: AssistIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _gate(db, u)
    if b.source == "voiceNote":
        from .realtime import feature
        if b.kind != "actions" or feature(db, u, "rjiVoiceActions") is not True: raise HTTPException(404, "Not available")
    if b.kind == "tone" and not b.tone: raise HTTPException(422, "Pick a tone")
    if b.lang and b.lang.split("-")[0].lower() not in WRITE: raise HTTPException(422, "Unknown language")
    from . import rji_models
    from .assistant import mask
    from .rji_plans import tier_of
    text, _ = mask(b.text.strip())                                   # card numbers, OTPs and the like never reach a model
    if b.kind == "draft":
        if not b.doc: raise HTTPException(422, "Pick what to write")
        return draft_of(db, u, b.doc, text, b.lang, b.tone)
    system = PROMPTS[b.kind].format(tone=b.tone or "")
    if b.lang: system = system.replace("Reply in the same language and script as the text.", f"Reply in {WRITE[wbase(b.lang)][0]}.")
    out = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": system}, {"from": "user", "text": text}], prefer="server")
    r = {"kind": b.kind, "available": bool(out), "text": None, "items": [], "model": out.get("model") if out else None,
         "note": None if out else "RAJI can't write this right now. Nothing is guessed."}
    if out:
        t = out["text"].strip()[:3000]; r["text"] = t
        if b.kind in ("reminders", "actions"): r["items"] = [] if t.upper().startswith("NONE") else [x.lstrip("-•* ").strip() for x in t.splitlines() if x.strip()][:20]
    if b.kind == "actions" and not out:                              # Curated 084: no model answered, so plain keywords pick the lines; said as such
        r["items"] = keyword_actions(text); r["foundBy"] = "keywords in the text"
        r["note"] = "These lines were picked by keywords. Read the note yourself to be sure."
    elif b.kind == "actions": r["foundBy"] = "model"
    if b.kind == "polish":
        from .realtime import feature
        if feature(db, u, "rajiMarks") is True:
            from .raji_mind_words import mine, tr
            g = mine(db, u, text); new = r["text"] if out else tidy(text)
            if out and (out.get("cut") or not rji_models.fits(rji_models.config(db), text) or len(new) < len(text) * .6): r["text"] = None; r["available"] = False; r["note"] = tr(g, "This text is too long to come back whole, so nothing was changed. Send a shorter part.")      # half a text must never look like a better one
            elif out or new != text: r.update(available=True, text=new, marks=marks(text, new), factsChanged=facts_changed(text, new), foundBy="model" if out else "fixed rules", note=None if out else tr(g, "Only what fixed rules are sure of. RAJI can't read for more right now."))
            else: r["note"] = tr(g, "Fixed rules found nothing to mark. RAJI can't read for more right now.")
    if b.kind == "reminders":                                        # times read by rule, with or without a model
        from .rji_auto import parse_when
        now = M.now_ms(); found = []
        for line in [x.strip() for x in b.text.replace("\n", ". ").split(". ") if x.strip()][:40]:
            if (at := parse_when(line[:80], now)): found.append({"text": line[:200], "when": line[:80], "dueAt": at})     # "when" is what POST /rji/tasks takes
        r["found"] = found; r["foundBy"] = "time words in the text"
    return r

@router.get("/rji/assist/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from . import rji_models
    cfg = rji_models.config(db)
    return {"kinds": sorted([*PROMPTS, "draft"]), "docs": list(DOCS), "tones": TONES, "modelOn": bool(cfg.get("serverOn") or cfg.get("externalOn")),
            "limits": ["Works on the text you send; RAJI does not read your chats.", "Nothing you send here is stored.", "Reminder times are found by fixed rules."]}
