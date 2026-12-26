"""RAJI for ads (owner, 26 Dec: "tagline suggestions must be editable before publishing"). features.adsTaglineIdeas, OFF.

  POST /ads/taglines/ideas {about, group?, kind?, lang?} -> {lines, left, source, note}
       Short taglines or headlines from one sentence, in the person's language. Only from what they wrote: a line with a number, link or
       phone they did not give is left out, and so is a claim nobody can prove here ("No. 1", best, cheapest, guaranteed, sponsored), even
       when the person said it: they may type that themselves and our team checks it. Every line passes the same word check as an ad
       (routes_ad_creatives.check). Nothing is saved or put into an ad here. Counts one use of rjiAds, and only when RAJI really wrote
       something. Without our own model the answer is the admin's list (ads_taglines) and says so.
  The switch also opens that ready list, which works without RAJI, so it stands on adsManager; asking RAJI goes through rji_ai.gate (rjiAds).
  chat(db, u, q)   for RAJI's chat, voice and page: "make a free ad" and "why was my ad refused". It reads and opens a page; it changes nothing."""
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

log = logging.getLogger("vibeloop.rji")
SWITCH = "adsTaglineIdeas"
BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("glow", "vibeloop6", "normal", ["adsManager"]))
router = APIRouter(tags=["rji-ads"])
MOST, LONG = 6, {"tagline": 60, "headline": 80}      # lines in one answer; letters of one line (the ad's own fields hold 80)
OUTSIDE = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|in|org|net|co|app)\b|[@#]|\+?\d[\d\s-]{7,}\d", re.I)      # a link, a handle, a hashtag, a phone number

# Claims RAJI never writes for anybody (vl1 26 Dec: "never paid claims or No. 1"): a rank, the best or cheapest of all, a guarantee, an award, or that somebody else backs it.
CLAIMS = re.compile(r"\bno\.?\s*1\b|\bnumber\s*(?:1|one)\b|\bnumero uno\b|#\s*1\b|\b(?:the |india'?s |city'?s |world'?s )?(?:best|finest|cheapest|largest|biggest|leading)\b|\blowest\b|\bmost (?:trusted|popular|loved)\b|\btop[- ]rated\b|\bworld[- ]class\b"
                    r"|\bguarant\w+|\bassured\b|\b100\s*%|\brisk[- ]?free\b|\baward\w*|\bcertified\b|\b(?:approved|recommended|trusted|loved) by\b|\bsponsored\b|\bpaid partner\w*|\bas seen (?:on|in)\b|\bsabse (?:ach?ch?h?a|sasta|bada|badhiya)\b"
                    r"|(?:नंबर|नम्बर|नं\.?)\s*(?:1|१|वन|एक)|सबसे (?:अच्छ|सस्त|बड़|बढ़िया|भरोसेमंद)|सर्वोत्तम|सर्वश्रेष्ठ|सर्वात (?:चांगल|स्वस्त|मोठ)|गारंटी|गॅरंटी|हमी"
                    r"|(?:நம்பர்|எண்)\s*(?:1|ஒன்)|முதலிட|மிகச் ?சிறந்த|மிகவும் (?:சிறந்த|மலிவ)|தலைசிறந்த|உத்தரவாத|கேரண்டி|கியாரண்டி|(?:నంబర్|నెంబర్)\s*(?:1|వన్)|అత్యుత్తమ|అత్యంత చవక|గ్యారంటీ|గ్యారెంటీ|హామీ"
                    r"|(?:ನಂಬರ್|ನಂ\.?)\s*(?:1|ಒನ್)|ಅತ್ಯುತ್ತಮ|ಅತಿ ಅಗ್ಗದ|ಗ್ಯಾರಂಟಿ|ಖಾತರಿ|(?:നമ്പർ|നമ്പര്)\s*(?:1|വൺ)|ഏറ്റവും (?:മികച്ച|വിലകുറഞ്ഞ|നല്ല)|ഗ്യാരണ്ടി|ഗ്യാരന്റി|(?:নম্বর|নাম্বার)\s*(?:1|১|ওয়ান)|এক নম্বর|সেরা|সবচেয়ে (?:ভালো|সস্তা)|গ্যারান্টি"
                    r"|(?:નંબર)\s*(?:1|૧|વન)|શ્રેષ્ઠ|સૌથી (?:સારુ|સસ્તુ|સારી|સસ્તી)|ગેરંટી|(?:ਨੰਬਰ)\s*(?:1|ਵਨ)|ਸਭ ਤੋਂ (?:ਵਧੀਆ|ਸਸਤਾ)|ਗਾਰੰਟੀ", re.I)


def _on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def refused_word(db: Session, line: str, given: str | None = None) -> str | None:
    """What the ad check says against these words, or None. Asked with an ad that holds only this line, so there is one word check, not two.
    `given`: the person's sentence, for a line RAJI wrote: a claim they did not make themselves ("free", "limited time"), or shouting, is left out too."""
    from . import models_ads as A
    from .ad_place_rules import AREA      # where it may be shown is not known yet; the ad itself is asked that when it is sent
    from .routes_ad_creatives import AdCreative, check
    flags = check(db, AdCreative(title=line, body="", url="", media=[], lead_form={}), A.Campaign(targeting={}))
    return next((f["detail"] for f in flags if f["code"] not in AREA and (f["level"] == "block" or (given is not None and str(f["detail"]).lower() not in given.lower()))), None)

def tidy(db: Session, text: str, about: str, kind: str) -> list[str]:
    """The model's answer as clean lines. What the person did not say, or the ad check would stop, is left out and never repaired."""
    from .rji_biz import keeps_to_facts
    out: list[str] = []
    for raw in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•–]|\d{1,2}[.)])\s*", "", raw).strip().strip("\"'“”‘’*").strip()
        if not 3 <= len(line) <= LONG[kind] or line.endswith(":") or OUTSIDE.search(line) or CLAIMS.search(line) or not keeps_to_facts(line, about): continue
        if line.lower() in (x.lower() for x in out) or refused_word(db, line, about): continue
        out.append(line)
    return out[:MOST]

def listed(db: Session, group: str | None) -> list[str]:
    """The admin's own lines (ads_taglines, vibeloop4): of the group asked for, else the first of every group."""
    try: from .ads_taglines import groups
    except ImportError: return []
    got = groups(db); mine = next((g["lines"] for g in got if g["id"] == group), None)
    lines = mine if mine is not None else [x for row in zip(*[g["lines"] for g in got if g["lines"]]) for x in row]
    return [x for x in lines if not refused_word(db, x)][:MOST]


class IdeasIn(BaseModel):
    about: str = Field(min_length=3, max_length=400); group: Literal["brand", "product", "business", "creator", "offers", "app"] | None = None
    kind: Literal["tagline", "headline"] = "tagline"; lang: str | None = Field(default=None, max_length=10)

@router.post("/ads/taglines/ideas")
def ideas(b: IdeasIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .assistant import mask
    from .rji_ai import gate, usage
    from .rji_content import _lang_for, _lang_name
    if not _on(db, u, SWITCH): raise HTTPException(404, "Not available")
    about = " ".join(mask(b.about)[0].split())
    if (why := refused_word(db, about)): raise HTTPException(400, f"An ad can't say “{why[:60]}”. Change your sentence and try again.")
    g = gate(db, u, "ads", risk="low", count=False); cap = g["value"] if isinstance(g["value"], int) else None
    left = lambda: None if cap is None else max(0, cap - int(usage(db, u.id).get("ads") or 0))
    if left() == 0: raise HTTPException(429, f"Today's limit for Advertising assistant is {cap}. It resets at midnight.")
    lang = _lang_for(db, u, about, b.lang); lines: list[str] = []
    try:
        from . import rji_models
        what = "taglines of at most eight words" if b.kind == "tagline" else "headlines of at most ten words"
        rule = (f"You write for a small business or creator in India. Write {MOST} different ad {what}, one on each line, in {_lang_name(lang)}, the way people there really talk. Use only what the sentence says. "
                "Never invent a price, discount, offer, place, number, date, award or promise. Never say number one, best, cheapest or guaranteed. No links, phone numbers, hashtags, emoji or quotation marks. Only the lines.")
        got = rji_models.generate(db, u, g["tier"], [{"from": "system", "text": rule}, {"from": "user", "text": about}], prefer="server")      # our own free model only
        lines = tidy(db, (got or {}).get("text") or "", about, b.kind)
    except HTTPException: raise
    except Exception: log.exception("raji ad words: the model failed")
    if lines:
        gate(db, u, "ads", risk="low"); db.commit()      # one use, counted only now
        return {"lines": lines, "left": left(), "source": "model", "lang": lang, "note": "Ideas by RAJI. Change any word before you use one; our team still checks the ad."}
    lines = listed(db, b.group)
    return {"lines": lines, "left": left(), "source": "list", "lang": "en",
            "note": "RAJI can't write new lines right now. These are LoopVib's own examples; change any word." if lines else "RAJI can't write new lines right now. Type your own, or try again later."}


# ---------------------------------------------------------------- RAJI's chat, voice and page (read only)
FREE = re.compile(r"\b(?:free|no cost|without (?:pay\w*|money))\b.{0,24}\b(?:ads?|advert\w*|campaign|promot\w+)\b|\b(?:ads?|advert\w*|campaign|promot\w+)\b.{0,24}\b(?:for free|free of (?:cost|charge)|without (?:pay\w*|money)|muft)\b|\bmuft\b.{0,16}\bads?\b", re.I)
NO_ADS = re.compile(r"\b(?:stop|remove|hide|turn off|see|seeing|block)\b.{0,20}\bads?\b|\bad[- ]free\b|\bfree of ads?\b", re.I)      # that is about not seeing ads
WHY = re.compile(r"\b(?:why|what happened|reason|status)\b.{0,40}\b(?:ads?|advert\w*|campaign)\b|\b(?:ads?|advert\w*|campaign)\b.{0,40}\b(?:refused|rejected|not approved|disapproved|declined|on hold|held|stopped|paused|needs? changes)\b", re.I)
SEE = re.compile(r"\bwhy\b.{0,24}\b(?:see|seeing|get|getting|shown?|showing|so many)\b", re.I)      # "why am I seeing this ad" has its own page
STATE = {"rejected": "was not approved", "changes": "needs a change before it can run", "paused": "is paused"}
PAUSED = {"money": "There isn't enough money for it in your ad wallet, or a spending limit was reached.", "plan": "Your ads plan doesn't cover it right now.", "suspension": "Your business account can't advertise at the moment.",
          "reach": "All advertising is stopped at the moment. It goes on by itself when we start again.", "business": "It was paused from your own business. You can start it again on its page."}

def chat(db: Session, u: M.User, q: str) -> dict | None:
    if not (_on(db, u, "rjiAds") and _on(db, u, "adsManager")) or NO_ADS.search(q): return None
    if FREE.search(q):
        try: from .ads_free import allowed; free = allowed(db, u)["free"]      # the same answer as GET /ads/allowed (vibeloop4)
        except ImportError: free = {"ok": True}
        if _on(db, u, "adsFree") and not free["ok"]:
            why = str(free.get("why") or ""); return {"kind": "part", "say": "You can't make a free ad right now." + (f" {why.rstrip('.')}." if " " in why else ""), "why": "ad_free_no", "open": "Business"}
        if _on(db, u, "adsFree"): return {"kind": "part", "say": "You can make a free ad. I can open the page for you. Fill it in and send it yourself; our team checks every ad first.", "why": "ad_free", "open": "BusinessCampaignNew", "params": {"free": True}}
        return {"kind": "part", "say": "Free ads aren't open for you right now. I can open Ads Manager, where your ads and drafts are.", "why": "ad_free_off", "open": "Business"}
    return why_refused(db, u) if WHY.search(q) and not SEE.search(q) else None

def why_refused(db: Session, u: M.User) -> dict:
    """The newest ad of this person's business that our team stopped, and what the reviewer wrote for them. Never another business's, never a staff-only note."""
    from . import models_ads as A
    from .rji_content import _ads_access
    from .routes_ad_creatives import AdCreative
    out = lambda say, why, cid=None: {"kind": "part", "say": say, "why": why, **({"open": "BusinessCampaign", "params": {"id": cid}} if cid else {"open": "Business"})}
    try: a, _ = _ads_access(db, u, "campaigns.read")
    except HTTPException as e: return {"kind": "part", "say": str(e.detail), "why": "ad_role", "open": None}
    if a is None: return out("You have no ads yet. Ads Manager is where you make one.", "ad_none")
    from . import ad_hold as HOLD
    C = A.Campaign; c = db.scalar(select(C).where(C.advertiser_id == a.id, C.status.in_(tuple(STATE))).order_by(C.at.desc()).limit(1))
    r = db.execute(select(AdCreative, C).join(C, C.id == AdCreative.campaign_id).where(AdCreative.advertiser_id == a.id, AdCreative.status == "rejected", C.status != "archived").order_by(AdCreative.at.desc()).limit(1)).first()
    if c is None and r is None: return out("None of your ads was refused or stopped. Open Ads Manager to see where each one stands.", "ad_fine")
    if c is None or (r is not None and r[0].at > c.at): name, state, note, cid = r[1].name, "has a picture or text that was not approved", r[0].review_note, r[1].id
    else:
        name, state, note, cid = c.name, STATE[c.status], c.review_note, c.id
        if c.status == "paused" and (line := PAUSED.get(HOLD.by(db, c))): return out(f"Your ad “{name}” is paused. {line}", "ad_paused", cid)
        if c.status == "paused": return out(f"Your ad “{name}” was paused by our team. " + (f"The reason they gave: {note.strip().rstrip('.')}." if (note or "").strip() else "Open Help to ask why."), "ad_paused", cid)
    return out(f"Your ad “{name}” {state}. " + (f"The reason our team gave: {note.strip().rstrip('.')}. Change it and send it again from its page." if (note or "").strip() else "No reason was written. Open Help and ask our team."), "ad_refused", cid)
