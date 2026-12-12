"""RJI AI content, video and advertising assistance (R192 phase 4, owner GO 12 Dec). Everything OFF: features.rji + rjiSocial / rjiVideo / rjiAds.

COMPOSE   POST /rji/compose {kind: caption|hashtags|title|script|description|promo|announcement, idea, lang?}: a draft in the person's language from
          the self-hosted model (rji_models) with Indian formats; without a model, rules (hashtags from the idea's own words, a caption from the idea) and
          the answer says source "rules". Nothing is posted here; the person edits and posts. Counts one "chat" use.
POST      POST /rji/posts {text, mediaUrl?, kind?, audience?, publishAt?, confirm?}: through main.create_post as the person, every check of theirs
          (safety, schedule switch, limits). gate "autoPost" (medium): approval mode "approve"/"suggest" needs confirm=true, "auto" posts at once.
          Scheduling = publishAt (routes_schedule, defaults.glow.schedulePosts). The post is marked aiMade when RJI AI wrote the text.
VIDEO     POST /rji/video/plan {idea, durationSec, lang?}: script, storyboard shots with timings, subtitle lines (SRT), thumbnail text ideas, and how
          the voice-over is spoken (rji_voice.speech_for: our Piper or the phone's voice). Rendering, captions on a real post and dubbing stay the
          existing tools (captions.py, dubbing.py, render); RJI AI prepares, the person records and posts. gate "video" (low).
ADS       GET /rji/ads/overview: the person's campaigns (routes_advertisers.my_adv) with CPM, CPC, CTR, CPV from the campaign's own verified numbers
          and rule-based recommendations; never a number that was not counted. POST /rji/ads/draft {goal, idea, budget, days, postId?}: a campaign
          DRAFT through routes_advertisers.create_campaign (never submitted, never spends); the headline and body are drafted the same way as compose.
          gate "ads" (medium; the overview reads with risk low). Changing spend is "adSpend" (high: confirm, and Pro+): POST /rji/ads/{cid}/budget
          edits a draft's budget only, through edit_campaign. Budget alerts: a task action "adsAlert" (rji_auto) notifies at 80 % and 100 % spent."""
import logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import client_ip, write_limit
from .rji_lang import LANGS, WRITE, base, detect, inr, wbase
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-content"])
KINDS = {"caption": "one caption, one or two short sentences", "hashtags": "eight to twelve hashtags, one line, lowercase, no spaces inside a tag", "title": "one title of at most eight words",
         "script": "a spoken script of four to six short sentences, first what the viewer sees", "description": "a description of two to four sentences",
         "promo": "a product promotion of two or three sentences with one clear call to action", "announcement": "a short announcement of two or three sentences"}
STOP_WORDS = {"the", "and", "for", "with", "this", "that", "from", "your", "our", "you", "are", "was", "have", "has", "will", "about", "into", "new", "hai", "aur", "kya", "mera", "meri", "aap"}
TAG_RE = re.compile(r"[a-zऀ-෿]{4,}", re.I)
SHOT_WORDS = ["Open on the subject, close and bright", "Show the detail people ask about", "Show it in use, hands and movement", "Show the result or the before and after", "Say the one thing to remember", "End on the name and a clear ask"]


def _lang_for(db: Session, u: M.User, text: str, asked: str | None) -> str:
    from .rji_ai import settings_of
    s = settings_of(db, u)
    if asked: return asked if asked in WRITE or asked == "hi-Latn" else wbase(asked)
    return detect(text, base(s.get("lang"))) if s.get("autoDetect", True) else base(s.get("lang"))

def _lang_name(lang: str) -> str: return "Hindi written in Latin letters (Hinglish)" if lang == "hi-Latn" else WRITE[wbase(lang)][0]

def draft(db: Session, u: M.User, tier: str, kind: str, idea: str, lang: str) -> dict:
    """{text, source, model}: the model's draft, or rules. Never a claim, price or number the person did not give (the steer says so; rules use only the idea's words)."""
    from .rji_ai import settings_of
    try:
        from . import rji_models
        steer = {"from": "system", "text": f"You are RJI AI writing for a VibeLoop creator or small business in India. Write {KINDS[kind]} in {_lang_name(lang)}. Use only what the idea says; "
                                           f"never invent prices, offers, places, numbers, dates or quotes. Rupees as ₹ with Indian grouping, lakh and crore. No links or phone numbers. Answer with the text only."}
        ans = rji_models.generate(db, u, tier, [steer, {"from": "user", "text": idea}], settings_of(db, u).get("model") or "auto")
        if ans and ans["text"].strip(): return {"text": ans["text"].strip()[:1500], "source": ans["source"], "model": ans["model"]}
    except Exception: log.exception("rji compose model failed")
    words = [w.lower() for w in TAG_RE.findall(idea) if w.lower() not in STOP_WORDS]
    seen = list(dict.fromkeys(words))
    if kind == "hashtags": text = " ".join("#" + w for w in seen[:10]) or "#vibeloop"
    elif kind == "title": text = " ".join(idea.split()[:8]).rstrip(".,!")
    elif kind == "script": text = "\n".join(f"{i + 1}. {line}" for i, line in enumerate([idea.strip().rstrip("."), "Here is what you see first.", "This is the part people ask about.", "This is how it is used.", "Remember this one thing.", "Tell us what you think below."]))
    else: text = idea.strip().rstrip(".") + "."
    return {"text": text[:1500], "source": "rules", "model": None}


class ComposeIn(BaseModel):
    kind: Literal["caption", "hashtags", "title", "script", "description", "promo", "announcement"]; idea: str = Field(min_length=8, max_length=1200); lang: str | None = Field(default=None, max_length=10)

@router.post("/rji/compose")
def compose(b: ComposeIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate
    g = gate(db, u, "chat"); idea, _ = mask(b.idea.strip()); lang = _lang_for(db, u, idea, b.lang)
    d = draft(db, u, g["tier"], b.kind, idea, lang)
    return {"kind": b.kind, "lang": lang, **d, "aiMade": True, "note": "A draft. Edit it; nothing is posted until you post it." if d["source"] != "rules" else "No model answered: this is built from your own words only. Edit it before posting."}


# ---------------------------------------------------------------- posting as the person
class PostDraftIn(BaseModel):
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
    body = PostIn(kind="photo" if b.mediaUrl and b.kind == "thought" else b.kind, text=b.text, mediaUrl=b.mediaUrl, audience=b.audience, publishAt=b.publishAt, tags=b.tags, aiMade=b.aiMade)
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
    return {"lang": lang, "durationSec": b.durationSec, "script": script, "storyboard": shots, "subtitlesSrt": _srt(lines, float(b.durationSec)), "thumbnailTexts": [t for t in dict.fromkeys(thumbs) if t],
            "voiceOver": speak, "title": title["text"], "next": ["Record the shots in order", "Add captions on the post: Captions → Auto", "Post or schedule it with RJI AI"],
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
    if c.status == "draft": out.append({"kind": "status", "text": "This is a draft. Send it for review from Ads Manager when it is ready; RJI AI never submits for you."})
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
    if not ok: raise HTTPException(403, {"owner": "Only the business owner or an admin can change an RJI AI campaign's budget.", "campaigns.write": "Your business role may not create campaigns.", "campaigns.read": "Your business role may not see this business's campaigns."}[perm])
    return a, role

@router.get("/rji/ads/overview")
def ads_overview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .rji_ai import gate
    g = gate(db, u, "ads", risk="low", count=False)
    from . import models_ads as A
    a, _role = _ads_access(db, u, "campaigns.read")
    if a is None: return {"business": None, "campaigns": [], "message": "You have no business account yet. Open Ads Manager to create one; RJI AI can then draft campaigns for you.", "tier": g["tier"]}
    rows = db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.status != "archived").order_by(A.Campaign.at.desc()).limit(50)).all()
    items = []
    for c in rows:
        m = metrics(c); items.append({"id": c.id, "name": c.name, "status": c.status, "objective": c.objective, **m, "recommendations": recommend(c, m)})
    tot = {"spent": sum(x["spent"] for x in items), "impressions": sum(x["impressions"] for x in items), "clicks": sum(x["clicks"] for x in items)}
    return {"business": {"id": a.id, "name": a.business_name, "status": a.status}, "campaigns": items, "totals": {**tot, "spentText": inr(tot["spent"])}, "tier": g["tier"],
            "metricsNote": "Verified counts from VibeLoop's own ad events; CPM, CPC and CTR are computed from them and shown as none when there is nothing to divide by."}

class AdDraftIn(BaseModel):
    goal: Literal["reach", "sales", "leads", "followers", "visits", "video", "enquiries"] = "reach"; idea: str = Field(min_length=3, max_length=600)
    budget: int = Field(ge=100, le=1_000_000_000); days: int = Field(default=7, ge=1, le=90); postId: str | None = Field(default=None, max_length=40); lang: str | None = Field(default=None, max_length=10)
    placements: list[str] = Field(default_factory=lambda: ["feed"], max_length=8)

@router.post("/rji/ads/draft")
def ads_draft(b: AdDraftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate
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
    from . import models_ads as A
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
