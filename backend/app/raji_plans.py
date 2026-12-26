"""RAJI's plans (page 99: Planning and Conductor). The topics and steps are raji_topics.PLAN and STEPS: one list for the chat, this page and the admin.
rajiPlan       (OFF; needs rji + rjiChat)   a wish becomes a list of steps the person reads and changes: order, take away, add. Making a list does nothing else.
rajiConductor  (OFF; needs rajiPlan)        goes through the list one step at a time: a page the person works on, a first draft, a check of the words, and a post. It can be
               stopped and goes on later where it was. "post" always waits for a yes for exactly the words shown, also when the person's RAJI is on automatic,
               and goes through rji_content.post, so every rule of the person's own posting holds. Money, adverts and safety are never a step RAJI does.
  GET  /raji/plans                          mine, and every step there is
  POST /raji/plans {text, topic?}           the list; without a topic and unsure: {need: "topic", near: [...]}
  PUT  /raji/plans/{id} {steps: [ids]}      changed by the person; what is done stays done
  POST /raji/plans/{id}/next {done?, yes?, text?}   one step · POST /raji/plans/{id}/stop · DELETE /raji/plans/{id}
KV rji plans:<person>; it goes with the account (erase_extra BY_PERSON "rji") and is in the person's download."""
import copy
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ai, models as M, raji_topics as T
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["raji-plans"])
BASE["features"].setdefault("rajiPlan", False); META["rajiPlan"] = ("rji", "vibeloop15", "low", ["rji", "rjiChat"])
BASE["features"].setdefault("rajiConductor", False); META["rajiConductor"] = ("rji", "vibeloop15", "normal", ["rji", "rjiChat", "rajiPlan"])
NS, MOST, POSTING_MS = "rji", 20, 120_000


def _on(db: Session, u: M.User, key: str) -> None:
    from .realtime import feature
    from .rji_ai import gate, on_for
    if not on_for(db, u) or feature(db, u, key) is not True: raise HTTPException(404, "Not available")
    gate(db, u, "chat", count=False, switches=False)

def _row(db: Session, u: M.User) -> M.KV: return kv_lock(db, NS, f"plans:{u.id}", {"items": []})
def _items(r) -> list: return copy.deepcopy(list((r.value or {}).get("items") or [])) if r else []

def _find(items: list, pid: str) -> dict:
    p = next((x for x in items if x["id"] == pid), None)
    if not p: raise HTTPException(404, "Plan not found")
    return p

def _show(db: Session, u: M.User, p: dict) -> dict:
    """The names, pages and switches are read fresh, so a plan made yesterday never opens a part that is closed today."""
    from .realtime import feature
    out = []
    for s in p["steps"]:
        name, line, do, page, need = T.STEPS[s["id"]]; on = all(feature(db, u, k) is True for k in need)
        out.append({**s, "name": name, "line": line, "do": do, "on": on, "asks": do == "post", **({"open": page} if page and on else {})})
    now = next((s["id"] for s in p["steps"] if s["state"] not in ("done", "skipped")), None)
    return {**p, "steps": out, "now": now, "name": T.SAY[p["topic"]], "helper": T.HELP[p["topic"]], "finished": now is None}


class PlanIn(BaseModel): text: str = Field(min_length=3, max_length=300); topic: str | None = Field(default=None, max_length=20)
class ChangeIn(BaseModel): steps: list[str] = Field(min_length=1, max_length=12)
class NextIn(BaseModel):
    done: bool = False      # a page step: I did it there
    skip: bool = False; yes: bool = False; text: str | None = Field(default=None, max_length=4000)      # the words as the person changed them; yes: post exactly these


@router.get("/raji/plans")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    _on(db, u, "rajiPlan"); r = db.get(M.KV, (NS, f"plans:{u.id}"))
    return {"items": [_show(db, u, p) for p in _items(r)], "topics": T.SAY, "steps": {k: {"name": v[0], "line": v[1]} for k, v in T.STEPS.items()}, "runs": feature(db, u, "rajiConductor") is True}

@router.post("/raji/plans")
def make(b: PlanIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    _on(db, u, "rajiPlan"); wish, secret = mask(" ".join(b.text.split()))
    if secret: raise HTTPException(422, "Please never write a password, PIN, code or card number here. Nothing was kept.")
    if b.topic and b.topic not in T.SAY: raise HTTPException(422, "Pick one of the topics")
    topic = b.topic
    if not topic:
        got = T.topic_answer(db, u, wish)
        if not got or got["kind"] == "unsure": return {"need": "topic", "near": (got or {}).get("topic", {}).get("near") or list(T.SAY)[:10], "topics": T.SAY}
        topic = got["topic"]["key"]
    r = _row(db, u); items = _items(r)
    p = {"id": M.nid("rpl"), "wish": wish, "topic": topic, "at": M.now_ms(), "state": "new", "text": None, "steps": [{"id": i, "state": "open"} for i in T.PLAN[topic]]}
    r.value = {"items": [p, *items][:MOST]}; db.commit(); return _show(db, u, p)

@router.put("/raji/plans/{pid}")
def change(pid: str, b: ChangeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "rajiPlan"); r = _row(db, u); items = _items(r); p = _find(items, pid)
    if len(set(b.steps)) != len(b.steps) or any(i not in T.STEPS for i in b.steps): raise HTTPException(422, "Each step once, and only steps of the list")
    if any(s["state"] == "posting" for s in p["steps"]): raise HTTPException(409, "RAJI is posting this now. Wait a moment.")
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
    g = gate(db, u, "chat", switches=False); d = draft(db, u, g["tier"], "promo" if p["topic"] == "advert" else "caption", p["wish"], _lang_for(db, u, p["wish"], None))
    return {"text": d["text"], "note": "Built from your own words only. Change it as you like." if d["source"] == "rules" else "A draft by RAJI. Change it as you like."}

@router.post("/raji/plans/{pid}/next")
def go_on(pid: str, b: NextIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """One step for one tap. What comes back says what RAJI did, or what it waits for."""
    from .realtime import feature
    _on(db, u, "rajiPlan"); _on(db, u, "rajiConductor"); r = _row(db, u); items = _items(r); p = _find(items, pid)
    s = next((x for x in p["steps"] if x["state"] not in ("done", "skipped")), None)
    if not s: raise HTTPException(409, "This plan is finished")
    if b.text is not None: p["text"] = b.text.strip()
    name, _, do, page, need = T.STEPS[s["id"]]; on = all(feature(db, u, k) is True for k in need); p["state"], note = "running", None
    if s["state"] == "posting":
        if M.now_ms() - int(s.get("at") or 0) < POSTING_MS: raise HTTPException(409, "RAJI is posting this now. Wait a moment.")
        s["state"] = "unclear"      # the server stopped in between: never posted a second time by itself
    if b.skip: s["state"] = "skipped"
    elif s["state"] == "unclear" and not b.yes: note = "I can't tell whether this was posted. Look at your profile first. Tap Yes to post it again, or skip the step."
    elif not on: note = f"{name} isn't open for you yet. Skip it, or stop here and go on later."
    elif do == "page":
        if b.done: s["state"] = "done"
        else: s["state"] = "waiting"; note = "Do this on its page, then come back and tap Done."
    elif do == "write": d = _draft(db, u, p); p["text"], note, s["state"] = d["text"], d["note"], "done"
    elif do == "check":
        bad = words_faults(p.get("text") or ""); s["state"], s["found"] = ("waiting", bad) if bad else ("done", [])
        note = " ".join(bad) if bad else "Nothing to change was found by the fixed checks. Read it once yourself."
    elif do == "post":
        if words_faults(p.get("text") or ""): s["state"] = "waiting"; note = " ".join(words_faults(p.get("text") or ""))
        elif not b.yes or b.text is None: s["state"] = "waiting"; note = "Shall I post exactly these words as you? Everybody who may see your posts sees it."
        else: return _post(db, u, r, items, p, s)
    r.value = {"items": items}; db.commit(); return {**_show(db, u, p), "note": note}

def _post(db: Session, u: M.User, r: M.KV, items: list, p: dict, s: dict) -> dict:
    """Marked first and saved, then posted: two taps or a server that stops can't post it twice."""
    from .rji_content import PostDraftIn, post
    s["state"], s["at"] = "posting", M.now_ms(); r.value = {"items": items}; db.commit()
    try: got = post(PostDraftIn(text=p["text"], confirm=True), u, db)
    except HTTPException as e: end, back = ("waiting", None), e; db.rollback()
    else: end, back = ("done", (got.get("post") or {}).get("id")), None
    r = _row(db, u); items = _items(r); p = next((x for x in items if x["id"] == p["id"]), None)
    if p:
        for x in p["steps"]:
            if x["id"] == s["id"]: x["state"] = end[0]; x.update({"post": end[1]} if end[1] else {})
        r.value = {"items": items}
    audit(db, u.handle, "raji.plan.post", f"{s['id']} {end[0]}"); db.commit()
    if back: raise back
    return {**_show(db, u, p), "note": "Posted."} if p else {"finished": True, "note": "Posted."}
