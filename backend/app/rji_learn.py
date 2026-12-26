"""RAJI Learning (R192, audit row 16). features.rjiLearning (declared in rji_ai, OFF) AND the master features.rji.
Two honest parts, no model needed and nothing guessed:
  1. Lessons: short "how to use RAJI" cards, each with a "Take me there" screen. The admin edits the list; a lesson whose own switch is off
     is not shown. The person can mark a lesson done.
  2. "What RAJI has learned about you": only counts read from the person's OWN rows (which RAJI features they used in the last 7 days, how
     many notes it remembers, their chosen language), shown only while their own Memory switch is on. Nothing is inferred about them and
     nothing here trains a model. DELETE clears their lesson marks; memory itself is deleted on the memory routes.
  GET /rji/learning · POST /rji/learning/{id}/done · DELETE /rji/learning · admin GET/PUT /admin/rji/learning (config perm, audited)"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["rji"])
NS = "rji"
STAFF = perm("config")
ROUTES = ("RjiAi", "RjiSettings", "RjiPlans", "RjiInbox", "RjiRules", "RjiTasks", "RjiIntegrations", "RjiShield", "RjiSupport", "RjiStudio", "RjiAds", "RjiWrite",
          "RjiCreate", "RjiOutreach", "RjiPhone", "RjiVision", "RjiTeam", "WinBack", "ShopVisits", "RjiSites",
          "Handy", "TownAsk", "NearNow", "CartHere", "AreaCuts", "BloodHelp", "ElderCare", "StoryBook", "SkillPairs", "CrossPost", "CrossInbox", "ShopWords", "PostTimes", "VoiceMode",
          "MyAvatar", "KolamMaker", "BeatMaker", "GameMaker", "StreetIssues", "TownWall", "HandWrite", "NearChat", "LiveWall", "KnowIt", "PoseCoach", "StarMap", "CalmSounds", "MathSteps", "SwaraTutor", "StudyDecks", "MakeSpace", "PhotoColours", "SoundAlert", "MistMap")
# needs: a features.<key> that must be on for the lesson to show ("" = only the master)
LESSONS = [
    {"id": "chat",     "title": "Ask RAJI anything",          "body": "Type or speak a question. RAJI answers from LoopVib's help pages and your own notes, and says so when it does not know.", "route": "RjiAi", "needs": "rjiChat"},
    {"id": "remind",   "title": "Reminders in plain words",     "body": "Say “remind me to call the customer at 5 pm”. It appears under Tasks and you can cancel it there.", "route": "RjiTasks", "needs": "rjiScheduling"},
    {"id": "replies",  "title": "Reply ideas you approve",      "body": "RAJI drafts a reply to a message. Nothing is sent until you tap Send, unless you turn on automatic replies for that chat.", "route": "RjiInbox", "needs": "rjiMessaging"},
    {"id": "shield",   "title": "Check a message for scams",    "body": "Paste a message or link. RAJI tells you which warning signs it found and why. It never asks for an OTP, PIN or card number.", "route": "RjiShield", "needs": "rjiShield"},
    {"id": "family",   "title": "A trusted person for scam warnings", "body": "Choose one person in RAJI Shield. They must accept first. If a message looks like a scam you can tap Tell, and they are told you may need help. They never see the message.", "route": "RjiShield", "needs": "familyShield"},
    {"id": "messageplan", "title": "Message plan", "body": "For your business: one message to customers who agreed. You see how many get it, a second person says yes, and it keeps to quiet hours.", "route": "MessagePlans", "needs": "bizMessagePlan"},
    {"id": "winback",  "title": "Win back customers", "body": "For your shop: an offer to customers who have stopped visiting and have agreed to hear from you. Once a month at most, and they can stop it with one tap.", "route": "WinBack", "needs": "bizWinBack"},
    {"id": "visits",   "title": "Visits from your counter code", "body": "For your shop: customers scan the code at your counter and say which ad or post brought them. You see counts only, never names.", "route": "ShopVisits", "needs": "bizQrVisits"},
    {"id": "write",    "title": "Captions and posts in your language", "body": "Give a few words; get a caption and hashtags in the language you write. You edit and post it yourself.", "route": "RjiWrite", "needs": "rjiSocial"},
    {"id": "phone",    "title": "Alarms, calls and apps by voice", "body": "“Set alarm 6 am tomorrow”, “call Amma”, “open Maps”. Each action opens on your screen for your tap; nothing runs by itself.", "route": "RjiPhone", "needs": "rjiPhone"},
    {"id": "sites",    "title": "Help with websites", "body": "RAJI reads a page, or fills the boxes of a form on a listed website after your yes. You sign in, send and pay yourself, and Stop now is always there.", "route": "RjiSites", "needs": "rjiSites"},
    {"id": "voicemode", "title": "Use LoopVib by voice", "body": "RAJI reads what is new and does what you say. It repeats the action and waits for your yes before anything is sent.", "route": "VoiceMode", "needs": "voiceMode"},
    {"id": "handy", "title": "Small answers for everyday questions", "body": "Which pack is cheaper, where the shade is on the bus, what a loan really costs. The answer is worked out on your phone and changes while you type.", "route": "Handy", "needs": "handy"},
    {"id": "town", "title": "Ask your town", "body": "Ask one question and people nearby who chose to answer get it. Your exact place is never shown.", "route": "TownAsk", "needs": "askTown"},
    {"id": "near", "title": "What is open near you now", "body": "Shops, food and helpers near you that are open at this moment.", "route": "NearNow", "needs": "nearNow"},
    {"id": "cuts", "title": "Power and water cuts", "body": "See cuts that people near you reported, and report one yourself.", "route": "AreaCuts", "needs": "areaCuts"},
    {"id": "blood", "title": "Blood help", "body": "Ask for blood or offer to give it. A checker looks at each request first, and phone numbers stay hidden.", "route": "BloodHelp", "needs": "bloodHelp"},
    {"id": "elder", "title": "Look after an elder", "body": "With their yes, set daily medicine and check-in reminders for a parent. They can stop it at any time.", "route": "ElderCare", "needs": "elderCare"},
    {"id": "book", "title": "A book from your family's stories", "body": "Answer short questions with your family and keep the answers together as a book you can print.", "route": "StoryBook", "needs": "storyBook"},
    {"id": "skills", "title": "Swap skills", "body": "Teach what you know and learn what someone else knows. No money is involved.", "route": "SkillPairs", "needs": "skillPairs"},
    {"id": "crosspost", "title": "Post once, share to your other apps", "body": "Connect your own accounts, choose the apps and post. RAJI shows which app took it and which did not.", "route": "CrossPost", "needs": "crossPost"},
    {"id": "crossinbox", "title": "Messages from your other apps", "body": "Read and answer messages from your connected business accounts here. RAJI can suggest a reply; you send it.", "route": "CrossInbox", "needs": "crossInbox"},
    {"id": "posttimes", "title": "The best time to post", "body": "See when your own followers are here, from your own posts only.", "route": "PostTimes", "needs": "bestTime"},
    {"id": "kolam", "title": "A kolam of your own", "body": "Tap New kolam, or write a name and see the kolam that belongs to it. Post it, save it, or send it in a chat, where it draws itself.", "route": "KolamMaker", "needs": "kolamMaker"},
    {"id": "beat", "title": "Make your own beat", "body": "Tap the squares and listen. A friend can play your beat in the chat, change it and send it back. No song is copied: your phone makes every sound.", "route": "BeatMaker", "needs": "beatMaker"},
    {"id": "game", "title": "Your own small game", "body": "Choose catch, jump, tap fast or a quiz race, pick the figures and the place, and give it a name. Friends play it in the chat. Points are only for fun.", "route": "GameMaker", "needs": "gameMaker"},
    {"id": "street", "title": "A light is out in your street", "body": "Say what is wrong and where. People of your town say if they see it too, and when it is repaired. A ready message for the office is written for you; you send it.", "route": "StreetIssues", "needs": "streetIssues"},
    {"id": "wall", "title": "Draw with your whole town", "body": "Everybody puts a few coloured tiles on one wall each day. When its time is over, the picture stays in the gallery.", "route": "TownWall", "needs": "townWall"},
    {"id": "handwrite", "title": "How do I write with my finger?", "body": "Choose your language and write one letter in the box. A sure letter goes into the text by itself; tap another one if it is wrong. Vowel signs are buttons below.", "route": "HandWrite", "needs": "handWrite"},
    {"id": "nearchat", "title": "How do I chat without internet?", "body": "Both phones go into the same Wi-Fi or the hotspot of one phone. One shows a code, the other scans it and shows the answer. Messages are gone when you close the page.", "route": "NearChat", "needs": "nearbyMesh"},
    {"id": "livewall", "title": "How does my home screen follow the day?", "body": "Look at the sky of each hour and set it. On Android it moves behind your home screen; on other phones save it as a picture. Your own photo or video works on Android too.", "route": "LiveWall", "needs": "liveWallpaper"},
    {"id": "know", "title": "What is this bird or plant?", "body": "Point your camera at a bird, a plant, an insect or a thing. After a few looks it tells you the name. It can be wrong, so never eat something because of it.", "route": "KnowIt", "needs": "knowIt"},
    {"id": "pose", "title": "Move with the pose coach", "body": "Lean your phone on something and step back. It counts your squats and tells you when a yoga pose is right. The picture stays on your phone.", "route": "PoseCoach", "needs": "poseCoach"},
    {"id": "sky", "title": "The names of the stars", "body": "Hold your phone up in the dark. It shows which stars and planets are there, with their Indian names, and it works without internet.", "route": "StarMap", "needs": "starMap"},
    {"id": "calm", "title": "Sounds to sleep by", "body": "Mix rain, sea, night or tanpura. Choose a time, and the sound fades out by itself.", "route": "CalmSounds", "needs": "calmSounds"},
    {"id": "maths", "title": "A sum in steps", "body": "Type a sum or take a photo of it. You see each step and why it is right, and you can try it first.", "route": "MathSteps", "needs": "mathSteps"},
    {"id": "swara", "title": "Sing Sa Re Ga Ma", "body": "Sing with the lesson and see if each note is right. Your voice stays on your phone.", "route": "SwaraTutor", "needs": "swaraTutor"},
    {"id": "decks", "title": "Study cards with friends", "body": "Give a set of your study cards to a friend, or to everybody after a check. What you take is added to your own cards.", "route": "StudyDecks", "needs": "deckShare"},
    {"id": "space", "title": "Make space on your phone", "body": "See photos you have twice, blurred ones and big videos. You choose what goes; nothing is deleted by itself.", "route": "MakeSpace", "needs": "spaceSaver"},
    {"id": "colours", "title": "Your colours from a photo", "body": "Choose a photo you like, and the app takes its colours. The words always stay easy to read.", "route": "PhotoColours", "needs": "photoColours"},
    {"id": "alerts", "title": "See a sound", "body": "If you do not hear well: leave this page open and the phone shows a door bell, an alarm or a crying baby. Do not rely on it for safety.", "route": "SoundAlert", "needs": "soundAlert"},
    {"id": "mist", "title": "The map of your walks", "body": "The city map clears where you have walked. The path stays on your phone.", "route": "MistMap", "needs": "exploreFog"},
    {"id": "stop",     "title": "Pause or stop everything",     "body": "One button pauses all automations; another stops all RAJI activity. Both are at the top of RAJI settings.", "route": "RjiSettings", "needs": ""},
    {"id": "plans",    "title": "Plans and what each adds", "body": "See what your plan includes and what the others add. You are never charged without your OK, and nothing renews by itself.", "route": "RjiPlans", "needs": ""},
]


def lessons(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, "lessons")); v = (r.value if r else None) or {}
    return list(v.get("items") or LESSONS)

def _gate(db: Session, u: M.User):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiLearning") is not True: raise HTTPException(404, "Not available")

def _week(db: Session, uid: str) -> dict:
    out: dict[str, int] = {}; today = dt.datetime.now(dt.timezone.utc).date()
    for i in range(7):
        r = db.get(M.KV, (NS, f"use:{uid}:{(today - dt.timedelta(days=i)).isoformat()}"))
        for k, n in ((r.value if r else None) or {}).items(): out[k] = out.get(k, 0) + int(n or 0)
    return out


@router.get("/rji/learning")
def learning(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .config_resolver import resolve
    from .rji_ai import CATALOGUE, settings_of
    from .rji_chat import memory_items
    f = resolve(db, u)["features"]; s = settings_of(db, u)
    done = set((db.get(M.KV, (NS, f"learn:{u.id}")) or M.KV(value={})).value.get("done") or [])
    items = [{"id": x["id"], "title": x["title"], "body": x["body"], "route": x["route"], "done": x["id"] in done} for x in lessons(db) if not x.get("needs") or f.get(x["needs"]) is True]
    about = None
    if s["switches"].get("memory"):
        w = _week(db, u.id)
        about = {"usedThisWeek": [{"feature": k, "name": CATALOGUE[k][0] if k in CATALOGUE else k, "times": n} for k, n in sorted(w.items(), key=lambda x: -x[1])[:5]],
                 "notesRemembered": len(memory_items(db, u)), "language": s["lang"]}
    return {"lessons": items, "doneCount": sum(1 for x in items if x["done"]), "aboutYou": about,
            "note": "These are counts from your own use, shown only to you. RAJI does not guess things about you and is not trained on your messages."}

@router.post("/rji/learning/{lid}/done")
def mark_done(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if lid not in {x["id"] for x in lessons(db)}: raise HTTPException(404, "No such lesson")
    row = kv_lock(db, NS, f"learn:{u.id}", {}); d = [x for x in (row.value or {}).get("done") or [] if x != lid][-99:] + [lid]; row.value = {"done": d}; db.commit()
    return {"ok": True, "done": d}

@router.delete("/rji/learning")
def clear(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Works with the switch off too: a person can always clear their own marks."""
    r = db.get(M.KV, (NS, f"learn:{u.id}"))
    if r: db.delete(r); db.commit()
    return {"ok": True}


class Lesson(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{1,30}$"); title: str = Field(min_length=1, max_length=80); body: str = Field(min_length=1, max_length=400)
    route: str = Field(max_length=30); needs: str = Field(default="", max_length=40)
class LessonsIn(BaseModel): items: list[Lesson] = Field(max_length=40)

@router.get("/admin/rji/learning")
def admin_get(_: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"items": lessons(db), "routes": list(ROUTES)}

@router.put("/admin/rji/learning")
def admin_put(b: LessonsIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .config_resolver import BASE
    ids = [x.id for x in b.items]
    if len(set(ids)) != len(ids): raise HTTPException(422, "Lesson ids must be different")
    for x in b.items:
        if x.route not in ROUTES: raise HTTPException(422, f"Unknown screen: {x.route}")
        if x.needs and x.needs not in BASE["features"]: raise HTTPException(422, f"Unknown switch: {x.needs}")
    row = kv_lock(db, NS, "lessons", {}); row.value = {"items": [x.model_dump() for x in b.items]}
    audit(db, a.id, "rji.learning.update", f"{len(ids)} lessons"); db.commit()
    return {"items": lessons(db)}
