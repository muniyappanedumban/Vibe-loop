"""RAJI for business 1.0 (owner 14 Dec, preview approved). features.rajiBusiness, OFF, needs rji.
One hub over what already exists (the video editor, the post and story maker with its photo edits, the Design maker, RAJI Create) plus three
helpers of its own, all from the business's own records: a product description from the owner's words, a reply draft from the catalogue and
hours, and a morning brief of orders and stock. Nothing here sends, posts or pays, and nothing is invented: no model means the plain-words
version, and a question the records don't answer gets "I don't know".
Admin: each tool on/off, free or plan, uses per day, and the plan's name and price (GET/PUT /admin/raji/business). Each person can switch a
tool off for themselves (PUT /raji/business/me)."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm, is_staff
from .security import audit, current_user

BASE["features"].setdefault("rajiBusiness", False); META["rajiBusiness"] = ("business", "vibeloop10", "normal", ["rji"])
router = APIRouter(tags=["raji"])
NS, KEY, LABEL = "rji", "rajiBusiness", "RAJI 1.0"
STAFF = perm("config")
# id -> (name, what it does, the existing screen it opens (None = answered here), that screen's params)
TOOLS = {
    "describe": ("Product description", "Your points, written as a short description", None, None),
    "draft": ("Reply draft", "A draft answer from your catalogue and hours; you send it", None, None),
    "template": ("Message template", "A first draft of a message template; our team checks it before it can be sent", None, None),
    "brief": ("Morning brief", "Orders and stock that need you today", None, None),
    "video": ("Video editor", "Cut and finish a product video", "Editor", None),
    "photo": ("Photo post", "Edit a product photo and post it", "NewPost", None),
    "story": ("Story", "A quick story for today's offer", "NewPost", {"mode": "story"}),
    "poster": ("Poster", "A poster or price card in the Design maker", "PosterMaker", None),
    "captions": ("Captions and hashtags", "Words for a post, in your language", "RjiCreate", None),
    "offer": ("Make an offer", "A photo and a price become a poster, a post and an ad", "OfferMaker", None),
    "festival": ("Festival planner", "Ready plans for Indian festivals, by state", "FestivalPlanner", None),
    "reach": ("Reach before you pay", "About how many people an ad may reach", "Business", None),
    "versions": ("Try two versions", "Two ads of one campaign, side by side", "Business", None),
}
ADS = ("offer", "festival", "reach", "versions")      # Ads Manager's own screens (ad_tools.py): listed only while that part is open for this person
COUNTED = ("describe", "draft", "template")     # the three that can use the model; the rest open a screen or only read
DEFAULT = {"tools": {t: {"on": True, "access": "free", "perDay": 20 if t in COUNTED else 0} for t in TOOLS},
           "plan": {"name": "Business Plus", "priceMonth": 0, "on": False}}      # price in paise, set by the admin; 0 with on=False = no paid plan offered


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); v = (r.value if r else None) or {}; tv = v.get("tools") or {}
    return {"tools": {t: {**DEFAULT["tools"][t], **{k: x for k, x in (tv.get(t) or {}).items() if k in ("on", "access", "perDay")}} for t in TOOLS},
            "plan": {**DEFAULT["plan"], **{k: x for k, x in (v.get("plan") or {}).items() if k in DEFAULT["plan"]}}}

def _mine(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, f"settings:{uid}")); v = (r.value if r else None) or {}
    return {t: x for t, x in (v.get("bizTools") or {}).items() if t in TOOLS and isinstance(x, bool)}

def _door(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if feature(db, u, "rajiBusiness") is not True or not on_for(db, u): raise HTTPException(404, "Not available")

def has_plan(db: Session, u: M.User) -> bool:
    """A paid business plan or staff. The plan itself is sold by business_plans; this only reads it."""
    if is_staff(u): return True
    from . import business_plans
    from .entitlements import has
    return business_plans.on(db, u) and (has(db, u, "business_team") or has(db, u, "business_updates"))      # what a business plan gives its owner

def _there(db: Session, u: M.User) -> list[str]:
    from .realtime import feature
    from .shop_ads import on
    ads = feature(db, u, "adsManager") is True
    return [t for t in TOOLS if t not in ADS or (ads and on(db, u, t))]

def state(db: Session, u: M.User, tool: str, cfg: dict | None = None) -> dict:
    cfg = cfg or config(db); c = cfg["tools"][tool]; out = {"on": False, "why": None, "left": None}
    if not c["on"]: out["why"] = "admin"; return out
    if _mine(db, u.id).get(tool) is False: out["why"] = "you"; return out
    if c["access"] == "plan" and not has_plan(db, u): out["why"] = "plan"; return out
    if tool in COUNTED and not is_staff(u):
        from .rji_ai import usage
        out["left"] = max(0, int(c["perDay"]) - int(usage(db, u.id).get("biz:" + tool) or 0))
        if out["left"] == 0: out["why"] = "limit"; return out
    out["on"] = True; return out

def _use(db: Session, u: M.User, tool: str) -> dict:
    _door(db, u); st = state(db, u, tool)
    if not st["on"]:
        raise HTTPException({"plan": 402, "limit": 429}.get(st["why"], 403), {"admin": "This tool is switched off", "you": "You switched this tool off", "plan": "This tool is in the business plan",
                                                                               "limit": "Today's uses are finished. Come back tomorrow."}[st["why"]])
    return st

def _count(db: Session, u: M.User, tool: str) -> None:
    if not is_staff(u):
        from .rji_ai import count_use
        count_use(db, u.id, "biz:" + tool); db.commit()


@router.get("/raji/business")
def hub(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); cfg = config(db)
    return {"label": LABEL, "plan": {"name": cfg["plan"]["name"], "priceMonth": cfg["plan"]["priceMonth"], "offered": cfg["plan"]["on"], "mine": has_plan(db, u)},
            "tools": [{"id": t, "name": n, "sub": s, "open": route, "params": params, "access": cfg["tools"][t]["access"], **state(db, u, t, cfg)} for t in _there(db, u) for n, s, route, params in (TOOLS[t],)]}

class MeIn(BaseModel):
    tools: dict[str, bool] = Field(max_length=len(TOOLS))

@router.put("/raji/business/me")
def put_me(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u)
    if any(t not in TOOLS for t in b.tools): raise HTTPException(422, "Unknown tool")
    r = kv_lock(db, NS, f"settings:{u.id}", {}); v = dict(r.value or {}); v["bizTools"] = {**(v.get("bizTools") or {}), **b.tools}; r.value = v; db.commit()
    return {"tools": _mine(db, u.id)}


# ---------------- product description: only the owner's words ----------------
class DescribeIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); points: list[str] = Field(default_factory=list, max_length=8); price: int | None = Field(default=None, ge=0, le=100_000_000)   # paise
    lang: str = Field(default="en", max_length=12)

def plain_words(name: str, points: list[str], price: int | None) -> str:
    bits = [p.strip().rstrip(".") for p in points if p and p.strip()]
    return (name.strip() + ". " + ". ".join(bits) + ("." if bits else "") + (f" Price: ₹{price / 100:,.2f}." if price is not None else "")).strip()

def keeps_to_facts(text: str, given: str) -> bool:
    """A model's version is used only when every number in it was in the owner's words: no invented price, weight, discount or date."""
    return all(n in re.findall(r"\d+(?:[.,]\d+)*", given) for n in re.findall(r"\d+(?:[.,]\d+)*", text))

@router.post("/raji/business/describe")
def describe(b: DescribeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _use(db, u, "describe"); points = [p[:160] for p in b.points]; base = plain_words(b.name, points, b.price)
    from . import rji_models
    from .rji_plans import tier_of
    rule = ("Rewrite these product facts as a short, friendly shop description of two or three sentences" + ("" if b.lang == "en" else f", in the language with code {b.lang}") +
            ". Use only these facts. Do not add any number, price, offer, ingredient, health claim or promise that is not written here.")
    try: got = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": rule}, {"from": "user", "text": base}], prefer="server")     # our own free model only
    except Exception: got = None
    text = (got or {}).get("text"); ok = bool(text) and keeps_to_facts(text, base) and len(text) <= 600
    _count(db, u, "describe")
    return {"label": LABEL, "text": text.strip() if ok else base, "source": "model" if ok else "words", "left": None if st["left"] is None else st["left"] - 1,
            "note": "Written by RAJI from your points. Check it before you use it." if ok else "These are your own words, put in order. RAJI could not add to them right now."}


# ---------------- message template: a draft for the Business Messaging API; the business sends it for review itself ----------------
FIELD = re.compile(r"\{\{\s*\w+\s*\}\}")

class TemplateIn(BaseModel):
    about: str = Field(min_length=5, max_length=300)

def template_words(about: str) -> str:
    t = about.strip().rstrip("."); return (t if "{{name}}" in t else "Hi {{name}}, " + t[:1].lower() + t[1:]) + "."

@router.post("/raji/business/template")
def template(b: TemplateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _use(db, u, "template"); base = template_words(b.about)
    from . import rji_models
    from .rji_plans import tier_of
    rule = ("Rewrite this as one short, polite message from a shop to its customer. Keep every field in double braces, like {{name}}, exactly as it is. "
            "Use only these facts. Do not add any number, price, offer, link, field or promise that is not written here.")
    try: got = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": rule}, {"from": "user", "text": base}], prefer="server")     # our own free model only
    except Exception: got = None
    text = ((got or {}).get("text") or "").strip()
    ok = bool(text) and len(text) <= 600 and "http" not in text.lower() and keeps_to_facts(text, base) and sorted(FIELD.findall(text)) == sorted(FIELD.findall(base))
    _count(db, u, "template")
    return {"label": LABEL, "text": text if ok else base, "left": None if st["left"] is None else st["left"] - 1, "note": "A draft by RAJI. Check it, then send it for review."}


# ---------------- reply draft: from the catalogue and the hours, never sent ----------------
class DraftIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)

_HOURS = re.compile(r"\b(open|close[sd]?|timings?|hours?|sunday|today|tomorrow|when)\b", re.I)
_STOP = {"the", "and", "for", "you", "have", "with", "what", "price", "cost", "much", "how", "any", "are", "is", "do", "does", "your", "this", "that", "please", "available", "stock"}

# ---------------- the shop's own questions and answers (LoopVib Business row 14) ----------------
# The owner writes them; RAJI only finds the one that fits and offers the owner's own words as the draft. Nothing is sent from here.
FAQ_MAX = 30
class FaqItem(BaseModel): q: str = Field(min_length=3, max_length=160); a: str = Field(min_length=2, max_length=500)
class FaqIn(BaseModel): items: list[FaqItem] = Field(max_length=FAQ_MAX)

def faq(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, f"bizfaq:{uid}")); v = (r.value if r else None) or {}      # the uid in the key: account erasure takes it with the rest of "rji"
    return [x for x in (v.get("items") or []) if isinstance(x, dict) and isinstance(x.get("q"), str) and isinstance(x.get("a"), str)][:FAQ_MAX]

_FAQ_STOP = {"can", "will", "there", "from", "about", "would", "could", "get", "our", "has", "was", "not", "but", "all"}
def faq_match(items: list[dict], q: str) -> dict | None:
    """The saved question that shares most of its own words with the customer's. A weak match is no match: better "I don't know" than a wrong answer."""
    key = lambda t: {w for w in re.findall(r"[a-z0-9\u0900-\u0dff]+", t.lower()) if len(w) > 2 and w not in _STOP and w not in _FAQ_STOP}
    asked = key(q); best, score = None, 0.0
    for it in items:
        mine = key(it["q"])
        if not mine: continue
        sc = len(mine & asked) / len(mine)
        if sc > score: best, score = it, sc
    return best if best and score >= 0.6 and len(key(best["q"]) & asked) >= 1 else None

@router.get("/raji/business/faq")
def faq_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); st = state(db, u, "draft")
    if st["why"] in ("admin", "you"): raise HTTPException(403, "This tool is switched off")
    return {"items": faq(db, u.id), "max": FAQ_MAX, "note": "Your own answers. RAJI offers them as drafts; you send them yourself."}

@router.put("/raji/business/faq")
def faq_put(b: FaqIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); st = state(db, u, "draft")
    if st["why"] in ("admin", "you"): raise HTTPException(403, "This tool is switched off")
    items = [{"q": " ".join(x.q.split()), "a": x.a.strip()} for x in b.items]; key = f"bizfaq:{u.id}"
    r = kv_lock(db, NS, key); r.value = {"items": items}; db.commit()
    return {"items": items, "max": FAQ_MAX}

def draft_for(db: Session, u: M.User, q: str) -> dict:
    words = {w for w in re.findall(r"[a-z0-9]+", q.lower()) if len(w) > 2 and w not in _STOP}; hits = []
    if got := faq_match(faq(db, u.id), q):
        return {"kind": "draft", "draft": got["a"], "say": "Your own saved answer. Read it, then send it yourself.", "from": [{"kind": "faq", "q": got["q"]}]}
    for p in db.scalars(select(M.Product).where(M.Product.creator_id == u.id, M.Product.active.is_(True)).limit(200)):
        name = set(re.findall(r"[a-z0-9]+", (p.title or "").lower()))
        if name and len(name & words) / len(name) >= 0.5: hits.append(p)
    used = []; say = []
    for p in hits[:3]:
        say.append(f"{p.title} is ₹{p.price / 100:,.2f}" + ("" if p.stock is None or p.stock > 0 else ", but it is out of stock right now")); used.append({"kind": "product", "id": p.id, "title": p.title})
    if _HOURS.search(q):
        from .biz_tools import tools
        a = tools(db, u.id)["away"]
        if a.get("on") and a.get("days"):      # only hours the shop saved and uses: the built-in 9 to 7 is nobody's opening time
            days = ", ".join(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[d] for d in a["days"] if isinstance(d, int) and 0 <= d <= 6)
            say.append(f"We are open {a['from']} to {a['to']} ({days})"); used.append({"kind": "hours"})
    if not say: return {"kind": "unknown", "draft": None, "say": "I don't know that from your catalogue or hours. Please answer this one yourself.", "from": []}
    return {"kind": "draft", "draft": ". ".join(say) + ".", "say": "A draft from your own records. Read it, then send it yourself.", "from": used}

@router.post("/raji/business/draft")
def draft(b: DraftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = _use(db, u, "draft"); out = draft_for(db, u, b.question)
    if out["kind"] == "draft": _count(db, u, "draft")
    return {"label": LABEL, "sent": False, **out, "left": None if st["left"] is None else st["left"] - (1 if out["kind"] == "draft" else 0)}


# ---------------- morning brief: orders and stock, counts only ----------------
LOW = 3

@router.get("/raji/business/brief")
def brief(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _use(db, u, "brief")
    orders = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "bizorder", M.KV.value["shop"].as_string() == u.id)) if isinstance(r.value, dict)]
    by = {}
    for o in orders: by[o.get("status")] = by.get(o.get("status"), 0) + 1
    prods = list(db.scalars(select(M.Product).where(M.Product.creator_id == u.id, M.Product.active.is_(True)).limit(500)))
    out_of = [p.title for p in prods if p.stock is not None and p.stock <= 0]; low = [p.title for p in prods if p.stock is not None and 0 < p.stock <= LOW]
    bits = []
    if by.get("new"): bits.append(f"{by['new']} new order{'s' if by['new'] != 1 else ''}")
    if out_of: bits.append(f"{len(out_of)} product{'s' if len(out_of) != 1 else ''} out of stock")
    if low: bits.append(f"{len(low)} low on stock")
    return {"label": LABEL, "say": ("Today: " + ", ".join(bits) + ".") if bits else "Nothing needs you right now: no new orders, and stock is fine.",
            "orders": by, "outOfStock": out_of[:10], "lowStock": low[:10], "products": len(prods), "note": "From your own orders and catalogue only."}


# ---------------- admin ----------------
class ToolIn(BaseModel):
    on: bool | None = None; access: str | None = Field(default=None, pattern="^(free|plan)$"); perDay: int | None = Field(default=None, ge=0, le=1000)
class PlanIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=40); priceMonth: int | None = Field(default=None, ge=0, le=100_000_000); on: bool | None = None
class AdminIn(BaseModel):
    tools: dict[str, ToolIn] = Field(default_factory=dict, max_length=len(TOOLS)); plan: PlanIn | None = None

@router.get("/admin/raji/business")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"switchKey": "rajiBusiness", "names": {t: n for t, (n, *_ ) in TOOLS.items()}, **config(db)}

@router.put("/admin/raji/business")
def admin_put(b: AdminIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if any(t not in TOOLS for t in b.tools): raise HTTPException(422, "Unknown tool")
    r = kv_lock(db, NS, KEY, {}); v = dict(r.value or {}); tv = dict(v.get("tools") or {})
    for t, x in b.tools.items(): tv[t] = {**(tv.get(t) or {}), **x.model_dump(exclude_none=True)}
    v["tools"] = tv
    if b.plan: v["plan"] = {**(v.get("plan") or {}), **b.plan.model_dump(exclude_none=True)}
    r.value = v; audit(db, a.handle, "raji.business", ("tools: " + ",".join(sorted(b.tools)) + (" plan" if b.plan else ""))[:300]); db.commit()
    return config(db)
