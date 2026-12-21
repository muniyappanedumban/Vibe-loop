"""RAJI Intelligence (owner 13 Dec, preview AG39…): ten tools on ONE shared engine (rji_models.generate), free model only, admin switch `rjiTools` OFF.
Six tools already exist and are only listed here with their own switches: AI Studio, Translator, Voice Assistant, Knowledge Base (RAJI memory),
Advertisement Assistant, Task Automation. Four are added here on the same engine:
  POST /rji/tools/meeting       pasted notes/transcript -> summary, action lines, times
  POST /rji/tools/document      pasted document text    -> summary, key lines
  POST /rji/tools/research      a question -> what the person's own RAJI memory and the help pages say (+ a model answer over ONLY those); it does not browse the web
  GET  /rji/tools/video-search  videos whose caption or tags match, through the normal search visibility rules
  GET  /rji/tools               the ten tools, which are on for this person, and where each opens
With no model switched on, nothing is written by guesswork: action lines are picked by keywords and said as such."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("rjiTools", False); META["rjiTools"] = ("core", "vibeloop-rji", "low", ["rji"])                    # the hub and Research
for _k, _risk, _deps in (("rjiVideoSearch", "low", ["rji", "rjiTools"]), ("rjiMeeting", "low", ["rji", "rjiTools"]), ("rjiDocuments", "low", ["rji", "rjiTools"]),
                         ("rjiDuet", "medium", ["rji", "rjiTools", "rjiChat"])):       # owner 13 Dec: each new tool has its own switch, all OFF
    BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop-rji", _risk, _deps)
router = APIRouter(tags=["rji"])
KEEP = "Reply in the same language and script as the text. Keep names, numbers, dates and @handles exactly. Add no facts."
# id, name, the switch that really runs it, the app screen it opens
TOOLS = (("videoSearch", "Smart Video Search", "rjiVideoSearch", "RjiTools"), ("studio", "RAJI Studio", "rjiStudio", "RjiStudio"), ("meeting", "Meeting Assistant", "rjiMeeting", "RjiTools"),
         ("research", "Research Agent", "rjiTools", "RjiTools"), ("documents", "Smart Documents", "rjiDocuments", "RjiTools"), ("translator", "AI Translator", "rjiTranslate", "RjiAi"),
         ("voice", "Voice Assistant", "rjiVoice", "RjiAi"), ("knowledge", "Personal Knowledge Base", "rjiMemory", "RjiPanel"), ("ads", "Advertisement Assistant", "rjiAds", "RjiCreate"),
         ("tasks", "Task Automation", "rjiAutomation", "RjiTasks"), ("duet", "Duet (you, a friend and RAJI in one chat)", "rjiDuet", "Chat"),
         ("linkCheck", "Link safety check", "rjiLinkCheck", "MyLinks"))      # vl9 22 Dec: checked on the phone (lib/linkSafety), nothing sent


def _gate(db: Session, u: M.User, tool: str | None = None) -> None:
    from .realtime import feature
    from .rji_ai import gate, on_for
    if not on_for(db, u) or feature(db, u, "rjiTools") is not True or (tool and feature(db, u, tool) is not True): raise HTTPException(404, "Not available")
    gate(db, u, "chat", count=False, switches=False)        # the plan and the person's own RAJI switch still apply

def _write(db: Session, u: M.User, system: str, text: str) -> dict | None:
    from . import rji_models
    from .assistant import mask
    from .rji_plans import tier_of
    return rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": system}, {"from": "user", "text": mask(text.strip())[0]}], prefer="server")

def _lines(text: str) -> list[str]: return [x.strip(" -•*\t") for x in re.split(r"[\n.!?।]+", text) if len(x.strip()) >= 3]

class TextIn(BaseModel): text: str = Field(min_length=20, max_length=12000)

def _digest(db: Session, u: M.User, text: str, system: str) -> dict:
    from .rji_assist import keyword_actions
    from .rji_auto import parse_when
    from .rji_limits import doc_ok
    from .rji_plans import tier_of
    doc_ok(db, u, tier_of(db, u), len(text))
    out = _write(db, u, system, text[:6000]); now = M.now_ms()
    times = [{"text": l[:200], "dueAt": at} for l in _lines(text)[:80] if (at := parse_when(l[:80], now))][:20]
    return {"available": bool(out), "summary": out["text"].strip()[:3000] if out else None, "model": out.get("model") if out else None,
            "actions": keyword_actions(text), "actionsFoundBy": "keywords in the text", "times": times,
            "note": None if out else "RAJI can't write a summary right now. The action lines and times were found by keywords in your own text.",
            "stored": False}

@router.post("/rji/tools/meeting")
def meeting(b: TextIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Notes or a transcript the person pastes. RAJI does not join, listen to or record a call."""
    _gate(db, u, "rjiMeeting")
    return _digest(db, u, b.text, "These are meeting notes. Write: what was discussed (2-4 short lines), then 'Decisions:' with one line each, only if the notes state them. " + KEEP)

@router.post("/rji/tools/document")
def document(b: TextIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _gate(db, u, "rjiDocuments")
    r = _digest(db, u, b.text, "Summarise this document in at most 6 short lines, the most important first. " + KEEP)
    r["words"] = len(b.text.split()); r["truncated"] = len(b.text) > 6000
    return r

class AskIn(BaseModel): q: str = Field(min_length=3, max_length=300)

@router.post("/rji/tools/research")
def research(b: AskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Answers only from the person's own RAJI memory and LoopVib's help pages, and names them. No web browsing."""
    _gate(db, u)
    from .rji_chat import memory_items
    from . import raji_meaning as RM
    from .realtime import feature
    wide = feature(db, u, "rajiMeaning") is True        # my LoopVib notes too, and other words for the same thing
    if wide: notes = RM.find(db, u, b.q)
    else:
        words = {w for w in RM.words(b.q) if len(w) > 2}
        mine = sorted(((len(words & set(RM.words(m.get("text") or ""))), m) for m in memory_items(db, u)), key=lambda x: -x[0])
        notes = [{"id": m.get("id"), "text": (m.get("text") or "")[:400]} for n, m in mine if n > 0][:5]
    told = [n for n in notes if not n.get("private")]      # a private note is shown to its owner and goes no further
    help_ = None
    try:
        from .rji_support import answer_for
        a = answer_for(db, u, b.q, "en", None)
        if a.get("answer") or a.get("title"): help_ = {"title": a.get("title"), "answer": (a.get("answer") or "")[:600], "sources": a.get("sources") or []}
    except Exception: help_ = None
    src = "\n".join(["Your notes:"] + [f"- {n['text']}" for n in told] + (["Help page: " + (help_["answer"] or help_["title"] or "")] if help_ else []))
    out = _write(db, u, "Answer the question using ONLY the notes and help text given. If they do not contain the answer, reply exactly: NOT FOUND. " + KEEP, f"{src}\n\nQuestion: {b.q}") if (told or help_) else None
    text = None if not out or out["text"].strip().upper().startswith("NOT FOUND") else out["text"].strip()[:2000]
    return {"answer": text, "model": out.get("model") if out else None, "yourNotes": notes, "help": help_, "found": bool(notes or help_),
            "note": ("RAJI looked in your own notes, also for other words with the same meaning, and in LoopVib's help pages." if wide else "RAJI looked only in your saved RAJI notes and LoopVib's help pages.") + " It does not browse the web." + ("" if text else " No written answer: read the sources below.")}

@router.get("/rji/tools/video-search")
def video_search(q: str = Query(..., min_length=2, max_length=60), limit: int = Query(10, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Videos by caption and tags, with the same who-can-see rules as search. It does not look inside the pictures or the sound."""
    _gate(db, u, "rjiVideoSearch")
    from .routes_search2 import text_posts
    found = text_posts(db, u, q.strip().lower(), limit, where=(M.Post.media_kind == "video",))[:limit]
    return {"items": [{"id": p.id, "text": (p.text or "")[:160], "authorId": p.author_id, "kind": p.kind, "at": p.at} for p in found],
            "matchedOn": "caption and tags", "note": "Matches the words people wrote on their videos. RAJI does not watch the videos."}

@router.get("/rji/tools")
def tools(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from . import rji_models
    from .realtime import feature
    cfg = rji_models.config(db)
    return {"modelOn": bool(cfg.get("serverOn") or cfg.get("externalOn")), "engine": "one shared RAJI engine",
            "items": [{"id": i, "name": n, "on": (feature(db, u, sw) is True) if sw in BASE["features"] else False, "opens": scr} for i, n, sw, scr in TOOLS]}


# ---- Duet: two people and RAJI in one 1:1 Hush chat. Both must turn it on for that chat; either can turn it off. RAJI never reads the chat:
# it answers only the words the asker sends here, and the app posts the answer into the chat as a labelled RAJI message.
# In a GROUP (features.rjiGroupHelp, OFF, needs rjiDuet) the group's owner or an admin turns it on or off for that group; each member still needs their own RAJI on to ask.
BASE["features"].setdefault("rjiGroupHelp", False); META["rjiGroupHelp"] = ("core", "vibeloop-rji", "medium", ["rji", "rjiTools", "rjiDuet"])
NS = "rji"
class DuetIn(BaseModel): on: bool
class DuetAsk(BaseModel): q: str = Field(min_length=2, max_length=600)

def _duet_conv(db: Session, u: M.User, conv_id: str) -> M.Conv:
    _gate(db, u, "rjiDuet")
    c = db.get(M.Conv, conv_id)
    if not c or u.id not in (c.members or []): raise HTTPException(404, "Chat not found")
    from .more_chat import raji_out
    if raji_out(c): raise HTTPException(409, "This chat is kept private, so RAJI stays out of it")
    if c.group:
        from .realtime import feature
        if feature(db, u, "rjiGroupHelp") is True: return c
    if c.group or len(c.members or []) != 2: raise HTTPException(409, "Duet works in 1:1 chats only")
    return c

def _leads(c: M.Conv, uid: str) -> bool:
    from .routes_groups import settings
    g = settings(c); return uid == g["owner"] or uid in g["admins"]

def _duet_state(db: Session, u: M.User, c: M.Conv) -> dict:
    r = db.get(M.KV, {"ns": NS, "key": f"duet:{c.id}"}); yes = set(((r.value if r else None) or {}).get("yes") or []) & set(c.members or [])
    if c.group:      # on only while the person who turned it on still leads the group
        on = any(_leads(c, x) for x in yes)
        return {"convId": c.id, "group": True, "you": on, "other": on, "active": on, "canChange": _leads(c, u.id),
                "note": "Your group's owner or an admin turns this on. RAJI answers only what a member asks it, and never reads the group's messages."}
    return {"convId": c.id, "you": u.id in yes, "other": any(m in yes for m in c.members if m != u.id), "active": yes == set(c.members),
            "note": "RAJI joins only when both of you turn Duet on for this chat. It answers only what one of you asks it, and never reads your other messages."}

@router.get("/rji/duet/{conv_id}")
def duet_get(conv_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _duet_state(db, u, _duet_conv(db, u, conv_id))

@router.put("/rji/duet/{conv_id}")
def duet_put(conv_id: str, b: DuetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .security import audit
    c = _duet_conv(db, u, conv_id)
    if c.group and not _leads(c, u.id): raise HTTPException(403, "Only the group's owner or an admin can change this")
    row = kv_lock(db, NS, f"duet:{c.id}", {"yes": []})
    yes = set((row.value or {}).get("yes") or []); yes = set() if c.group and not b.on else yes; yes.add(u.id) if b.on else yes.discard(u.id)
    row.value = {"yes": sorted(yes)}; audit(db, u.handle, "rji.duet", f"{c.id} {'on' if b.on else 'off'}"); db.commit()
    return _duet_state(db, u, c)

@router.post("/rji/duet/{conv_id}/ask")
def duet_ask(conv_id: str, b: DuetAsk, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    c = _duet_conv(db, u, conv_id); st = _duet_state(db, u, c)
    if not st["active"]: raise HTTPException(409, "RAJI is not on in this group" if c.group else "Duet is not on for both of you in this chat")
    who = "People in a group are chatting and one of them asks you this. Answer in 1-4 short sentences, for all of them. You" if c.group else "Two people are chatting and one of them asks you this. Answer in 1-4 short sentences, for both of them. You"
    out = _write(db, u, who + " cannot see their chat or their accounts: never invent facts about them. " + KEEP, b.q)
    return {"available": bool(out), "text": out["text"].strip()[:2000] if out else None, "model": out.get("model") if out else None, "label": "RAJI (AI-written)", "stored": False,
            "note": None if out else "RAJI can't answer here right now. Nothing is guessed."}
