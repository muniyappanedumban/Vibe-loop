"""RAJI content, video and advertising assistance (R192 phase 4, owner GO 12 Dec). Everything OFF: features.rji + rjiSocial / rjiVideo / rjiAds.

COMPOSE   POST /rji/compose {kind: caption|hashtags|title|script|description|promo|announcement, idea, lang?}: a draft in the person's language from
          the self-hosted model (rji_models) with Indian formats; without a model, rules (hashtags from the idea's own words, a caption from the idea) and
          the answer says source "rules". Nothing is posted here; the person edits and posts. Counts one "chat" use.
POST      POST /rji/posts {text, mediaUrl?, kind?, audience?, publishAt?, confirm?}: through main.create_post as the person, every check of theirs
          (safety, schedule switch, limits). gate "autoPost" (medium): approval mode "approve"/"suggest" needs confirm=true, "auto" posts at once.
          Scheduling = publishAt (routes_schedule, defaults.glow.schedulePosts). The post is marked aiMade when RAJI wrote the text.
VIDEO     POST /rji/video/plan {idea, durationSec, lang?}: script, storyboard shots with timings, subtitle lines (SRT), thumbnail text ideas, and how
          the voice-over is spoken (rji_voice.speech_for: our Piper or the phone's voice). Rendering, captions on a real post and dubbing stay the
          existing tools (captions.py, dubbing.py, render); RAJI prepares, the person records and posts. gate "video" (low).
ADS       GET /rji/ads/overview: the person's campaigns (routes_advertisers.my_adv) with CPM, CPC, CTR, CPV from the campaign's own verified numbers
          and rule-based recommendations; never a number that was not counted. POST /rji/ads/draft {goal, idea, budget, days, postId?}: a campaign
          DRAFT through routes_advertisers.create_campaign (never submitted, never spends); the headline and body are drafted the same way as compose.
          gate "ads" (medium; the overview reads with risk low). Changing spend is "adSpend" (high: confirm, and Pro+): POST /rji/ads/{cid}/budget
          edits a draft's budget only, through edit_campaign. Budget alerts: a task action "adsAlert" (rji_auto) notifies at 80 % and 100 % spent."""
import logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .rji_lang import WRITE, base, detect, inr, wbase
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-content"])
KINDS = {"caption": "one caption, one or two short sentences", "hashtags": "eight to twelve hashtags, one line, lowercase, no spaces inside a tag", "title": "one title of at most eight words",
         "script": "a spoken script of four to six short sentences, first what the viewer sees", "description": "a description of two to four sentences",
         "story": "a short story in {n} parts, each with a heading and two or three short sentences; the same people in every part, and an end in the last one",
         "promo": "a product promotion of two or three sentences with one clear call to action", "announcement": "a short announcement of two or three sentences"}
BASE["features"].setdefault("rajiStory", False); META["rajiStory"] = ("rji", "vibeloop15", "low", ["rji"])      # short stories in parts
STOP_WORDS = {"the", "and", "for", "with", "this", "that", "from", "your", "our", "you", "are", "was", "have", "has", "will", "about", "into", "new", "hai", "aur", "kya", "mera", "meri", "aap"}
TAG_RE = re.compile(r"[a-zऀ-෿]{4,}", re.I)
SHOT_WORDS = ["Open on the subject, close and bright", "Show the detail people ask about", "Show it in use, hands and movement", "Show the result or the before and after", "Say the one thing to remember", "End on the name and a clear ask"]


def _lang_for(db: Session, u: M.User, text: str, asked: str | None) -> str:
    from .rji_ai import settings_of
    s = settings_of(db, u)
    if asked: return asked if asked in WRITE or asked in ("hi-Latn", "ta-Latn") else wbase(asked)
    return detect(text, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang"))

def _lang_name(lang: str) -> str: return "Hindi written in Latin letters (Hinglish)" if lang == "hi-Latn" else "Tamil written in Latin letters (Thanglish)" if lang == "ta-Latn" else WRITE[wbase(lang)][0]

def draft(db: Session, u: M.User, tier: str, kind: str, idea: str, lang: str, n: int = 3, how: str = "") -> dict:
    """{text, source, model}: the model's draft, or rules. Never a claim, price or number the person did not give (the steer says so; rules use only the idea's words)."""
    from .rji_ai import settings_of
    try:
        from . import rji_models
        steer = {"from": "system", "text": f"You are RAJI writing for a LoopVib creator or small business in India. Write {how or KINDS[kind].format(n=n)} in {_lang_name(lang)}. Use only what the idea says; "
                                           f"never invent prices, offers, places, numbers, dates or quotes. Rupees as ₹ with Indian grouping, lakh and crore. No links or phone numbers. Answer with the text only."}
        ans = rji_models.generate(db, u, tier, [steer, {"from": "user", "text": idea}], settings_of(db, u).get("model") or "auto")
        if ans and ans["text"].strip(): return {"text": ans["text"].strip()[:1500], "source": ans["source"], "model": ans["model"]}
    except Exception: log.exception("rji compose model failed")
    words = [w.lower() for w in TAG_RE.findall(idea) if w.lower() not in STOP_WORDS]
    seen = list(dict.fromkeys(words))
    if kind == "hashtags": text = " ".join("#" + w for w in seen[:10]) or "#vibeloop"
    elif kind == "story": text = "\n\n".join([f"Part 1\n{idea.strip().rstrip('.')}.", *(f"Part {i}\n[What happens now?]" for i in range(2, n)), f"Part {n}\n[How does it end?]"])      # rules can't tell a story: the parts, with the person's own start
    elif kind == "title": text = " ".join(idea.split()[:8]).rstrip(".,!")
    elif kind == "script": text = "\n".join(f"{i + 1}. {line}" for i, line in enumerate([idea.strip().rstrip("."), "Here is what you see first.", "This is the part people ask about.", "This is how it is used.", "Remember this one thing.", "Tell us what you think below."]))
    else: text = idea.strip().rstrip(".") + "."
    return {"text": text[:1500], "source": "rules", "model": None}


class ComposeIn(BaseModel):
    kind: Literal["caption", "hashtags", "title", "script", "description", "promo", "announcement", "story"]; parts: int = Field(default=3, ge=2, le=6); idea: str = Field(min_length=8, max_length=1200); lang: str | None = Field(default=None, max_length=10)

@router.post("/rji/compose")
def compose(b: ComposeIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate
    if b.kind == "story":
        from .realtime import feature
        if feature(db, u, "rajiStory") is not True: raise HTTPException(404, "Not available")
    g = gate(db, u, "chat"); idea, _ = mask(b.idea.strip()); lang = _lang_for(db, u, idea, b.lang)
    d = draft(db, u, g["tier"], b.kind, idea, lang, b.parts)
    db.commit()      # the use gate() counted is saved only when the answer is there
    return {"kind": b.kind, "lang": lang, **d, "aiMade": True, "note": "A draft. Edit it; nothing is posted until you post it." if d["source"] != "rules" else "This is built from your own words only. Edit it before posting."}


# ---------------------------------------------------------------- posting as the person
class PostDraftIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$")      # the same id a second time gives the same post, never a second one (main.create_post)
    text: str = Field(min_length=1, max_length=10000); mediaUrl: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")
    kind: str = Field(default="thought", max_length=20); audience: str = Field(default="public", max_length=12); publishAt: int | None = Field(default=None, ge=0)
    tags: list[str] = Field(default_factory=list, max_length=20); aiMade: bool = True; confirm: bool = False

@router.post("/rji/posts")
def post(b: PostDraftIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "autoPost", risk="medium")
    if g["approval"] != "auto" and not b.confirm:
        return {"status": "needsConfirm", "preview": b.model_dump(exclude={"confirm"}), "message": "Tap Post to publish this as you" + (" at the scheduled time." if b.publishAt else ".")}
    from .main import PostIn, create_post
    body = PostIn(id=b.id, kind="photo" if b.mediaUrl and b.kind == "thought" else b.kind, text=b.text, mediaUrl=b.mediaUrl, audience=b.audience, publishAt=b.publishAt, tags=b.tags, aiMade=b.aiMade)
    out = create_post(body, u, db)      # every rule of the person's own posting applies; a refusal is theirs to read
    audit(db, u.handle, "rji.post", f"{out.get('id')} {'scheduled' if b.publishAt else 'published'} by={'auto' if g['approval'] == 'auto' else 'confirm'}"); db.commit()
    return {"status": "scheduled" if b.publishAt else "published", "post": out}


# ---------------------------------------------------------------- video plan
class VideoIn(BaseModel): idea: str = Field(min_length=8, max_length=1200); durationSec: int = Field(default=30, ge=5, le=600); lang: str | None = Field(default=None, max_length=10); voice: bool = True

def _srt(lines: list[str], total: float) -> str:
    def ts(t: float) -> str:
        h, r = divmod(t, 3600); m, s = divmod(r, 60); return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"
    n = max(1, len(lines)); each = total / n
    return "\n".join(f"{i + 1}\n{ts(i * each)} --> {ts((i + 1) * each - 0.05)}\n{line}\n" for i, line in enumerate(lines))

@router.post("/rji/video/plan")
def video_plan(b: VideoIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate, settings_of
    g = gate(db, u, "video"); idea, _ = mask(b.idea.strip()); lang = _lang_for(db, u, idea, b.lang)
    script = draft(db, u, g["tier"], "script", idea, lang)
    plain = "\n".join(re.sub(r"^\s*\d+[.)]\s*", "", x) for x in script["text"].split("\n"))
    lines = [x.strip() for x in re.split(r"\n+|(?<=[.!?।])\s+", plain) if x.strip()][:12] or [idea]
    each = round(b.durationSec / len(lines), 1)
    shots = [{"n": i + 1, "at": round(i * each, 1), "sec": each, "say": line, "show": SHOT_WORDS[min(i, len(SHOT_WORDS) - 1)]} for i, line in enumerate(lines)]
    title = draft(db, u, g["tier"], "title", idea, lang)
    thumbs = [title["text"], " ".join(idea.split()[:4]), lines[0][:40]]
    speak = None
    if b.voice and settings_of(db, u)["switches"].get("voiceReplies", True):
        from .rji_voice import speech_for
        speak = speech_for(db, u, " ".join(lines), lang)
    db.commit()      # the use gate() counted is saved only when the answer is there
    return {"lang": lang, "durationSec": b.durationSec, "script": script, "storyboard": shots, "subtitlesSrt": _srt(lines, float(b.durationSec)), "thumbnailTexts": [t for t in dict.fromkeys(thumbs) if t],
            "voiceOver": speak, "title": title["text"], "next": ["Record the shots in order", "Add captions on the post: Captions → Auto", "Post or schedule it with RAJI"],
            "note": "A plan from your idea. The video is yours to record; nothing here is generated footage."}


# ---------------------------------------------------------------- advertising assistant
GOALS = {"reach": ("reach", "Reach: show the ad to as many people as the budget allows"), "sales": ("clicks", "Clicks: people who tap through to buy or ask"), "leads": ("leads", "Leads: a form inside the ad"),
         "followers": ("followers", "Followers: grow the page"), "visits": ("profile_visits", "Profile visits"), "video": ("video_views", "Video views"), "enquiries": ("enquiries", "Enquiries in chat")}

def metrics(c) -> dict:
    """CPM, CPC, CTR, CPV from the campaign's verified counters (paise). None when the divisor is zero: no number is made up."""
    imp, clk, spent = int(c.impressions or 0), int(c.clicks or 0), int(c.spent or 0)
    return {"spent": spent, "spentText": inr(spent), "budget": c.budget, "budgetText": inr(c.budget), "impressions": imp, "clicks": clk,
            "cpm": round(spent / imp * 1000) if imp else None, "cpc": round(spent / clk) if clk else None, "ctr": round(clk / imp, 4) if imp else None, "pctSpent": round(spent / c.budget * 100) if c.budget else 0}

def recommend(c, m: dict) -> list[dict]:
    out = []
    if c.status == "draft": out.append({"kind": "status", "text": "This is a draft. Send it for review from Ads Manager when it is ready; RAJI never submits for you."})
    if c.status in ("active", "paused") and m["impressions"] == 0: out.append({"kind": "delivery", "text": "No impressions yet. Check the start date, placements and budget."})
    if m["ctr"] is not None and m["impressions"] >= 500 and m["ctr"] < 0.005: out.append({"kind": "creative", "text": f"CTR is {m['ctr'] * 100:.2f}%. Try a clearer first line or a different image."})
    if m["ctr"] is not None and m["ctr"] >= 0.02: out.append({"kind": "creative", "text": f"CTR is {m['ctr'] * 100:.2f}%: this creative works. Keep it."})
    if m["pctSpent"] >= 80 and c.status == "active": out.append({"kind": "budget", "text": f"{m['pctSpent']}% of the budget is spent. Raising it is your call (it asks for confirmation)."})
    if c.objective == "clicks" and m["cpc"] and m["cpc"] > 2000: out.append({"kind": "cost", "text": f"Each click costs {inr(m['cpc'])}. Narrow the audience or change the creative."})
    return out

def _ads_access(db: Session, u: M.User, perm: str) -> tuple:
    """Business role check for the /rji/ads/* routes, which run OUTSIDE /business/ so the BusinessAccessMiddleware does not guard
    them (vibeloop1, 12 Dec). Returns (advertiser, role) or (None, None) when the person runs no business. Raises 403 when the
    role lacks the grant. budget is owner/admin only; drafts need campaigns.write; the overview needs campaigns.read."""
    from .biz_access import GRANTS, role_in
    a, role = role_in(db, u)
    if not a: return None, None
    ok = role in ("owner", "admin") if perm == "owner" else perm in GRANTS.get(role, set())
    if not ok: raise HTTPException(403, {"owner": "Only the business owner or an admin can change a RAJI campaign's budget.", "campaigns.write": "Your business role may not create campaigns.", "campaigns.read": "Your business role may not see this business's campaigns."}[perm])
    return a, role

@router.get("/rji/ads/overview")
def ads_overview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "ads", risk="low", count=False)
    from . import models_ads as A
    a, _role = _ads_access(db, u, "campaigns.read")
    if a is None: return {"business": None, "campaigns": [], "message": "You have no business account yet. Open Ads Manager to create one; RAJI can then draft campaigns for you.", "tier": g["tier"]}
    rows = db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status != "archived").order_by(A.Campaign.at.desc()).limit(50)).all()
    items = []
    for c in rows:
        m = metrics(c); items.append({"id": c.id, "name": c.name, "status": c.status, "objective": c.objective, **m, "recommendations": recommend(c, m)})
    tot = {"spent": sum(x["spent"] for x in items), "impressions": sum(x["impressions"] for x in items), "clicks": sum(x["clicks"] for x in items)}
    return {"business": {"id": a.id, "name": a.business_name, "status": a.status}, "campaigns": items, "totals": {**tot, "spentText": inr(tot["spent"])}, "tier": g["tier"],
            "metricsNote": "Verified counts from LoopVib's own ad events; CPM, CPC and CTR are computed from them and shown as none when there is nothing to divide by."}

class AdDraftIn(BaseModel):
    goal: Literal["reach", "sales", "leads", "followers", "visits", "video", "enquiries"] = "reach"; idea: str = Field(min_length=3, max_length=600)
    budget: int | None = Field(default=None, ge=100, le=1_000_000_000); days: int = Field(default=7, ge=1, le=90); postId: str | None = Field(default=None, max_length=40); lang: str | None = Field(default=None, max_length=10)
    placements: list[str] = Field(default_factory=lambda: ["feed"], max_length=8)
    # small-shop ads (contract ADS_TARGETING_14DEC part 7, features.adsRajiFill): fill the easy form from the person's words; nothing is saved or sent
    fill: bool = False; place: dict | None = None; slots: list[str] | None = Field(default=None, max_length=12); targeting: dict | None = None
    until: int | None = Field(default=None, ge=0); campaignId: str | None = Field(default=None, max_length=40)

_MONEY = re.compile(r"(?:₹|\brs\.?|\binr)\s{0,3}(\d[\d,]{0,14}(?:\.\d{1,2})?)\s{0,3}(lakhs?|crores?|thousand|k\b)?|(?<![\d,.])(\d[\d,]{0,14}(?:\.\d{1,2})?)\s{0,3}(lakhs?|crores?|thousand|k\b)?\s{0,3}(?:rupees?|rs\b|₹)", re.I)
_TIMES = {"l": 100_000, "c": 10_000_000, "t": 1000, "k": 1000}
_PER = re.compile(r"\b(?:each|apiece|daily|per\s{1,3}\w{1,30}|(?<!for )(?<!days )(?:a|every)\s{1,3}(?:day|week|month|piece|plate|cup|kilo|kg|person))\b|/", re.I)
_PRICE = re.compile(r"\b(?:from|at|starting|starts|off|discount|under|below|upto|up to|to|between|mrp|price|priced|worth|costs?|save|cashback|free|above|over|minimum|delivery)\b|[-–]\s{0,3}(?:₹|rs|\d)|%", re.I)
_TOTAL = re.compile(r"\b(?:spend|spending|budget|total|in all|altogether|invest)\b", re.I)
_DAYS = re.compile(r"(?<!in )(?<!within )(?<!after )(?<!every )\b(\d{1,4}|one|two|three|four|(?<=for )an?)\s{0,3}(day|week|month)s?\b(?!\s{1,3}(?:a|per|every)\s{1,3}week)", re.I)
_COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4}; _LONG = {"day": 1, "week": 7, "month": 30}
_SLOT_WORDS = {"morning": "morning", "mornings": "morning", "noon": "noon", "afternoon": "noon", "afternoons": "noon", "lunch": "noon", "evening": "evening", "evenings": "evening", "night": "night", "nights": "night"}
_W = "|".join(sorted(_SLOT_WORDS, key=len, reverse=True))
_WHEN = re.compile(rf"\b(?:in the|during the|at|every)\s{{1,3}}({_W})\b(?=\s{{0,3}}(?:$|[,.;!]|and\b|or\b|only\b|for\b))|\b(mornings|afternoons|evenings|nights)\b|\b({_W})\s{{1,3}}only\b|\band\s{{1,3}}(?:in the\s{{1,3}})?({_W})\b(?=\s{{0,3}}(?:$|[,.;!]|only\b))", re.I)      # "in the evening", never the evening of "evening gowns"
_NOT = re.compile(rf"\b(?:not|never|no|except|but not|don't|do not)\b(?:\s{{1,3}}\w{{1,30}}){{0,3}}?\s{{1,3}}(?:{_W})\b", re.I)

def said_money(words: str) -> tuple[int | None, str | None]:
    """(the total in paise, None) only when one amount was said and nothing makes it a price or a daily amount; else (None, the question)."""
    from decimal import Decimal
    words = re.sub(r"/-(?=\s|$)", "", words)      # "500/-" is how an amount is written here
    got = [int(Decimal((m.group(1) or m.group(3)).replace(",", "")) * _TIMES.get(((m.group(2) or m.group(4) or " ")[0]).lower(), 1) * 100) for m in _MONEY.finditer(words)]
    if not got: return None, "Tell me how much you want to spend in all."
    if len(set(got)) > 1: return None, "You named more than one amount. Tell me only the total you want to spend on the ad."
    m = next(_MONEY.finditer(words)); before, after = words[max(0, m.start() - 22):m.start()], words[m.end():m.end() + 16]; near = re.split(r"[,.;]", before)[-1] + " | " + re.split(r"[,;]", after)[0]
    # the total only when it is called one ("spend", "budget", "in all"), or when nothing near it makes it a price, an offer, a range or a daily amount
    if _PER.search(near) or re.search(r"\d\s{0,3}(?:-|–|to)\s{0,3}$", before) or re.match(r"\s{0,3}(?:-|–|to)\s{0,3}(?:₹|rs\.?\s{0,3})?\d", after, re.I) or (_PRICE.search(near) and not _TOTAL.search(near)):
        return None, f"Is ₹{got[0] / 100:,.0f} the total for the ad, or a price, an offer or an amount for one day? Tell me the total you want to spend."
    return got[0], None

def said_days(low: str) -> int | None:
    got = {(int(n) if n.isdigit() else _COUNT[n]) * _LONG[unit] for n, unit in _DAYS.findall(low)}
    return got.pop() if len(got) == 1 else None

def said_times(low: str) -> list[str]:
    if _NOT.search(low): return []
    return sorted({_SLOT_WORDS[w] for m in _WHEN.finditer(low) for w in m.groups() if w})
_WEEK = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_HOLD = re.compile(r"\bhold\b.{0,80}?\b(?:till|until)\s{1,3}(" + "|".join(_WEEK) + r")\b", re.I)
_TOWN = re.compile(r"\bin\s+([A-Z][a-zA-Z]{2,30})\b")

def _until_day(name: str, now: int) -> int:
    """The start of the next such weekday in India (00:00), so "hold it till Friday" ends when Friday begins."""
    import datetime as dt
    tz = dt.timezone(dt.timedelta(hours=5, minutes=30)); here = dt.datetime.fromtimestamp(now / 1000, tz)
    ahead = (_WEEK.index(name.lower()) - here.weekday()) % 7 or 7
    return int((here.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=ahead)).timestamp() * 1000)

def ads_fill(db: Session, u: M.User, b: "AdDraftIn", now: int | None = None) -> dict:
    """The easy form, filled from the person's own words and choices, each with a plain reason. Checked by the same rules as the form;
    never saved, never submitted: the app shows it and the person confirms through POST /business/ads/easy themselves."""
    from . import shop_ads as SH
    from .routes_advertisers import validate_targeting
    if not SH.on(db, u, "raji"): raise HTTPException(404, "Not available")
    opts = SH.options(u, db); words = re.sub(r"/-(?=\s|$)", "", " ".join(b.idea.split())); low = words.lower(); why = []; missing = []; form = {}
    budget, ask = (b.budget, None) if b.budget else said_money(words)
    if budget is None: missing.append("budget"); why.append({"field": "budget", "text": ask})
    elif budget < opts["minBudget"]: missing.append("budget"); why.append({"field": "budget", "text": f"The smallest budget is ₹{opts['minBudget'] / 100:,.0f}. You said ₹{budget / 100:,.0f}."})
    elif budget > 1_000_000_000: missing.append("budget"); why.append({"field": "budget", "text": "The largest budget for one ad is ₹1,00,00,000. Tell me a smaller total."})
    else: form["budget"] = budget; why.append({"field": "budget", "text": f"₹{budget / 100:,.{2 if budget % 100 else 0}f} in all, as you said. Nothing is charged until you confirm and the ad is approved."})
    told = said_days(low); days = max(1, min(90, told or b.days)); form["days"] = days
    why.append({"field": "days", "text": f"{days} days" + (", as you said." if told == days else f". You said {told}; an ad runs at most 90 days at a time." if told else ". I could not tell how long you want, so check the days.")})
    line = _MONEY.sub("", words); line = _DAYS.sub("", line); line = re.sub(r"\b(?:in the|at) (?:" + "|".join(_SLOT_WORDS) + r")\b", " ", line, flags=re.I); line = re.sub(r"\b(i have|i run|i own|we have|my|for|only in the|only|run it|hold it.*)\b", " ", line, flags=re.I); line = " ".join(line.replace(",", " ").split())[:80].strip(" ."); line = re.sub(r"^(?:an?|the) ", "", line, flags=re.I); line = line[:1].upper() + line[1:]
    if 3 <= len(line) < 10: form["line"] = line; missing.append("line"); why.append({"field": "line", "text": "Write a few more words about what you offer: at least 10 letters, or add a photo."})
    elif len(line) >= 10: form["line"] = line; why.append({"field": "line", "text": "The ad's line is made of your own words. Change it to what customers should read."})
    else: missing.append("line"); why.append({"field": "line", "text": "Type one line about your shop for the ad."})
    if b.place:
        try: pl = SH.Place(**b.place)
        except ValueError: raise HTTPException(400, "That place is not valid. Choose it on the map again.")
        validate_targeting(SH.place_targeting(pl), db, u); form["place"] = pl.model_dump(exclude_none=True); why.append({"field": "place", "text": "The place you chose on the map."})
    else:
        t = _TOWN.search(words); missing.append("place")
        why.append({"field": "place", "text": (f"You said {t.group(1)}. " if t else "") + "Choose the spot on the map, so the ad shows around your shop. I do not guess where a shop is."})
    said = b.slots if b.slots is not None else said_times(low)
    if said:
        have = {x["id"]: x for x in opts["slots"]}
        if b.slots is None:      # words: the admin names the times, so a word is matched to the admin's own slot, by id or name
            named = [x["id"] for x in opts["slots"] if any(w == x["id"].lower() or w in x["name"].lower() for w in said)]
            if opts["on"]["slots"] and not named: why.append({"field": "slots", "text": "There is no such time to choose right now, so the ad would run all day. See the times on the form."}); said = []
            elif opts["on"]["slots"]: said = named
        if not said: pass
        elif not opts["on"]["slots"]: why.append({"field": "slots", "text": "Time slots are not available right now, so the ad would run all day."})
        elif [x for x in said if x not in have]: raise HTTPException(400, "Unknown time slot: " + ", ".join(x for x in said if x not in have))
        else: form["slots"] = said; why.append({"field": "slots", "text": "Only in the " + " and ".join(have[x]["name"].lower() for x in said) + ": " + ", ".join(f"{have[x]['from']} to {have[x]['to']}" for x in said) + ". Outside these hours the ad waits and nothing is spent."})
    if b.targeting is not None:
        form["targeting"] = validate_targeting(dict(b.targeting), db, u); why.append({"field": "targeting", "text": "The extra choices you made, checked by the same rules as the form."})
    hold = None; h = _HOLD.search(low); until = b.until or (_until_day(h.group(1), now or M.now_ms()) if h else None)
    if until is not None:
        if not opts["on"]["hold"]: why.append({"field": "hold", "text": "Hold is not available right now."})
        elif until <= (now or M.now_ms()): raise HTTPException(400, "The hold must end in the future")
        else:
            hold = {"until": until, "campaignId": b.campaignId, "submit": {"method": "POST", "path": f"/business/campaigns/{b.campaignId}/hold", "body": {"until": until, "endDate": "keep"}} if b.campaignId else None}
            why.append({"field": "hold", "text": "On hold until that day begins: no showing and no spending till then; the rest of the budget stays, and so does the end date." + ("" if b.campaignId else " Choose which ad to hold.")})
    ready = not missing
    return {"sent": False, "form": form, "missing": missing, "why": why, "hold": hold,
            "submit": {"method": "POST", "path": "/business/ads/easy", "body": form} if ready else None,
            "note": "Nothing is saved or sent. Check each choice, then confirm it yourself." if ready else "A few things are still needed before this can be made."}

@router.post("/rji/ads/draft")
def ads_draft(b: AdDraftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate
    if b.fill:
        gate(db, u, "ads"); return ads_fill(db, u, b)      # only fills the form: low risk, nothing is created
    if b.budget is None: raise HTTPException(422, "budget is needed")
    g = gate(db, u, "ads", risk="medium")
    if _ads_access(db, u, "campaigns.write")[0] is None: raise HTTPException(404, "No business account — create one in Ads Manager first")
    idea, _ = mask(b.idea.strip()); lang = _lang_for(db, u, idea, b.lang)
    objective, why = GOALS[b.goal]
    head = draft(db, u, g["tier"], "title", idea, lang); body = draft(db, u, g["tier"], "promo", idea, lang)
    from .routes_advertisers import CampaignIn, create_campaign
    now = M.now_ms()
    cin = CampaignIn(name="", type="sponsored_post" if b.postId else "profile_promotion", objective=objective, postId=b.postId, creative={"title": head["text"][:80], "body": body["text"][:300], "cta": "Learn more"},
                     budget=b.budget, startAt=now + 60_000, endAt=now + 60_000 + b.days * 86_400_000, placements=b.placements or ["feed"])
    out = create_campaign(cin, u, db)      # a draft, through the ordinary route and its checks; it is never submitted here
    audit(db, u.handle, "rji.ads.draft", f"{out.get('id')} {objective} {b.budget}"); db.commit()
    return {"campaign": out, "objective": objective, "why": why, "headline": head, "body": body, "lang": lang, "note": "A draft in Ads Manager. Review it and send it for review yourself; nothing is spent until approved and funded."}

class BudgetIn(BaseModel): budget: int = Field(ge=100, le=1_000_000_000); confirm: bool = False

@router.post("/rji/ads/{cid}/budget")
def ads_budget(cid: str, b: BudgetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """High risk: confirm is required (409 without), and the plan must allow adSpend. Drafts only, through edit_campaign."""
    from .rji_ai import gate
    gate(db, u, "adSpend", confirm=b.confirm)
    if _ads_access(db, u, "owner")[0] is None: raise HTTPException(404, "No business account")   # budget changes are owner/admin only
    from .routes_advertisers import CampaignIn, edit_campaign, owned_campaign
    _, c = owned_campaign(db, u, cid)
    if c.status not in ("draft", "changes"): raise HTTPException(409, "Only a draft's budget can be changed here. For a running campaign use Ads Manager.")
    cin = CampaignIn(name=c.name, type=c.type, objective=c.objective, postId=c.post_id, creative=c.creative or {}, pricing=c.pricing, budget=b.budget, dailyCap=c.daily_cap if c.daily_cap and c.daily_cap <= b.budget else None,
                     startAt=c.start_at, endAt=c.end_at, targeting=c.targeting or {}, placements=list(c.placements or ["feed"]))
    out = edit_campaign(cid, cin, u, db); audit(db, u.handle, "rji.ads.budget", f"{cid} {b.budget}"); db.commit(); return {"campaign": out, "budgetText": inr(b.budget)}

def ads_alert(db: Session, owner: M.User) -> str:
    """Task action 'adsAlert' (rji_auto): one Notice for each campaign at or past 80 % spent, and one when the budget is finished."""
    from . import models_ads as A
    from .routes_advertisers import my_adv
    try: a = my_adv(db, owner)
    except HTTPException: return "no business"
    n = 0
    for c in db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status.in_(("active", "paused")))):
        m = metrics(c)
        if m["pctSpent"] >= 80:
            db.add(M.Notice(user_id=owner.id, kind="rji", title=f"{c.name}: {m['pctSpent']}% of the budget spent", body=f"{m['spentText']} of {m['budgetText']}. Raising the budget needs your confirmation.", route="RjiAds", params={"id": c.id})); n += 1
    return f"{n} alerts"
