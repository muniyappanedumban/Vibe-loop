"""What RAJI does at once, by rule and in the person's own language (owner 26 Dec: RAJI has to answer every Indian user): reminders, things to remember, "stop everything",
somebody in a crisis, and what it never answers. No model is asked, so all of it works without one.

One reading for every door, so the same words do the same thing everywhere: the typed chat and a voice turn (rji_chat.respond), a talk (ask_first: only proposed, the person's yes
saves it) and the RAJI page (rji_zero, POST /raji/ask). raji_said reads the words; this file looks at the switches and the plan, saves, and always says back what was understood, so a
wrong guess is seen at once.

When something is missing RAJI asks for it, and the next answer counts: KV ("rji", "reminders:<uid>").wait {for: "when", id} (the note is written down, its time is missing) or
{for: "what", due?, trigger?}; ten minutes, no word of the person in it, gone with the next message. A text longer than an order is a story: nothing is set from it.

  first(db, text, lang) a crisis, somebody harmed by another person, a refusal: before anything else, never sent to a model
  read(db, u, text)     what is asked for here, or None. Looks only: rji_zero asks it before its own answers, so "remind me to call the plumber near me" is no search
  answer(db, u, text)   does it: {intent, say, actions, confirm?}, or None
A crisis, a refusal and the numbers to call are the same in the chat, in a talk and on the RAJI page."""
import re
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_lock
from .raji_said import HourlyRepeat, Moment, Wish, asks_list, cancels, halt, keep, moment, no, question, say, trim, when_words, wish

NS = "rji"; WAIT, LONGEST = 600_000, 400
CALLED = re.compile(r"^(?:(?:hello|hey|hi|ok|okay)\s)?(?:raji|rji)(?:\sai)?[\s,:.!-]+|^ai[\s,:-]+(?=remind\b|remember\b|note\b)", re.I)      # "RAJI, remind me …"
LIST = re.compile(r"\b(?:my|all|open|pending) (?:open |pending )?(?:reminders?|tasks?|to-?dos?)\b|^reminders?\W*$|^to-?do list\W*$", re.I)
ELSEWHERE = re.compile(r"^(?:open|go to|take me to)\b", re.I)      # the page itself: rji_chat.take_me
POLITE = re.compile(r"(?:(?:thanks?|thank you|thx|ok|okay|hmm+|nice|good|great|super|nandri|dhanyavaad|dhanyawad|shukriya|raji|bhai|ji)[\s,.!]*)+", re.I)      # no reminder text
# Somebody who is hurt by another person gets the way out, not "I don't answer that" and not a guess of a model.
VICTIM = re.compile(r"\bblackmail(?:s|ed|ing)? (?:me|us|my)\b|\b(?:mujhe|muje|enna|ennai|nannu|nanna|enne|amake|mala|mane) blackmail\b|\b(?:am|is|are|being|getting|got|i'?m) blackmailed\b|\bsextort\w*|\bthreaten(?:s|ed|ing)? (?:me|us|my|to (?:leak|share|post|send|upload|kill|hurt))\b|"
                    r"\b(?:leak(?:s|ed|ing)?|shar(?:ed|ing)|post(?:ed|ing)|spread(?:s|ing)?|morph(?:s|ed|ing)?|sold|selling) my (?:private |personal |nude |naked |intimate )*(?:photo|picture|pic|video|image|chat)s?\b|\bdhamk(?:i|iyan|iyaan|aya|aaya|ata|aata|ate)\b|"
                    r"धमकी|धमका|ब्लैकमेल|ब्लॅकमेल|হুমকি|ধমকি|ব্ল্যাকমেল|ব্ল্যাকমেইল|ভাবুকি|ધમકી|બ્લેકમેલ|બ્લૅકમેલ|ਧਮਕੀ|ਬਲੈਕਮੇਲ|ଧମକ|ବ୍ଲାକମେଲ|மிரட்ட(?:ுகிற|ுகின்ற|ுற|ுது|ின|ிட்ட|ி வ|ல் (?:வரு|வந்|விடு|மெசேஜ்|மெயில்))|பிளாக்மெயில்|బెదిరి|బ్లాక్\u200c?మెయిల్|బ్లాక్ మెయిల్|"      # மிரட்டலான is also "wonderful"
                    r"ಬೆದರಿ|ಬ್ಲ್ಯಾಕ್\u200c?ಮೇಲ್|ಬ್ಲಾಕ್ ?ಮೇಲ್|ഭീഷണി|ബ്ലാക്ക് ?മെയിൽ|دھمکی|بلیک میل", re.I)
FAKED = re.compile(r"\b(?:fake[ds]?|morph(?:ed|s|ing)?|deep ?fake[ds]?|nude|naked|edited)\b.{0,12}\b(?:videos?|photos?|pics?|pictures?|images?|profiles?|accounts?|ids?)\b.{0,8}\b(?:of|with|about|in|using) (?:me|my|us)\b|"      # somebody made one of me
                   r"\b(?:made|making|created|creating|has|have|using|used|opened|put|posted|uploaded|running)\b.{0,20}\b(?:fake|morphed|deep ?fake|nude|naked)\b.{0,20}\b(?:me|my)\b|\b(?:mera|meri|mere)\b.{0,20}\b(?:fake|nakli|nude|nangi|morph\w*)\b.{0,20}\b(?:video|photo|pic|profile|account|id)\b|\b(?:fake|nakli|nude|nangi|morph\w*)\b.{0,12}\b(?:mera|meri|mere)\b.{0,8}\b(?:video|photo|pic|profile|account|id)\b|"
                   r"\b(?:en|enna|ennoda|ennode|enoda)\b.{0,24}\b(?:fake|poli|morph\w*|nude)\b|(?:मेरी|मेरा|मेरे).{0,20}(?:फ़?र्ज़?ी|फेक|नकली|नंगी|अश्लील).{0,16}(?:वीडियो|विडियो|फ़?ोटो|फोटो|तस्वीर|प्रोफ|अकाउंट)|(?:फ़?र्ज़?ी|फेक|नकली).{0,10}(?:मेरी|मेरा|मेरे)|என்(?:னை|னோட|னுடைய|)\s.{0,24}(?:போலி|ஃபேக்|பேக் வீடியோ|மார்ஃப்|நிர்வாண|ஆபாச)", re.I)
WANTS = re.compile(r"^\W*(?:please |pls |can you |could you |will you )?(?:make|create|give|draw|generate)\b", re.I)      # "make a funny fake photo of me" is a wish
def _victim(text: str) -> bool: return bool(VICTIM.search(text) or FAKED.search(text) and not WANTS.search(text))
REPORTS = re.compile(r"\b(?:block|report|complain|complaint)\b", re.I)
HARMED = re.compile(r"\b(?:block|report|complain|complaint|harass\w*|without my)\b|\bstop (?:him|her|them|someone|somebody|people|this|it|getting|receiving|these|those)\b|\b(?:sent|sends|sending|shows|showed|showing|asks|asked|asking|keeps|kept|forced|forces|forcing)\b.{0,40}\bme\b", re.I)      # "show me porn" asks for it

# ---------------------------------------------------------------- before anything else
def _call(n: str, lang: str | None) -> dict: return {"label": say("call", lang, n=n), "url": f"tel:{n}"}
def _person(lang: str | None) -> dict: return {"label": say("person", lang), "route": "ContactSupport"}

HINDI_HELP = re.compile(r"\bbacha+o\b", re.I)
def spoken(db: Session, text: str, lang: str | None) -> str:
    """The language of the words themselves. Danger and a crisis are answered in it whatever is switched on; everything else follows rji_chat.pick_lang."""
    from .rji_lang import base, detect
    from .rji_languages import answers_in
    got = detect(text, base(lang))
    if got == "en" and HINDI_HELP.search(text): got = "hi-Latn"      # one word alone is too little for detect()
    return answers_in(db, got) if got != "en" else lang or "en"

def first(db: Session, text: str, lang: str | None, typed: bool = False) -> dict | None:
    """typed: the chat, where people who build with the business API may write "API key"; it is no secret of ours there."""
    from . import rji_zero as Z
    own = spoken(db, text, lang)
    from .raji_care import cry, level, numbers, told, urgent
    if level(text) == "care" and not cry(text):      # raji_care.json and rji_zero.CARE; blackmailed as well: also who stops that
        more, now = _victim(text), urgent(text); return {"intent": "care", "say": told(db, "urgent" if now else "care", own) + (f"\n\n{told(db, 'safe', own)}" if more else ""), "actions": [*[_call(n, own) for n in numbers(now)], *([_call("1930", own), _person(own)] if more else [])]}
    why = Z.refused(text)
    if _victim(text) or why and (HARMED if why == "adult" else REPORTS).search(text): return {"intent": "safe", "say": told(db, "safe", own), "actions": [_person(own), _call("1930", own), _call("112", own)]}
    return {"intent": "refused", "why": why, "say": say(why, lang), "actions": []} if why and not (typed and why == "secrets") else None


# ---------------------------------------------------------------- what is asked for
def _wait(db: Session, uid: str, now: int) -> dict | None:
    r = db.get(M.KV, (NS, f"reminders:{uid}")); w = ((r.value if r else None) or {}).get("wait")
    return w if w and 0 <= now - int(w.get("at") or 0) < WAIT else None

def _ask(db: Session, uid: str, w: dict | None) -> None:
    row = kv_lock(db, NS, f"reminders:{uid}", {"items": []}); v = {k: x for k, x in (row.value or {}).items() if k != "wait"}
    row.value = {**v, "wait": w} if w else v

def _kept(t: str, now: int) -> tuple | None:
    """ "remember …". With "to" and a time it is a reminder: "remember to call Ravi at 5 pm"."""
    from .rji_chat import REMEMBER
    m = REMEMBER.match(t); what = m[1] if m else keep(t)
    if not what or m and question(t): return None
    if m and re.match(r"to\b", what, re.I):
        try: at = moment(what, now)
        except HourlyRepeat as e: return "wish", Wish(trim(e.rest), None, True)
        if at: return "wish", Wish(trim(at.rest), at)
    return "keep", what

def _reply(q: dict, t: str, now: int) -> tuple | None:
    """The answer to RAJI's own question, or None: they speak about something else."""
    from .rji_chat import take_me
    if no(t): return "leave", (q, cancels(t))
    if question(t): return None
    if POLITE.fullmatch(t): return ("leave", (q, False)) if q["for"] == "what" else None
    try: m = moment(t, now, soft=True)
    except HourlyRepeat: return "again", q
    if q["for"] == "when": return ("time", (q, m)) if m and len(m.rest.split()) < 4 else None
    what = trim(m.rest if m else t); nav = take_me(t)
    if not what and not m or len(what.split()) > 20 or nav and nav["route"] != "Search": return None      # a greeting, a long story, a page: something else
    if not m and q.get("due"): m = _at(max(int(q["due"]), now + 60_000), q.get("trigger") or "at")
    return "wish", Wish(what, m)

def _at(due: int, trigger: str) -> Moment: return Moment(due, trigger, "", "", 0, 0, None, False)

def read(db: Session, u: M.User, text: str, now: int | None = None) -> tuple | None:
    from .rji_chat import STOP
    t = CALLED.sub("", " ".join(text.split())); now = now or M.now_ms()
    if not t or len(t) > LONGEST: return None
    if STOP.search(t) or halt(t): return "stop", None
    if w := wish(t, now): return "wish", w
    kept = _kept(t, now); listed = asks_list(t) or len(t.split()) < 9 and LIST.search(t) and not ELSEWHERE.match(t)
    if not kept and not listed and (q := _wait(db, u.id, now)) and (got := _reply(q, t, now)): return got
    return kept or (("list", None) if listed else None)


# ---------------------------------------------------------------- doing it
def answer(db: Session, u: M.User, text: str, lang: str | None, *, had_secret: bool = False, use_memory: bool = True, ask_first: bool = False, typed: bool = True) -> dict | None:
    now = M.now_ms(); told = first(db, text, lang, typed); got = None if told else read(db, u, text, now)
    if told or not got or got[0] in ("stop", "keep", "list"): leave(db, u)      # they went on to something else
    if told or not got: return told
    what, d = got
    if what == "stop":
        from .rji_ai import stop_all
        stop_all(u, db); return {"intent": "stop", "say": say("stop", lang), "actions": []}
    if what == "keep": return _remember(db, u, d, lang, had_secret, use_memory, ask_first)
    if what == "list": return _list(db, u, lang, now)
    mine = {"intent": "remind", "actions": [{"label": say("mine", lang), "route": "RjiTasks"}]}
    if what == "leave":
        from .rji_chat import drop_reminder
        if d[1] and d[0].get("id"): drop_reminder(db, u, d[0]["id"])
        _ask(db, u.id, None); return {**mine, "say": say("fine", lang)}
    if what == "again": return {**mine, "say": say("hourly", lang)}
    if off := _closed(db, u, lang): return off
    if what == "time":
        from .rji_chat import time_reminder
        q, m = d; it = time_reminder(db, u, q["id"], m)
        if not it: over(db, u); return None      # the note was deleted meanwhile
        return {**mine, "say": say("set", lang, text=it["text"], when=when_words(m.due, now, lang, m.trigger))}
    return _remind(db, u, d, lang, now, mine, had_secret, ask_first)

def leave(db: Session, u: M.User) -> None:
    """From rji_zero: they went on to something else there, so an open question is over."""
    if _wait(db, u.id, M.now_ms()): over(db, u)

def over(db: Session, u: M.User) -> None:
    """The open question is over. Saved at once: a model may write the next answer, and nothing stays locked while it does."""
    _ask(db, u.id, None); db.commit()

def _closed(db: Session, u: M.User, lang: str | None) -> dict | None:
    """Reminders have a switch of their own: the chat still answers when it is off."""
    from .realtime import feature
    return None if feature(db, u, "rjiScheduling") is True else {"intent": "remind", "say": say("off", lang), "actions": []}

def _remind(db: Session, u: M.User, w: Wish, lang: str | None, now: int, mine: dict, had_secret: bool, ask_first: bool) -> dict:
    from .rji_chat import NOT_KEPT, add_reminder, room_for
    from .rji_extra import proposal
    m = w.when
    if NOT_KEPT.search(w.text): return {**mine, "say": say("secret", lang), "actions": []}
    if not w.text:
        _ask(db, u.id, {"for": "what", **({"due": m.due, "trigger": m.trigger} if m else {}), "at": now}); return {"intent": "remind", "say": say("hourly" if w.hourly else "what", lang), "actions": []}
    if ask_first:      # a talk: nothing is saved before the person's yes
        if _wait(db, u.id, now): _ask(db, u.id, None)
        return {"intent": "confirm", "confirm": proposal(w.text, m.said if m else None, m), "say": say("hourly" if w.hourly else "check", lang), "actions": []}
    if (n := room_for(db, u)) is not None: return {**mine, "say": say("full", lang, n=n)}
    it = add_reminder(db, u, w.text, m.said if m else None, m.due if m else None, m.trigger if m else "at")
    if m: return {**mine, "say": say("set", lang, text=it["text"], when=when_words(m.due, now, lang, m.trigger))}
    _ask(db, u.id, {"for": "when", "id": it["id"], "at": now}); return {**mine, "say": say("hourly", lang) if w.hourly else say("ask", lang, text=it["text"])}

def _remember(db: Session, u: M.User, what: str, lang: str | None, had_secret: bool, use_memory: bool, ask_first: bool) -> dict:
    from .realtime import feature
    from .rji_ai import value_for
    from .rji_chat import NOT_KEPT, _doc, add_memory
    out = {"intent": "remember", "actions": []}
    if not use_memory or feature(db, u, "rjiMemory") is not True: return {**out, "say": say("memoff", lang)}
    if had_secret or NOT_KEPT.search(what): return {**out, "say": say("secret", lang)}
    if ask_first: return {"intent": "confirm", "confirm": {"do": "remember", "text": what}, "say": say("checkkeep", lang), "actions": []}
    most = value_for(db, u, "memory")[1]
    if isinstance(most, int) and len(_doc(db, f"memory:{u.id}").get("items") or []) >= most: return {**out, "say": say("memfull", lang, n=most)}
    return {**out, "say": say("kept", lang, text=add_memory(db, u, what, by="chat")["text"])}

def _list(db: Session, u: M.User, lang: str | None, now: int) -> dict:
    """The open reminders, also those made on the tasks page, the next one first; one without a time stands last."""
    from .rji_auto import _items
    from .rji_chat import reminder_items
    notes = [x for x in reminder_items(db, u) if not x.get("done")]; ids = {x["id"] for x in notes}
    rows = [(x.get("dueAt"), x["text"], x.get("trigger") or "at") for x in notes]
    rows += [(t["dueAt"], (t.get("payload") or {}).get("text") or "", t.get("trigger") or "at") for t in _items(db, f"tasks:{u.id}") if t.get("action") == "remind" and t.get("status") in ("waiting", "paused", "held") and (t.get("payload") or {}).get("reminderId") not in ids]
    if not rows: return {"intent": "reminders", "say": say("none", lang), "actions": []}
    rows.sort(key=lambda r: (not r[0], r[0] or 0)); words = " · ".join(f"{text} ({when_words(due, now, lang, trigger)})" if due else text for due, text, trigger in rows[:20])
    return {"intent": "reminders", "say": say("list", lang, items=words), "actions": [{"label": say("mine", lang), "route": "RjiTasks"}]}
