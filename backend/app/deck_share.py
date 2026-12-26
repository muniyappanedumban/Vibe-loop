"""Study cards to share (features.deckShare, OFF; owner yes 26 Dec 2026). Extends the study cards that exist (flashcards.py): a person gives a copy of one subject a name, sends it
in a chat, and whoever gets it takes the cards into their own study cards. Each of them learns at their own pace: how well anybody knows a card stays private, as before.
  GET|POST /me/decks · GET /decks?q= · GET|DELETE /decks/{id} · POST /decks/{id}/take · POST /decks/{id}/open {on}
  Staff: GET|PUT /admin/decks/settings {review, teachersOnly} · GET /admin/decks?state= · POST /admin/decks/{id} {ok, note}
A deck for everybody: a teacher our staff checked (teacherCheck) opens it at once, everybody else's waits for a yes of our staff while `review` is on, or can't be opened with `teachersOnly`.
A daily limit (limits.studyDay) keeps the learning short; it counts only while this part is on.
KV deck {id} {by, title, subject, cards[{f,b}], n, got, at, state, public, note}; decktake {id}:{uid} {at}; deckcfg cfg; studyday {uid}."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import flashcards as F, models as M, near_base as N
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, TAKE, CFG, DAY = "deckShare", "deck", "decktake", "deckcfg", "studyday"
LETTERS, LOOK = 120_000, 3      # all words of one deck; how many cards a person sees before they take it
router = APIRouter(tags=["study"])


def cfg(db: Session) -> dict: v = N.get(db, CFG, "cfg"); return {"review": v.get("review", True) is True, "teachersOnly": v.get("teachersOnly") is True}
def _on(db: Session, u: M.User) -> None: N.need(db, u, "flashcards"); N.need(db, u, KEY)
def one(c: dict) -> tuple[str, str]: return N.norm(c.get("f", c.get("front"))), N.norm(c.get("b", c.get("back")))

def is_teacher(db: Session, u: M.User) -> bool:
    from . import teacher_check as T
    return T.on(db, u) and u.id in (T.checked(db, [u.id], "glow") | T.checked(db, [u.id], "hush"))

def spend(db: Session, u: M.User) -> None:
    """One answer more today (from flashcards.review). Nothing while this part is off for the person."""
    from .feature_center import may
    if may(db, u, KEY): N.once_more(db, DAY, u.id, N.count(db, u, "limits.studyDay", 300, 10, 5000), "That is enough for today. Your cards wait for you tomorrow")

def _get(db: Session, u: M.User, i: str) -> dict:
    from .leaving import blocked_between, gone_for
    v = N.get(db, NS, i)
    if not v or v["by"] != u.id and (v["state"] == "off" or gone_for(u, db.get(M.User, v["by"])) or blocked_between(db, u.id, v["by"])): raise HTTPException(404, "These cards are not here any more")
    return v

def _j(db: Session, u: M.User, i: str, v: dict, full: bool = False) -> dict:
    mine = v["by"] == u.id; out = {"id": i, **{k: v[k] for k in ("title", "subject", "n", "got", "at", "public")}, "by": N.person(db, v["by"]), "mine": mine, "state": v["state"] if mine else "open", "note": v.get("note") if mine else None}
    if full:
        have = {one(c) for c in F.deck(db, u.id)}
        out |= {"look": [{"front": c["f"], "back": c["b"]} for c in v["cards"][:LOOK]], "have": sum(one(c) in have for c in v["cards"])}
    return out

class DeckIn(BaseModel): subject: str = Field(min_length=1, max_length=40); title: str = Field(min_length=2, max_length=40); id: str | None = Field(None, max_length=40)      # id: the same deck again, with the cards of today

@router.get("/me/decks")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = cfg(db); n: dict[str, int] = {}
    for x in F.deck(db, u.id): n[x["subject"]] = n.get(x["subject"], 0) + 1
    return {"items": [_j(db, u, r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string() == u.id).order_by(kv_ms("at").desc()).limit(100))], "subjects": [{"name": k, "n": n[k]} for k in sorted(n)],
            "most": N.count(db, u, "limits.deckCards", 200, 5, 1000), "open": is_teacher(db, u) or not c["teachersOnly"], "waits": c["review"] and not is_teacher(db, u)}

@router.post("/me/decks")
def share(b: DeckIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); title, subject = N.words(b.title, 2), F.subject_of(b.subject)
    cards = [{"f": c["front"], "b": c["back"]} for c in F.deck(db, u.id) if c["subject"].lower() == subject.lower()]
    if not cards: raise HTTPException(409, "There are no cards with this subject yet")
    if len(cards) > (most := N.count(db, u, "limits.deckCards", 200, 5, 1000)): raise HTTPException(409, f"Up to {most} cards can be shared together. Give some of them another subject first")
    text = "\n".join([title, *(x for c in cards for x in (c["f"], c["b"]))])
    if len(text) > LETTERS: raise HTTPException(409, "These cards have too many words to share together. Give some of them another subject first")
    from .safety_rules import check
    check(db, u, "glow", text, [], "post")
    if b.id:
        r = kv_lock(db, NS, b.id, {}); v = dict(r.value or {})
        if not v or v["by"] != u.id: db.rollback(); raise HTTPException(404, "Not found")
        same = v["cards"] == cards and v["title"] == title; wait = v["public"] and not same and cfg(db)["review"] and not is_teacher(db, u)      # other words than the ones our staff said yes to
        r.value = {**v, "title": title, "subject": subject, "cards": cards, "n": len(cards), "at": M.now_ms(), **({"public": False, "state": "wait"} if wait else {})}; db.commit(); return _j(db, u, b.id, r.value, True)
    if len(N.rows(db, NS, "by", u.id, 500)) >= (most := N.count(db, u, "limits.deckEach", 30, 1, 300)): raise HTTPException(409, f"You can share {most} sets of cards. Take one away first")
    i = M.nid("dk"); v = {"by": u.id, "title": title, "subject": subject, "cards": cards, "n": len(cards), "got": 0, "at": M.now_ms(), "state": "open", "public": False, "note": None}
    db.add(M.KV(ns=NS, key=i, value=v)); audit(db, u.handle, "deck.shared", i); db.commit(); return _j(db, u, i, v, True)

@router.get("/decks")
def everybody(q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The decks for everybody. Those of checked teachers carry the mark of the teacher check."""
    from .leaving import blocked_between, gone_for
    _on(db, u); s = select(M.KV).where(M.KV.ns == NS, M.KV.value["public"].as_boolean().is_(True), M.KV.value["state"].as_string() == "open")
    if q.strip(): s = s.where(M.KV.value["title"].as_string().icontains(q.strip(), autoescape=True))
    out = [_j(db, u, r.key, r.value) for r in db.scalars(s.order_by(kv_ms("at").desc()).limit(60)) if r.value["by"] == u.id or not gone_for(u, db.get(M.User, r.value["by"])) and not blocked_between(db, u.id, r.value["by"])]
    from .teacher_check import mark
    mark(db, u, [x["by"] for x in out if x["by"]], "glow"); return {"items": out}

@router.get("/decks/{i}")
def look(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); d = _j(db, u, i, _get(db, u, i), True)
    from .teacher_check import mark
    mark(db, u, [d["by"]] if d["by"] else [], "glow"); return d

@router.post("/decks/{i}/take")
def take(i: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Into the person's own study cards: only those they don't have yet, each one new for them. Nothing of the maker's learning comes along."""
    _on(db, u); v = _get(db, u, i); r = kv_lock(db, F.NS, u.id); cards = list((r.value or {}).get("cards") or []); have = {one(c) for c in cards}; now = M.now_ms(); new = []
    for c in v["cards"]:
        if one(c) in have: continue
        have.add(one(c)); new.append({"id": "fc_" + M.nid("x").split("_")[-1], "front": c["f"], "back": c["b"], "subject": F.subject_of(v["title"]), "box": 0, "due": now, "at": now, "reviews": []})
    if len(cards) + len(new) > F.MOST: db.rollback(); raise HTTPException(409, f"You can keep up to {F.MOST} cards. Delete some first")
    r.value = {"cards": [*cards, *new]}
    if v["by"] != u.id:
        if insert_once(db, M.KV, ns=TAKE, key=f"{i}:{u.id}", value={"at": now}): d = kv_lock(db, NS, i, {}); d.value = {**d.value, "got": d.value.get("got", 0) + 1}
    db.commit(); return {"added": len(new), "had": v["n"] - len(new), "subject": F.subject_of(v["title"])}

class OpenIn(BaseModel): on: bool

@router.post("/decks/{i}/open")
def open_to_all(i: str, b: OpenIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); c, t = cfg(db), is_teacher(db, u); r = kv_lock(db, NS, i, {}); v = dict(r.value or {})
    if not v or v["by"] != u.id: db.rollback(); raise HTTPException(404, "Not found")
    if b.on and v["state"] == "off": db.rollback(); raise HTTPException(409, "These cards were not allowed for everybody")
    if b.on and c["teachersOnly"] and not t: db.rollback(); raise HTTPException(403, "Only teachers our team has checked can share with everybody")
    r.value = {**v, "public": b.on and (t or not c["review"] or v["public"]), "state": v["state"] if v["state"] == "off" else "wait" if b.on and c["review"] and not t and not v["public"] else "open"}; db.commit(); return _j(db, u, i, r.value)

@router.delete("/decks/{i}")
def take_away(i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The deck goes; whoever took its cards keeps their own copy, and the page says so before."""
    v = N.get(db, NS, i)
    if not v or v["by"] != u.id: raise HTTPException(404, "Not found")
    db.execute(delete(M.KV).where(M.KV.ns == TAKE, M.KV.key.startswith(f"{i}:", autoescape=True))); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == i)); db.commit(); return {"ok": True}


# ---------------------------------------------------------------- staff
class CfgIn(BaseModel): review: bool; teachersOnly: bool; reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/decks/settings")
def settings(a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)): return cfg(db)

@router.put("/admin/decks/settings")
def set_settings(b: CfgIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    kv_put(db, CFG, "cfg", {"review": b.review, "teachersOnly": b.teachersOnly}); audit(db, a.handle, "decks.settings", b.reason); db.commit(); return cfg(db)

@router.get("/admin/decks")
def admin_list(state: str = Query("wait", pattern="^(wait|open|off)$"), a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    """`open`: only those for everybody. A deck that goes from friend to friend is private; staff see one of those only when somebody reports it."""
    from .routes_addons import who
    s = select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state)
    if state == "open": s = s.where(M.KV.value["public"].as_boolean().is_(True))
    return {"items": [{"id": r.key, "by": who(db, r.value["by"]), **{k: r.value.get(k) for k in ("title", "subject", "n", "got", "at", "state", "public", "note", "cards")}} for r in db.scalars(s.order_by(kv_ms("at").desc()).limit(100))]}

class DecideIn(BaseModel): ok: bool; note: str = Field(min_length=3, max_length=200)

@router.post("/admin/decks/{i}")
def decide(i: str, b: DecideIn, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, i[:40], {})
    if not r.value: db.rollback(); raise HTTPException(404, "Not found")
    v = r.value = {**r.value, "state": "open" if b.ok else "off", "public": b.ok, "note": b.note}; audit(db, a.handle, "decks.decided", f"{i} {'yes' if b.ok else 'no'}: {b.note}"); db.commit()
    N.tell(v["by"], "Your study cards are open for everybody" if b.ok else "Your study cards were not allowed", b.note, "StudyDecks", {"id": i}); return {"state": v["state"]}

def _report_target():
    from .routes_speakup import register_target
    def info(db, i): v = N.get(db, NS, i); return {"label": f"Study cards: {v['title']}", "userId": v["by"], "hidden": v["state"] == "off"} if v else None
    def visible(db, u, i):
        try: return bool(_get(db, u, i))
        except HTTPException: return False
    def remove(db, i):
        r = kv_lock(db, NS, i[:40], {})
        if not r.value: return None
        r.value = {**r.value, "state": "off", "public": False, "note": "Taken down after a report"}; return f"took down the study cards {i}"
    register_target("deck", others_only=True, keep=True, info=info, visible=visible, remove=remove)
_report_target()
