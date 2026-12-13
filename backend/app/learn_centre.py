"""R62 (R53/R54, owner approved): creator and advertiser learning, and the section switches of the Creator Growth hub. One content store:
the existing CMS help pages (kind "guide", versioned in page_versions, edited on Admin → Pages / Help centre). Nothing new to keep.

Sections (all OFF until the admin turns them on): a master features.<key> AND, per mode, defaults.{hush,glow}.sections.<key>.
  creatorGrowth (the hub), learningCentre, videoGuide, captionGuide, algorithmGuide, creatorAnalytics, audienceGrowth, adsGuide
  features["adworks.learn"]: the Ads Manager's Learn tab (web).
Help categories may name a switch ("feature"): their articles are hidden everywhere (list, page, search, home) while it is off.
  GET /learn/guides?module=hush|glow&section=<key>&lang   → {items:[{slug, title, summary, minutes}]}   (signed in; master AND mode on)
  GET /learn/guides/{slug}?module&lang                     → {slug, title, summary, body, minutes, section, module, updatedAt}
  POST /admin/learn/starter (content perm): the agreed categories and the Ads starter articles, once; never overwrites an edit."""
import math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["learn"])
SECTIONS = ("creatorGrowth", "learningCentre", "videoGuide", "captionGuide", "algorithmGuide", "creatorAnalytics", "audienceGrowth", "adsGuide")
GUIDE_SECTIONS = ("learningCentre", "videoGuide", "captionGuide", "algorithmGuide", "audienceGrowth", "adsGuide")
ADS_SECTIONS = ("ads-learn", "ads-guide")   # the Ads Manager's own guides, read by the app's Ads pages; one switch, adworks.learn
from .config_resolver import BASE
for _k in SECTIONS: BASE["features"].setdefault(_k, False)
BASE["features"].setdefault("adworks.learn", False)


def minutes(body: str) -> int: return max(1, math.ceil(len((body or "").split()) / 200))   # about 200 words a minute


def gated(db: Session, u: M.User | None) -> set[str]:
    """Help categories whose switch is off for this viewer: their articles are not shown."""
    from .config_resolver import resolve
    cats = (db.get(M.KV, ("help", "categories")) or M.KV(value={})).value or {}
    f = resolve(db, u)["features"]
    return {c["id"] for c in cats.get("items", []) if c.get("feature") and f.get(c["feature"]) is not True}


def guide_section_on(db: Session, u: M.User, module: str, section: str) -> bool:
    from .realtime import feature
    from .user_app import setting
    if section in ADS_SECTIONS: return module == "glow" and feature(db, u, "adworks.learn") is True
    # literal names, so the switch scan reads each (test_switches_closed)
    master = {"creatorGrowth": feature(db, u, "creatorGrowth"), "learningCentre": feature(db, u, "learningCentre"), "videoGuide": feature(db, u, "videoGuide"),
              "captionGuide": feature(db, u, "captionGuide"), "algorithmGuide": feature(db, u, "algorithmGuide"), "creatorAnalytics": feature(db, u, "creatorAnalytics"),
              "audienceGrowth": feature(db, u, "audienceGrowth"), "adsGuide": feature(db, u, "adsGuide")}.get(section)
    return master is True and setting(db, f"defaults.{module}.sections.{section}", u) is True


def _guides(db: Session, module: str, section: str) -> list[M.Page]:
    metas = {r.key[5:]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "help", M.KV.key.like("meta:%")))}
    q = select(M.Page).where(M.Page.kind == "guide", M.Page.published.is_(True), M.Page.module.in_((module, "both"))).order_by(M.Page.order, M.Page.updated_at.desc()).limit(300)
    return [p for p in db.scalars(q) if (metas.get(p.slug) or {}).get("category") == section]


@router.get("/learn/guides")
def list_guides(module: str = Query(..., pattern="^(hush|glow)$"), section: str = Query(..., max_length=30), lang: str | None = Query(None, max_length=5),
                u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if section not in GUIDE_SECTIONS + ADS_SECTIONS: raise HTTPException(404, "No such section")
    if not guide_section_on(db, u, module, section): raise HTTPException(403, "This section isn't available right now")
    return {"items": [{"slug": p.slug, "title": p.title, "summary": p.summary, "minutes": minutes(p.body)} for p in _guides(db, module, section)]}


@router.get("/learn/guides/{slug}")
def one_guide(slug: str, module: str = Query(..., pattern="^(hush|glow)$"), lang: str | None = Query(None, max_length=5),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Page, slug); m = (db.get(M.KV, ("help", f"meta:{slug}")) or M.KV(value={})).value or {}
    sec = m.get("category")
    if not p or not p.published or p.kind != "guide" or p.module not in (module, "both") or sec not in GUIDE_SECTIONS + ADS_SECTIONS: raise HTTPException(404, "Not found")
    if not guide_section_on(db, u, module, sec): raise HTTPException(403, "This section isn't available right now")
    return {"slug": p.slug, "title": p.title, "summary": p.summary, "body": p.body, "minutes": minutes(p.body), "section": sec, "module": p.module, "updatedAt": p.updated_at}


# ---------------------------------------------------------------- starter content (admin, once)
CATS = [{"id": "ads-learn", "name": "Ads Manager Learning Centre", "feature": "adworks.learn"},
        {"id": "ads-guide", "name": "Ads & Promotion Guide", "feature": "adworks.learn"},
        *[{"id": s, "name": n, "feature": s} for s, n in (("learningCentre", "Learning Centre"), ("videoGuide", "Video guide"), ("captionGuide", "Captions guide"),
                                                         ("algorithmGuide", "How your posts reach people"), ("audienceGrowth", "Growing your audience"), ("adsGuide", "Ads guide"))]]
STARTER = [  # (slug, category, title, summary, body) — plain text, no promises the app doesn't keep, no prices
    ("ads-first-ad", "ads-learn", "Create your first ad", "From a post you already have to a campaign in five steps.",
     "1. Open Ads Manager and finish your business account. Only your business name is required.\n2. Pick a post of yours that is public, or create an ad from a photo or video.\n3. Choose where it shows (feed, explore and others the admin has turned on).\n4. Set your budget and the dates it runs.\n5. Submit it. LoopVib staff review every campaign before it starts, and nothing is charged before it is approved and delivering."),
    ("ads-videos", "ads-learn", "Ad videos that work", "Short, clear and readable without sound.",
     "Keep the first two seconds strong: show the product or the person straight away. Most people watch with the sound off, so add captions. Vertical videos fill the screen. Keep it short and end with one clear next step."),
    ("ads-captions", "ads-learn", "Writing captions", "Say one thing, plainly.",
     "Lead with what the person gets. Use the words your customers use. Keep it to one or two short lines. Never write it to look like a LoopVib notice; ads that do are refused."),
    ("ads-audience", "ads-learn", "Choosing your audience", "Who sees your ad, and what LoopVib never uses.",
     "You can choose places in India and, where LoopVib has turned it on, interests. Ads never use what is in chats, calls or private spaces, and people under 18 never see interest-based ads. A smaller audience is not always better: give your ad room to find people."),
    ("ads-budget", "ads-learn", "Budget and dates", "How spend works.",
     "Your budget is the most a campaign can spend. Spending starts only after approval and only while it is delivering. Your wallet is topped up from Billing; invoices with GST are on the Invoices page."),
    ("ads-reports", "ads-guide", "Reading your reports", "Reach, impressions, clicks and what they mean.",
     "Reach is how many different people saw your ad. Impressions are how many times it was shown. Frequency is impressions divided by reach. Clicks and video views show interest. Small groups are hidden so nobody can be singled out, so some numbers show as hidden until enough people are counted."),
    ("ads-improve", "ads-guide", "Improving your creative", "Small changes, one at a time.",
     "Change one thing at a time (the picture, the first line or the call to action) and compare. Refresh an ad that people have seen many times. Keep your page and your ad saying the same thing."),
    ("ads-do-dont", "ads-guide", "Do and don't", "What gets an ad approved, and what doesn't.",
     "Do: be clear about what you sell and its price where it matters; use your own photos and music you have the rights to.\nDon't: make claims you can't back up, imitate LoopVib or another brand, or target anything sensitive. Restricted categories are for adults only and are reviewed case by case."),
    ("ads-organic-paid", "ads-guide", "Organic and paid", "How a boost or an ad adds to what you already reach.",
     "Organic reach is the people who see your posts on their own. Paid reach is the people an ad or a boost added. Your reports keep the two apart and count a person once in the total."),
    ("ads-how-chosen", "ads-guide", "How ads are chosen", "Why one ad is shown and another is not.",
     "When there is room for an ad, the campaigns that fit compete for it. A campaign fits when it is approved and running, has budget left, the person is in its places and audience, and they haven't seen it too often that day.\nLoopVib compares your bid and how people respond to the ad: whether they watch or click, and whether they report it. A better ad can win against a higher bid.\nThe winner pays only what was needed to win, never more than its own bid. If you pay per lead, install or download, you pay your own bid, and only when it happens.\nIf you set a daily limit, it is spread over the day unless you choose to spend it as soon as possible. Ads are never shown inside a chat or a call."),
    ("ads-leads", "ads-guide", "Getting and handling leads", "From the form to the first call.",
     "Ask only what you need: every extra question loses people. A form can ask for name, phone, email, city, state, PIN code and up to ten questions of your own. Never ask for Aadhaar, PAN, bank details, passwords, caste, religion or health.\nSay clearly who gets the answers and why. People agree to exactly that, so use the answers for nothing else.\nContact people soon, while they remember your form, and set the status of each lead so nobody is called twice.\nAnswers are kept for a limited time, and people are told how long. Keep downloaded lists safe, and delete them in time too."),
]


@router.post("/admin/learn/starter")
def starter(a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("help", "categories")); items = list(((r.value if r else None) or {}).get("items", []))
    have = {c["id"] for c in items}; added = [c for c in CATS if c["id"] not in have]
    db.merge(M.KV(ns="help", key="categories", value={"items": items + added}))
    made = []
    for slug, cat, title, summary, body in STARTER:
        if db.get(M.Page, slug): continue                     # an edited or deleted-and-remade one is never overwritten
        db.add(M.Page(slug=slug, module="glow", kind="guide", title=title, summary=summary, body=body, published=True, updated_by=a.handle))
        db.merge(M.KV(ns="help", key=f"meta:{slug}", value={"category": cat, "related": [], "actions": [], "media": []})); made.append(slug)
    audit(db, a.handle, "learn.starter", f"categories +{len(added)}, articles +{len(made)}"); db.commit()
    return {"categories": [c["id"] for c in added], "articles": made}
