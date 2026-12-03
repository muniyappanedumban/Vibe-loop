"""Onboarding v2 (features.onboardingV2): after sign-up the app runs up to 10 short steps. Admins choose which
steps run in User App Settings → defaults.onboarding.steps.

  GET  /onboarding                   the steps to run, the user's progress, the Vibe Quiz, the interest catalogue, privacy presets
  POST /onboarding/quiz              answers → a vibe, suggested interests, and a suggested Feed Dial
  PUT  /me/interests                 the interests the user picked (≤10); feed "interests" tab + privacy-safe ad targeting
  POST /me/privacy-preset            open | balanced | ghost → sets the Glow and Hush privacy switches in one go
  GET  /onboarding/suggestions       people to follow: matching interests first, then popular creators
  POST /onboarding/follow            follow several people at once (a private account gets a follow request instead)
  POST /onboarding/progress          save the step reached / mark onboarding done (so it can resume)

Everything is stored on the user's own JSON (social / profile / settings), so no migration is needed."""
from collections import Counter
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .realtime import feature
from .v2common import user_json, blocked_between, prof

router = APIRouter()

def interest_names(db) -> list[str]:
    from .interest_list import names
    return names(db)

STEPS = ["welcome", "profile", "vibeQuiz", "interests", "privacy", "feedPrefs", "follow", "hushIntro", "notifications", "done"]
INTERESTS = ["Food", "Travel", "Comedy", "Music", "Art", "Finance", "Tech", "Sports", "Fitness", "Fashion",
             "Gaming", "Movies", "Books", "Education", "Nature", "Life"]

# Each option feeds interests and a vibe vote; `pace` sets Feed Dial "hype" and `circle` sets "friends".
QUIZ = [
    {"id": "weekend", "q": "Your ideal weekend?", "options": [
        {"id": "trip", "label": "A trek or a road trip", "interests": ["Travel", "Nature"], "vibe": "explorer"},
        {"id": "cafe", "label": "A new café, good food", "interests": ["Food"], "vibe": "foodie"},
        {"id": "make", "label": "Making something", "interests": ["Art", "Music"], "vibe": "creator"},
        {"id": "couch", "label": "Couch, comedy, chill", "interests": ["Comedy", "Movies"], "vibe": "chill"}]},
    {"id": "scroll", "q": "What do you scroll for?", "options": [
        {"id": "learn", "label": "To learn something", "interests": ["Finance", "Tech", "Education"], "vibe": "learner"},
        {"id": "laugh", "label": "A good laugh", "interests": ["Comedy"], "vibe": "chill"},
        {"id": "inspo", "label": "Ideas and inspiration", "interests": ["Art", "Fashion"], "vibe": "creator"},
        {"id": "places", "label": "Places to go next", "interests": ["Travel", "Food"], "vibe": "explorer"}]},
    {"id": "move", "q": "How do you move?", "options": [
        {"id": "gym", "label": "Gym or a run", "interests": ["Fitness", "Sports"], "vibe": "explorer"},
        {"id": "game", "label": "Game nights", "interests": ["Gaming"], "vibe": "chill"},
        {"id": "dance", "label": "Dance it out", "interests": ["Music"], "vibe": "creator"},
        {"id": "read", "label": "A book and tea", "interests": ["Books"], "vibe": "learner"}]},
    {"id": "pace", "q": "Your feed energy?", "options": [
        {"id": "calm", "label": "Calm", "hype": 0.2}, {"id": "mixed", "label": "A bit of both", "hype": 0.5},
        {"id": "hype", "label": "Loud and trending", "hype": 0.85}]},
    {"id": "circle", "q": "Who do you want to see more of?", "options": [
        {"id": "friends", "label": "My people", "friends": 0.85}, {"id": "mix", "label": "A mix", "friends": 0.5},
        {"id": "new", "label": "New faces", "friends": 0.15}]},
]
QBY = {q["id"]: {o["id"]: o for o in q["options"]} for q in QUIZ}
VIBES = {
    "explorer": ("The Explorer", "Always somewhere new — your feed leans into places, trips and moving."),
    "foodie": ("The Foodie", "Breakfast spots, street food and home kitchens first."),
    "creator": ("The Maker", "Art, music and people making things — plus tools to post your own."),
    "chill": ("The Chiller", "Easy laughs, films and calm scrolling."),
    "learner": ("The Learner", "Money, tech and how-tos — scroll and come out smarter."),
}
# Privacy presets: Glow profile visibility + Hush reach in one tap. Each stays editable afterwards.
PRESETS = {
    "open": {"label": "Open", "blurb": "Anyone can find you, follow you, message and call",
             "profile": {"social_private": False, "who_can_message": "everyone", "hidden": False, "chat_read_receipts": True},
             "lastSeen": True, "hush": {"whoCanCall": "everyone", "photoVisibility": "everyone"}},
    "balanced": {"label": "Balanced", "blurb": "Public posts; only friends can message and call you",
                 "profile": {"social_private": False, "who_can_message": "friends", "hidden": False, "chat_read_receipts": True},
                 "lastSeen": True, "hush": {"whoCanCall": "friends", "photoVisibility": "everyone"}},
    "ghost": {"label": "Ghost", "blurb": "Private profile, hidden from search, no last seen or read receipts",
              "profile": {"social_private": True, "who_can_message": "friends", "hidden": True, "chat_read_receipts": False},
              "lastSeen": False, "hush": {"whoCanCall": "friends", "photoVisibility": "friends"}, "unseen": True},
}


def _need(db: Session, u: M.User):
    if not feature(db, u, "onboardingV2"): raise HTTPException(403, "Not enabled")

def _steps(db: Session, u: M.User) -> list[str]:
    from .user_app import setting
    on = set(setting(db, "defaults.onboarding.steps", u) or STEPS)
    return [s for s in STEPS if s in on]

def _social(u: M.User, **kw):
    u.social = {**(u.social or {}), **kw}

def _preset_of(u: M.User) -> str | None:
    p = prof(u); hush = ((u.settings or {}).get("hush") or {})
    for k, v in PRESETS.items():
        if all(p.get(a) == b for a, b in v["profile"].items()) and bool(u.last_seen_visible) == v["lastSeen"] \
                and all(hush.get(a, "friends" if a == "whoCanCall" else "everyone") == b for a, b in v["hush"].items()):
            return k
    return None


@router.get("/onboarding")
def get_onboarding(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); s = u.social or {}; ob = s.get("onboarding") or {}
    return {"steps": _steps(db, u), "step": ob.get("step"), "done": bool(ob.get("doneAt")), "doneAt": ob.get("doneAt"),
            "vibe": s.get("vibe"), "interests": s.get("interests") or [], "catalog": interest_names(db), "preset": _preset_of(u),
            "quiz": [{"id": q["id"], "q": q["q"], "options": [{"id": o["id"], "label": o["label"]} for o in q["options"]]} for q in QUIZ],
            "presets": [{"id": k, "label": v["label"], "blurb": v["blurb"]} for k, v in PRESETS.items()]}


class QuizIn(BaseModel):
    answers: dict[str, str] = Field(max_length=len(QUIZ))

@router.post("/onboarding/quiz")
def quiz(b: QuizIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    _need(db, u)
    picked = []
    for qid, oid in b.answers.items():
        o = QBY.get(qid, {}).get(oid)
        if not o: raise HTTPException(400, f"Unknown answer {qid}={oid}")
        picked.append(o)
    if len(picked) < 3: raise HTTPException(400, "Answer at least 3 questions")
    votes = Counter(o["vibe"] for o in picked if "vibe" in o)
    key = votes.most_common(1)[0][0] if votes else "chill"
    offered = set(interest_names(db)); ints = [i for i, _ in Counter(i for o in picked for i in o.get("interests", []) if i in offered).most_common(6)]
    dial = {"friends": next((o["friends"] for o in picked if "friends" in o), 0.5), "hype": next((o["hype"] for o in picked if "hype" in o), 0.5)}
    vibe = {"key": key, "title": VIBES[key][0], "blurb": VIBES[key][1]}
    _social(u, vibe=vibe, vibeQuiz={"answers": b.answers, "at": M.now_ms()}); db.commit()
    return {"vibe": vibe, "interests": ints, "feedDial": dial}


class InterestsIn(BaseModel):
    interests: list[str] = Field(max_length=10)

@router.put("/me/interests")
def put_interests(b: InterestsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    canon = {i.lower(): i for i in [*((u.social or {}).get("interests") or []), *interest_names(db)]}      # what they have already stays theirs, also when staff took it off the list
    bad = [i for i in b.interests if i.lower() not in canon]
    if bad: raise HTTPException(400, f"Unknown interest: {', '.join(bad[:3])}")
    out = list(dict.fromkeys(canon[i.lower()] for i in b.interests))
    _social(u, interests=out); db.commit(); return {"interests": out}

@router.get("/me/interests")
def get_interests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"interests": (u.social or {}).get("interests") or [], "catalog": interest_names(db)}


class PresetIn(BaseModel):
    preset: Literal["open", "balanced", "ghost"]

@router.post("/me/privacy-preset")
def privacy_preset(b: PresetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    _need(db, u); p = PRESETS[b.preset]
    from .adult import keep_teen_safe
    keep_teen_safe(db, u, p["profile"])
    from .private_account import fresh_settings, set_private
    fresh_settings(db, u)
    u.profile = {**(u.profile or {}), **p["profile"]}; set_private(u, p["profile"]["social_private"]); u.last_seen_visible = p["lastSeen"]
    st = u.settings or {}; u.settings = {**st, "hush": {**(st.get("hush") or {}), **p["hush"], **({"blinkUnseen": True} if p.get("unseen") else {})}}
    db.commit(); return {"preset": b.preset, "private": p["profile"]["social_private"], "whoCanMessage": p["profile"]["who_can_message"],
                         "lastSeen": p["lastSeen"], "readReceipts": p["profile"]["chat_read_receipts"], **p["hush"]}


@router.get("/onboarding/suggestions")
def suggestions(limit: int = Query(12, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u)
    following = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")))
    skip = following | {u.id}
    ints = [i.lower() for i in ((u.social or {}).get("interests") or [])]
    score: dict[str, float] = {}; why: dict[str, str] = {}
    if ints:  # people who post about what you picked (last 500 matching posts)
        rows = db.execute(select(M.Post.author_id, M.Post.interest, M.Post.views).where(func.lower(M.Post.interest).in_(ints), M.Post.hidden == False)  # noqa: E712
                          .order_by(M.Post.at.desc()).limit(500)).all()
        for a, i, v in rows:
            if a in skip: continue
            score[a] = score.get(a, 0) + 10 + min(v or 0, 50_000) / 5_000; why.setdefault(a, f"Posts about {i}")
    # popular creators fill the rest
    pop = db.execute(select(M.Post.author_id, func.sum(M.Post.views)).where(M.Post.hidden == False).group_by(M.Post.author_id)  # noqa: E712
                     .order_by(func.sum(M.Post.views).desc()).limit(60)).all()
    for a, v in pop:
        if a in skip: continue
        score[a] = score.get(a, 0) + min(v or 0, 500_000) / 50_000; why.setdefault(a, "Popular on Glow")
    from . import ai_suggest as AS
    smart = AS.on(db, u); fs = {}
    if smart:   # R71: friend-of-a-friend + learned order (features.ai_suggest OFF → exactly the old list)
        mut = AS.fof(db, u, following); top = max(score.values() or [1])
        for a in set(score) | set(mut):
            if a in skip: continue
            fs[a] = AS.feats(mut.get(a, 0), why.get(a, "").startswith("Posts about"), score.get(a, 0) / top if top else 0)
            if a not in why: why[a] = "Followed by people you follow"
        w = AS.weights(db, u); score = {a: sum(w[k] * f[k] for k in w) for a, f in fs.items()}
    ids = sorted(score, key=lambda x: -score[x])[: limit * 2]
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    out = []
    from .adult import is_minor
    me_minor = is_minor(u)
    for i in ids:
        x = users.get(i)
        from .leaving import leaving
        if not x or x.suspended or leaving(x) or prof(x)["hidden"] or blocked_between(db, u.id, x.id): continue
        if smart and is_minor(x) != me_minor: continue                     # never across the teen/adult line
        out.append({"user": user_json(x), "reason": why[i], "private": bool(prof(x)["social_private"])})
        if len(out) >= limit: break
    if smart and out:
        AS.log(db, u, [(o["user"]["id"], fs[o["user"]["id"]]) for o in out if o["user"]["id"] in fs])
    return out


class FollowIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=30)

@router.post("/onboarding/follow")
def follow_many(b: FollowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u)
    from .routes_v6 import follow_toggle
    from .v2common import glow_off
    if glow_off(db, u): return {"results": {x[:40]: "skipped" for x in b.ids}, "following": 0, "requested": 0}      # nobody gets stuck in the first steps
    res = {}
    for t in dict.fromkeys(x[:40] for x in b.ids):
        x = db.get(M.User, t)
        if not x or t == u.id or x.suspended or blocked_between(db, u.id, t): res[t] = "skipped"; continue
        if db.get(M.Edge, (u.id, "follow", t)): res[t] = "following"; continue
        if db.scalar(select(M.FollowRequest).where(M.FollowRequest.from_id == u.id, M.FollowRequest.to_id == t, M.FollowRequest.status == "pending")):
            res[t] = "requested"; continue
        try: r = follow_toggle(db, u, t)
        except HTTPException: res[t] = "skipped"; continue   # private, and no requests are taken now
        if r is not None: res[t] = r["state"]; continue
        db.add(M.Edge(user_id=u.id, kind="follow", target=t)); db.commit(); res[t] = "following"
    return {"results": res, "following": sum(v == "following" for v in res.values()), "requested": sum(v == "requested" for v in res.values())}


class ProgressIn(BaseModel):
    step: str | None = Field(default=None, max_length=20); done: bool = False

@router.post("/onboarding/progress")
def progress(b: ProgressIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    _need(db, u)
    if b.step is not None and b.step not in STEPS: raise HTTPException(400, "Unknown step")
    ob = dict((u.social or {}).get("onboarding") or {})
    if b.step: ob["step"] = b.step
    if b.done: ob["doneAt"] = ob.get("doneAt") or M.now_ms()
    _social(u, onboarding=ob); db.commit(); return {"step": ob.get("step"), "done": bool(ob.get("doneAt"))}
