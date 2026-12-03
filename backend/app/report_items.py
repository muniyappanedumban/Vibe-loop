"""What people write for others and no module reports itself: Hood messages, live comments, briefs and the add-ons. Through Speak Up, so it lands in the staff queue that exists.
One target type, "item", with the id "<key>:<id>" (ITEMS below); the app's WithReport sends it. A question of the Ask Box is its own type: it can be anonymous.
Who may report: anybody but the writer who may see it. What went to one person (a request, a card, a note) only that person, also after blocking the writer."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .addons import (routes_addons_b2 as B2, routes_addons_b3 as B3, routes_addons_b4 as B4, routes_addons_b5 as B5, routes_addons_b10 as B10, routes_addons_b11 as B11,
                     routes_addons_b12 as B12, routes_addons_b13 as B13)
from .leaving import blocked_between
from .marketplace import Application, Brief
from .routes_live import LiveComment
from .routes_speakup import register_target

GONE = "Removed"

def _hood(db, u, m):
    ch = db.get(M.TownChannel, m.channel_id); return bool(ch) and db.get(M.TownMember, (ch.town_id, u.id)) is not None
def _live(db, u, c):
    from .routes_live import _get, _may_watch
    _may_watch(db, _get(db, c.live_id), u); return True
def to(*cols): return lambda db, u, x: u.id in [getattr(x, c) for c in cols]                          # went to these people only
def of(model, col, owner): return lambda db, u, x: getattr(db.get(model, getattr(x, col)), owner, None) == u.id      # went to whoever runs it
def opens(f): return lambda db, u, x: bool(f(db, x.id, u))                                            # the module's own rule (404 = no)
def _board(db, u, b): return b.public
def _thanks(db, u, t): return t.status == "approved" or t.subject_id == u.id
def _note(db, u, n): return u.id in (lambda m: (m.mentor_id, m.mentee_id) if m else ())(db.get(B4.B4Mentorship, n.mentorship_id))
def _goal(db, u, g):
    from .adult import may_meet
    return may_meet(db, u, db.get(M.User, g.user_id))
def _bucket(db, u, i): return not B11.hidden_from(db, u, i.user_id)
def _open_brief(db, u, b): return b.status != "draft"

# key: (what staff read, model, the writer's column, the columns with words or pictures, who may see it, the columns that are emptied instead of deleting the row)
_D, _ALL = None, None
ITEMS: dict = {
    "hoodmsg": ("Hood message", M.TownMessage, "sender", "text", _hood, _D),
    "livecomment": ("Live comment", LiveComment, "user_id", "text", _live, _D),
    "brief": ("Brief", Brief, "owner_id", "title body", _open_brief, _D), "pitch": ("Application to a brief", Application, "creator_id", "pitch", of(Brief, "brief_id", "owner_id"), "pitch"),
    "entry": ("Challenge entry", B2.ChallengeEntry, "user_id", "text media_url", _ALL, _D), "duel": ("Hot Take", B2.Duel, "author_id", "statement side_a side_b", opens(B2.get_duel), _D),
    "take": ("Hot Take argument", B2.DuelTake, "user_id", "argument", _ALL, _D),
    "skill": ("Skill Swap", B3.SkillListing, "user_id", "teach learn note", _ALL, _D), "swap": ("Skill Swap request", B3.SwapRequest, "from_id", "message", to("to_id"), "message"),
    "askreply": ("Ask Box answer", B3.AskQuestion, "owner_id", "answer", lambda db, u, q: bool(q.answer), "answer"), "goal": ("Goal", B3.Goal, "user_id", "title why steps", _goal, _D),
    "photo": ("Photo Prompt", B4.B4PhotoEntry, "user_id", "caption media_url", _ALL, _D), "mentor": ("Mentor profile", B4.B4MentorProfile, "user_id", "topic bio", _ALL, _D),
    "mentoring": ("Mentor request", B4.B4Mentorship, "mentee_id", "note", to("mentor_id"), "note"), "mentornote": ("Session note", B4.B4MentorNote, "user_id", "text", _note, _D),
    "gem": ("Hidden Gem", B4.B4Gem, "user_id", "name area why", _ALL, _D), "recipe": ("Recipe", B4.B4Recipe, "user_id", "title ingredients steps", _ALL, _D),
    "book": ("Book review", B4.B4Book, "user_id", "title author review", _ALL, _D), "meetup": ("Meetup", B4.B4Meetup, "host_id", "title place note", opens(B4.open_meetup), _D),
    "thanks": ("Thank-you story", B5.Thanks, "author_id", "text", _thanks, _D), "mission": ("Fan Mission", B5.Mission, "creator_id", "title detail", _ALL, _D),
    "proof": ("Fan Mission proof", B5.MissionClaim, "fan_id", "proof", of(B5.Mission, "mission_id", "creator_id"), "proof"),
    "board": ("Moodboard", B5.Moodboard, "owner_id", "name", _board, _D), "lockpoll": ("Time-Lock Poll", B5.LockPoll, "creator_id", "question options", _ALL, _D),
    "relay": ("Relay", B10.B10Relay, "owner_id", "title", opens(B10.get_relay), _D), "relayline": ("Relay line", B10.B10RelayLink, "user_id", "line", lambda db, u, x: bool(B10.get_relay(db, x.relay_id, u)), "line"),
    "poll": ("Creator poll", B10.B10PollQuestion, "creator_id", "question options outcome", opens(B10.get_poll), _D),
    "card": ("Compliment Card", B10.B10Card, "from_id", "message", lambda db, u, c: c.status == "shown" or c.to_id == u.id, _D), "countdown": ("Countdown", B10.B10Countdown, "owner_id", "title", opens(B10.get_cd), _D),
    "pin": ("Link pin", B11.B11Pin, "user_id", "title url note", opens(B11.get_pin), _D), "truths": ("Two Truths", B11.B11TruthGame, "author_id", "statements", opens(B11.get_game), _D),
    "bucket": ("Bucket list", B11.B11BucketItem, "user_id", "text photo_url", _bucket, _D), "throwback": ("Throwback", B11.B11ThrowbackEntry, "user_id", "caption", _bucket, _D),
    "shoutout": ("Shoutout request", B11.B11Shoutout, "from_id", "note", to("to_id"), "note"),
    "fit": ("Fit Check", B12.B12Fit, "user_id", "caption media_url", opens(B12.get_fit), _D), "note": ("Study note", B12.B12Note, "user_id", "title text", opens(B12.get_note), _D),
    "pet": ("Pet", B12.B12Pet, "owner_id", "name bio media_url", opens(B12.get_pet), _D), "doodle": ("Doodle", B12.B12Doodle, "user_id", "caption media_url", _ALL, _D),
    "congrats": ("Congratulations", B12.B12Congrats, "user_id", "note", of(B12.B12Milestone, "milestone_id", "user_id"), _D),
    "question": ("Question", B13.B13Question, "user_id", "title body", opens(B13.get_question), _D), "answer": ("Answer", B13.B13Answer, "user_id", "text", lambda db, u, a: bool(B13.get_answer(db, a.id, u)), _D),
    "guide": ("City guide", B13.B13Guide, "user_id", "title blurb stops", opens(B13.get_guide), _D),
    "langreq": ("Language request", B13.B13LangRequest, "from_id", "message", to("to_id"), "message"), "need": ("Volunteer post", B13.B13Need, "user_id", "title place details", opens(B13.get_need), _D),
    "signup": ("Volunteer sign-up", B13.B13Signup, "user_id", "note", of(B13.B13Need, "need_id", "user_id"), "note"),
}
PRIVATE = {"pitch", "swap", "mentoring", "mentornote", "proof", "shoutout", "congrats", "langreq", "signup"}      # still there for whoever got it after a block

def _find(db: Session, i: str):
    k, _, x = (i or "").partition(":"); it = ITEMS.get(k)
    return (k, it, db.get(it[1], x)) if it and x else (k, it, None)
def _words(v) -> str:
    if isinstance(v, dict): v = list(v.values())
    return " / ".join(w for a in v if (w := _words(a))) if isinstance(v, list) else v.strip() if isinstance(v, str) else ""
def info(db: Session, i: str) -> dict | None:
    k, it, x = _find(db, i)
    if not x: return None
    words = [_words(getattr(x, c)) for c in it[3].split()]
    if k == "board": words += [_words([p.note, p.media_url]) for p in db.scalars(select(B5.MoodPin).where(B5.MoodPin.board_id == x.id).order_by(B5.MoodPin.at.desc()).limit(20))]
    return {"label": f"{it[0]}: {', '.join(w for w in words if w)}"[:700], "userId": getattr(x, it[2])}
def visible(db: Session, u: M.User, i: str) -> bool:
    k, it, x = _find(db, i)
    if not x or (w := getattr(x, it[2])) == u.id: return False
    if k not in PRIVATE and not (k == "card" and x.to_id == u.id) and blocked_between(db, u.id, w): return False
    try: return it[4] is None or bool(it[4](db, u, x))
    except HTTPException: return False
def remove(db: Session, i: str) -> str | None:
    k, it, x = _find(db, i)
    if not x: return None
    if it[5]: setattr(x, it[5], GONE)                # somebody else's request, list or points hang on the row
    elif k == "brief":
        from .marketplace import take_down; take_down(db, x, "It was reported and goes against our rules")
    else:
        if k == "answer" and (q := db.get(B13.B13Question, x.question_id)) and q.best_answer_id == x.id: q.best_answer_id = None
        db.delete(x)
    return f"removed {i}"
register_target("item", info=info, visible=visible, remove=remove, others_only=True, keep=True)

def _ask(db, i): return db.get(B3.AskQuestion, i)
def _ask_info(db, i): q = _ask(db, i); return {"label": f"Ask Box question: {q.text}", "userId": q.asker_id} if q else None
def _ask_seen(db, u, i): q = _ask(db, i); return bool(q) and q.asker_id != u.id and (q.owner_id == u.id or (bool(q.answer) and not blocked_between(db, u.id, q.owner_id)))
def _ask_gone(db, i):
    if not (q := _ask(db, i)): return None
    db.delete(q); return f"removed ask:{i}"
register_target("ask", info=_ask_info, visible=_ask_seen, remove=_ask_gone, others_only=True, keep=True, insiders=lambda db, i: {q.owner_id} if (q := _ask(db, i)) else set())

# A service of a profile lives in its owner's one document: "<@ID without @>:<service id>"
def _service(db: Session, i: str):
    from .routes_services import _list
    from .v2common import find_by_handle
    h, _, sid = (i or "").rpartition(":"); t = find_by_handle(db, h) if h else None
    return t, next((s for s in _list(db, t.id) if s["id"] == sid), None) if t else None
def _service_info(db, i): t, s = _service(db, i); return {"label": f"Service: {s['title']}, {s.get('description') or ''}"[:700], "userId": t.id} if s else None
def _service_seen(db, u, i): t, s = _service(db, i); return bool(s and s.get("active")) and t.id != u.id and not blocked_between(db, u.id, t.id)
def _service_gone(db, i):
    from .routes_services import NS
    t, s = _service(db, i)
    if not s: return None
    r = db.get(M.KV, (NS, t.id), with_for_update=True, populate_existing=True)
    r.value = {**r.value, "items": [x for x in r.value.get("items") or [] if x["id"] != s["id"]]}; return f"removed service:{i}"
register_target("service", info=_service_info, visible=_service_seen, remove=_service_gone, others_only=True, keep=True)
