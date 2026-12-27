"""R132 screens 26 and 71: the app writes a first script, caption, title or description from the person's own idea; they edit it and post it themselves.
features.studioWrite, OFF. The text model runs on our own machines (WRITE_URL, a private address; llama-server or anything that speaks the same); without
it the app says "not ready". Nothing is sent to another company, and neither the idea nor the text is stored.

The model is small and does what it is told, so the rules are kept here, for the idea and for what comes back: no links, phone numbers, abuse, gambling
or sexual text. A sentence with a number or an offer the person didn't give is left out. English only: in Indian languages this model writes nonsense."""
import ipaddress, logging, os, re, threading
from typing import Literal
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ai_stop, models as M
from .db import get_db
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["studio"])
log = logging.getLogger("vibeloop.write")
BUSY = threading.BoundedSemaphore(2)      # each server process; the model answers a few at a time
SEC = 40
SYSTEM = ("You write short texts in plain English for people who post their own videos and photos. Use only what the person tells you. Never invent names, prices, offers, "
          "places, numbers, dates, results or quotes. Never write links, phone numbers or hashtags. Answer with the text only: no headings, no numbering, no quotation marks.")
KINDS = {"script": ("You are the person in this video and talk to the people who watch. Write what you say: four or five short, simple sentences, starting with what they will see.", 200, 900),
         "caption": ("Write one caption for this video: one or two short sentences.", 70, 200),
         "title": ("Write one title for this video, at most eight words.", 30, 80),
         "description": ("Write a description of this video: two to four short sentences.", 150, 600)}
NEVER = re.compile(r"(?i)\b(?:sex\w*|porn\w*|nud(?:e|es|ity)|naked|erotic\w*|strip(?:per|tease| dance| club)\w*|escorts?|onlyfans|horny|fetish\w*|"
                   r"casinos?|rumm(?:y|ies)|poker|betting|bookies?|satta|matka|teen ?patti|jackpots?|gambl\w*|lotter(?:y|ies))\b")


def url() -> str | None:
    """Only a machine of ours: this computer, a private address, or a name inside our own network (no dots)."""
    u = (os.getenv("WRITE_URL") or "").strip().rstrip("/")
    if not u: return None
    try: p = urlsplit(u); h = p.hostname or ""; p.port
    except ValueError: h = ""
    try: ours = ipaddress.ip_address(h).is_private and not ipaddress.ip_address(h).is_unspecified and not ipaddress.ip_address(h).is_link_local
    except ValueError: ours = bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", h))
    if ours and p.scheme in ("http", "https") and not p.username: return u
    log.error("WRITE_URL is not a private address: not used"); return None


def allowed(db: Session, text: str) -> bool:
    from . import safety_words as W
    from .job_board import _clean
    if NEVER.search(text) or W.match(W._ready(db), text): return False
    try: _clean(text); return True
    except HTTPException: return False


NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
WORDS = {w: str(n) for n, w in enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2)}
def numbers(t: str) -> set[str]: return set(NUMBER.findall(t)) | {WORDS[w] for w in re.findall(r"[a-z]+", t.lower()) if w in WORDS}
CLAIM = re.compile(r"(?i)\b(?:offer|discount|free|sale|deal|guarantee|cheap|cure|certified|award)")
def claims(t: str) -> set[str]: return numbers(t) | {w.lower() for w in CLAIM.findall(t)}

def tidy(kind: str, idea: str, text: str, ok) -> str:
    """What may be shown of the model's answer; empty when nothing is left."""
    had = claims(idea); out = []
    text = re.sub(r"(?:(?<=\s)|^)(?:[-•]|\d{1,2}[.)])\s+", "", text.replace("*", "").replace("#", ""), flags=re.M)      # list marks
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:(?:opening|closing|title|caption|description|script)(?: line)?|(?:sure|here(?:'s|’s| is| are))\b[^:]{0,60})\s*:\s*", "", line, flags=re.I).strip().strip('"“”').strip()
        out += [x for x in re.split(r"(?<=[.!?])\s+", line) if x and claims(x) <= had and ok(x)]
    if kind == "title": t = out[0].rstrip(".") if out else ""; return (t.capitalize() if t.isupper() else t)[:KINDS[kind][2]].strip()
    t = ("\n" if kind == "script" else " ").join(out[:{"caption": 2, "description": 4}.get(kind, 6)])
    if len(t) > KINDS[kind][2]: t = t[:KINDS[kind][2]]; t = t[:max(t.rfind(c) for c in ".!?") + 1]
    return t.strip()


def ask(base: str, kind: str, idea: str) -> str:
    with httpx.Client(timeout=httpx.Timeout(SEC, connect=3), trust_env=False, follow_redirects=False) as c:
        r = c.post(base + "/v1/chat/completions", json={"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"{KINDS[kind][0]}\n\nThe video: {idea}"}],
                                                        "max_tokens": KINDS[kind][1], "temperature": 0.4, "stream": False})
    r.raise_for_status(); a = r.json()["choices"][0]; t = str(a["message"]["content"])[:4000]
    if a.get("finish_reason") == "length": t = t[:max(t.rfind(c) for c in ".!?\n") + 1] or (t if kind == "title" else "")      # never half a sentence
    return t


def _open(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "studioWrite"): raise HTTPException(404, "Not available")


@router.get("/studio/write")
def ready(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u); return {"ready": bool(url()) and not ai_stop.stopped(db) and not ai_stop.own_off(u), "kinds": list(KINDS)}


class WriteIn(BaseModel):
    kind: Literal["script", "caption", "title", "description"]; idea: str = Field(min_length=8, max_length=600)

def voice_lines(kit: dict | None) -> str:
    """What the writing helper is told about the brand's voice (brandVoice): its tone and the words it never uses. Empty when there is nothing."""
    if not kit: return ""
    tone = " ".join(str(kit.get("tone") or "").split())[:60]; avoid = [str(w)[:30] for w in (kit.get("avoid") or []) if str(w).strip()][:12]
    out = []
    if tone: out.append(f"The brand speaks like this: {tone}.")
    if avoid: out.append("Never use these words: " + ", ".join(avoid) + ".")
    return ("\n\n" + " ".join(out)) if out else ""


def slipped(text: str, kit: dict | None) -> list[str]:
    """The never-words that are in the text anyway, whole words, any case: the person is told, the text is still theirs to change."""
    low = text.lower(); return [w for w in ((kit or {}).get("avoid") or []) if w and re.search(r"(?<!\w)" + re.escape(str(w).lower()) + r"(?!\w)", low)]


def voice_kit(db: Session, u: M.User) -> dict | None:
    from .realtime import feature
    if feature(db, u, "brandVoice") is not True or feature(db, u, "brandKit") is not True: return None
    r = db.get(M.KV, ("brand_kit", u.id)); return r.value if r else None


@router.post("/studio/write")
def write(b: WriteIn, u: M.User = Depends(write_limit("studio_write")), db: Session = Depends(get_db)):
    _open(db, u); ai_stop.refuse(db); ai_stop.refuse_own(u); ai_stop.spend(db, u, "write"); base = url()
    if not base: raise HTTPException(503, "Writing help isn't ready yet. Please come back later")
    idea = " ".join(b.idea.split())
    if len(idea) < 8: raise HTTPException(422, "Write a few words about your idea first")
    if any(ch.isalpha() and ord(ch) > 0x24F for ch in idea): raise HTTPException(422, "Writing help works in English for now. Please describe your idea in English")
    if not allowed(db, idea): raise HTTPException(422, "Writing help can't write about this. Leave out links, phone numbers and anything our rules don't allow")
    kit = voice_kit(db, u); db.commit()      # the model takes seconds: no database connection waits for it
    if not BUSY.acquire(blocking=False): raise HTTPException(503, "Many people are writing right now. Try again in a moment")
    try: raw = ask(base, b.kind, idea + voice_lines(kit))
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as e:
        log.warning("the text model gave no answer: %s", type(e).__name__); raise HTTPException(503, "Writing help didn't answer. Try again in a moment")
    finally: BUSY.release()
    text = tidy(b.kind, idea, raw, lambda s: allowed(db, s))
    if not text or not allowed(db, text): raise HTTPException(422, "That didn't give a good text. Describe your idea a little differently")
    out = {"kind": b.kind, "text": text, "aiMade": True}
    if (bad := slipped(text, kit)): out["voiceNote"] = "It used a word your brand avoids: " + ", ".join(bad)
    return out
