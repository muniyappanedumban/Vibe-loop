"""RAJI's plans (page 99: Planning and Conductor). The topics and steps are raji_topics.PLAN and STEPS: one list for the chat, this page and the admin.
rajiPlan       (OFF; needs rji + rjiChat)   a wish becomes a list of steps the person reads and changes: order, take away, add. Making a list does nothing else.
rajiConductor  (OFF; needs rajiPlan)        goes through the list one step at a time: a page the person works on, a first draft, a check of the words, and a post. It can be
               stopped and goes on later where it was. "post" always waits for a yes for exactly the words, the time and the people shown, also when the person's RAJI is on automatic,
               and goes through rji_content.post, so every rule of the person's own posting holds. Money, adverts and safety are never a step RAJI does.
  GET  /raji/plans                          mine, and every step there is
  POST /raji/plans {text, topic?}           the list; without a topic and unsure: {need: "topic", near: [...]}
  PUT  /raji/plans/{id} {steps: [ids]}      changed by the person; what is done stays done
  POST /raji/plans/{id}/next {done?, when?, audience?, yes?, text?, publishAt?}   one step · POST /raji/plans/{id}/stop · DELETE /raji/plans/{id}
KV rji plans:<person>; it goes with the account (erase_extra BY_PERSON "rji") and is in the person's download."""
import copy
from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ai, models as M, raji_topics as T
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .raji_mind_words import mine as lang_of, tr
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["raji-plans"])
BASE["features"].setdefault("rajiPlan", False); META["rajiPlan"] = ("rji", "vibeloop15", "low", ["rji", "rjiChat"])
BASE["features"].setdefault("rajiConductor", False); META["rajiConductor"] = ("rji", "vibeloop15", "normal", ["rji", "rjiChat", "rajiPlan"])
NS, MOST, POSTING_MS = "rji", 20, 120_000
WHO = {"public": "Everybody can see it", "circle": "Only your circle sees it", "quiet": "Only you see it"}
IST = timezone(timedelta(hours=5, minutes=30))

def when_words(at: int | None, g: str = "en") -> str:
    return tr(g, "Now") if not at else tr(g, "{x}, India time", x=f"{datetime.fromtimestamp(at / 1000, IST):{'%A, %d %B %Y, %I:%M %p' if g not in ('hi', 'ta') else '%d.%m.%Y, %H:%M'}}")


def _on(db: Session, u: M.User, key: str, work: bool = False) -> None:
    """work: RAJI does something now, so the person's own switch "chat" counts too. Looking, changing and stopping stay open."""
    from .realtime import feature
    from .rji_ai import gate, on_for
    if not on_for(db, u) or feature(db, u, key) is not True: raise HTTPException(404, "Not available")
    gate(db, u, "chat", count=False, switches=work)

def _row(db: Session, u: M.User) -> M.KV: return kv_lock(db, NS, f"plans:{u.id}", {"items": []})
def _items(r) -> list: return copy.deepcopy(list((r.value or {}).get("items") or [])) if r else []

def _find(items: list, pid: str) -> dict:
    p = next((x for x in items if x["id"] == pid), None)
    if not p: raise HTTPException(404, "Plan not found")
    return p

def _show(db: Session, u: M.User, p: dict) -> dict:
    """The names, pages and switches are read fresh, so a plan made yesterday never opens a part that is closed today."""
    from .realtime import feature
    out, g = [], lang_of(db, u)
    for s in p["steps"]:
        name, line, do, page, need = T.STEPS[s["id"]]; on = all(feature(db, u, k) is True for k in need)
        out.append({**s, "name": tr(g, name), "line": tr(g, line), "do": do, "on": on, "asks": do == "post", **({"open": page} if page and on else {})})
    now = next((s["id"] for s in p["steps"] if s["state"] not in ("done", "skipped")), None)
    return {**p, "steps": out, "now": now, "publishAt": p.get("publishAt"), "audience": p.get("audience") or "public", "whenWords": when_words(p.get("publishAt"), g), "whoWords": tr(g, WHO[p.get("audience") or "public"]), "name": tr(g, T.SAY[p["topic"]]), "helper": tr(g, T.HELP[p["topic"]]), "finished": now is None}


class PlanIn(BaseModel): text: str = Field(min_length=3, max_length=300); topic: str | None = Field(default=None, max_length=20)
class ChangeIn(BaseModel): steps: list[str] = Field(min_length=1, max_length=12)
class NextIn(BaseModel):
    done: bool = False      # a page step: I did it there
    skip: bool = False; yes: bool = False; text: str | None = Field(default=None, max_length=4000)      # the words as the person changed them; yes: post exactly these
    when: str | None = Field(default=None, max_length=60); audience: Literal["public", "circle", "quiet"] | None = None      # step "time": "now", "tomorrow 6 pm"; with a yes the audience that was shown
    publishAt: int | None = Field(default=None, ge=0)      # with a yes: the time that was shown (none: now)


@router.get("/raji/plans")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    _on(db, u, "rajiPlan"); r = db.get(M.KV, (NS, f"plans:{u.id}")); g = lang_of(db, u)
    return {"items": [_show(db, u, p) for p in _items(r)], "topics": {k: tr(g, v) for k, v in T.SAY.items()}, "steps": {k: {"name": tr(g, v[0]), "line": tr(g, v[1])} for k, v in T.STEPS.items()}, "runs": feature(db, u, "rajiConductor") is True}

@router.post("/raji/plans")
def make(b: PlanIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    _on(db, u, "rajiPlan"); wish, secret = mask(" ".join(b.text.split()))
    if secret: raise HTTPException(422, "Please never write a password, PIN, code or card number here. Nothing was kept.")
    if b.topic and b.topic not in T.SAY: raise HTTPException(422, "Pick one of the topics")
    topic = b.topic
    if not topic:
        got = T.topic_answer(db, u, wish)
        if not got or got["kind"] == "unsure": return {"need": "topic", "near": (got or {}).get("topic", {}).get("near") or list(T.SAY)[:10], "topics": {k: tr(lang_of(db, u), v) for k, v in T.SAY.items()}}
        topic = got["topic"]["key"]
    r = _row(db, u); items = _items(r)
    p = {"id": M.nid("rpl"), "wish": wish, "topic": topic, "at": M.now_ms(), "state": "new", "text": None, "steps": [{"id": i, "state": "open"} for i in T.PLAN[topic]]}
    r.value = {"items": [p, *items][:MOST]}; db.commit(); return _show(db, u, p)

@router.put("/raji/plans/{pid}")
def change(pid: str, b: ChangeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiPlan"); r = _row(db, u); items = _items(r); p = _find(items, pid)
    if len(set(b.steps)) != len(b.steps) or any(i not in T.STEPS for i in b.steps): raise HTTPException(422, "Each step once, and only steps of the list")
    if any(s["state"] == "posting" for s in p["steps"]): raise HTTPException(409, tr(lang_of(db, u), "RAJI is posting this now. Wait a moment."))
    was = {s["id"]: s for s in p["steps"]}
    if any(s["state"] == "done" and s["id"] not in b.steps for s in p["steps"]): raise HTTPException(409, "A step that is done stays in the list")
    p["steps"] = [was.get(i) or {"id": i, "state": "open"} for i in b.steps]; r.value = {"items": items}; db.commit(); return _show(db, u, p)

@router.delete("/raji/plans/{pid}")
def drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, f"plans:{u.id}", {"items": []}); r.value = {"items": [x for x in _items(r) if x["id"] != pid]}; db.commit(); return {"ok": True}      # also while the part is off

@router.post("/raji/plans/{pid}/stop")
def stop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _row(db, u); items = _items(r); p = _find(items, pid); p["state"] = "stopped"; r.value = {"items": items}; db.commit(); return _show(db, u, p)


def words_faults(text: str) -> list[str]:
    """Fixed checks on the words, no guess about what is good: empty, too long, a secret, and what the posting rules of the job board and the shop refuse too."""
    from .job_board import _clean
    from .rji_chat import NOT_KEPT
    t = (text or "").strip()
    if not t: return ["There are no words yet."]
    out = ["It is longer than 2,200 letters."] if len(t) > 2200 else []
    if NOT_KEPT.search(t): out.append("It holds a password, PIN, code or card number.")
    if "[" in t and "]" in t: out.append("There is still a [place to fill in].")
    try: _clean(t)
    except HTTPException as e: out.append(str(e.detail))
    return out

def _draft(db: Session, u: M.User, p: dict) -> dict:
    from .rji_ai import gate
    from .rji_content import _lang_for, draft
    g = gate(db, u, "chat"); d = draft(db, u, g["tier"], "promo" if p["topic"] == "advert" else "caption", p["wish"], _lang_for(db, u, p["wish"], None))
    return {"was": p["text"], "text": d["text"], "note": "Built from your own words only. Change it as you like." if d["source"] == "rules" else "A draft by RAJI. Change it as you like."}

@router.post("/raji/plans/{pid}/next")
def go_on(pid: str, b: NextIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """One step for one tap. What comes back says what RAJI did, or what it waits for."""
    from .realtime import feature
    _on(db, u, "rajiPlan"); _on(db, u, "rajiConductor", True); g = lang_of(db, u); r = _row(db, u); items = _items(r); p = _find(items, pid)
    s = next((x for x in p["steps"] if x["state"] not in ("done", "skipped")), None)
    if not s: raise HTTPException(409, "This plan is finished")
    if b.text is not None: p["text"] = b.text.strip()
    name, _, do, page, need = T.STEPS[s["id"]]; on = all(feature(db, u, k) is True for k in need); p["state"], note = "running", None
    if s["state"] == "posting":
        if M.now_ms() - int(s.get("at") or 0) < POSTING_MS: raise HTTPException(409, tr(lang_of(db, u), "RAJI is posting this now. Wait a moment."))
        s["state"] = "unclear"      # the server stopped in between: never posted a second time by itself
        if db.get(M.Post, _post_id(p)): s["state"], s["post"], note = "done", _post_id(p), tr(g, "Posted.")      # it did go out
    if s["state"] == "done": pass
    elif b.skip: s["state"] = "skipped"
    elif s["state"] == "unclear" and not b.yes: note = tr(g, "I can't tell whether this was posted. Look at your profile first. Tap Yes to post it now, or skip the step. {ask}", ask=_asks(p, g))
    elif not on: note = tr(g, "{x} isn't open for you yet. Skip it, or stop here and go on later.", x=tr(g, name))
    elif do == "page":
        if b.done: s["state"] = "done"
        else: s["state"] = "waiting"; note = tr(g, "Do this on its page, then come back and tap Done.")
    elif do == "time": s["state"], note = _time(db, u, p, b, g)
    elif do == "write": 
        r.value = {"items": items}; db.commit(); d = _draft(db, u, p); db.commit()      # nothing is locked while RAJI writes: stop, remove and change go on working
        r = _row(db, u); items = _items(r); p = _find(items, pid); s = next((x for x in p["steps"] if x["state"] not in ("done", "skipped")), None)
        if not s or s["id"] not in ("write", "advert_words") or p["state"] == "stopped" or b.text is None and p["text"] != d["was"]: db.commit(); return {**_show(db, u, p), "note": tr(g, "The plan was changed or stopped in the meantime. Look at it again.")}
        p["text"], note, s["state"] = d["text"], tr(g, d["note"]), "done"
    elif do == "check":
        bad = words_faults(p.get("text") or ""); s["state"], s["found"] = ("waiting", bad) if bad else ("done", [])
        note = " ".join(tr(g, x) for x in bad) if bad else tr(g, "Nothing to change was found by the fixed checks. Read it once yourself.")
    elif do == "post":
        if words_faults(p.get("text") or ""): s["state"] = "waiting"; note = " ".join(tr(g, x) for x in words_faults(p.get("text") or ""))
        elif late(p): p["publishAt"] = None; s["state"] = "waiting"; note = tr(g, "The time you chose has passed. {ask}", ask=_asks(p, g))
        elif not b.yes or b.text is None or b.publishAt != p.get("publishAt") or (b.audience or "public") != (p.get("audience") or "public"): s["state"] = "waiting"; note = _asks(p, g)
        else: return _post(db, u, r, items, p, s)
    r.value = {"items": items}; db.commit(); return {**_show(db, u, p), "note": note}

def _post_id(p: dict) -> str: return f"p_{p['id']}"[:40]      # one plan, one post: asked a second time the server gives the first one back
def late(p: dict) -> bool: return bool(p.get("publishAt")) and p["publishAt"] < M.now_ms() + 60_000
def _asks(p: dict, g: str = "en") -> str: return tr(g, "Shall I post exactly these words as you? When: {when}. {who}.", when=when_words(p.get("publishAt"), g), who=tr(g, WHO[p.get("audience") or "public"]))

def _time(db: Session, u: M.User, p: dict, b, g: str = "en") -> tuple[str, str]:
    """When and for whom, said by the person. Kept on the plan, shown again in the yes and passed on with the post."""
    from .routes_schedule import check_publish_at
    from .rji_auto import parse_when
    if b.when is None and not b.done: return "waiting", tr(g, "When should it go out, and who may see it? For example: now, or tomorrow 6 pm.")
    t = (b.when or "now").strip(); at = None
    if t.lower() not in ("", "now", "abhi", "ippo", "अभी", "இப்போது", "இப்போ"):
        if not (at := parse_when(t, M.now_ms(), True)): return "waiting", tr(g, "I could not read that time. Write it like: tomorrow 6 pm.")
        try: at = check_publish_at(db, u, at)
        except HTTPException as e: return "waiting", str(e.detail)
    p["publishAt"], p["audience"] = at, b.audience or p.get("audience") or "public"
    return "done", f"{when_words(at, g)}. {tr(g, WHO[p['audience']])}."

def _post(db: Session, u: M.User, r: M.KV, items: list, p: dict, s: dict) -> dict:
    """Marked first and saved, then posted: two taps or a server that stops can't post it twice."""
    from .rji_content import PostDraftIn, post
    when = p.get("publishAt"); s["state"], s["at"] = "posting", M.now_ms(); r.value = {"items": items}; db.commit()
    try: got = post(PostDraftIn(id=_post_id(p), text=p["text"], audience=p.get("audience") or "public", publishAt=p.get("publishAt"), confirm=True), u, db)
    except HTTPException as e: end, back = ("waiting", None), e; db.rollback()
    else: end, back = ("done", (got.get("post") or {}).get("id")), None
    r = _row(db, u); items = _items(r); p = next((x for x in items if x["id"] == p["id"]), None)
    if p:
        for x in p["steps"]:
            if x["id"] == s["id"]: x["state"] = end[0]; x.update({"post": end[1]} if end[1] else {})
        r.value = {"items": items}
    audit(db, u.handle, "raji.plan.post", f"{s['id']} {end[0]}"); db.commit()
    if back: raise back
    said = tr(lang_of(db, u), "Planned. It goes out by itself at the time you chose." if when else "Posted.")
    return {**_show(db, u, p), "note": said} if p else {"finished": True, "note": said}
