"""The extra words of an ad (owner 26 Dec, ads text §7 and §31). All of them optional, on every kind of ad.
  adsTagline (OFF)   tagline, offer, brand, hashtags, terms (of the offer); with it an ad tells its kind of business and its last day (about)
  adsAccess (OFF)    alt (what the picture shows, for people who can't see it), captions (lines under an ad video), langs (the same words in more languages)
Kept in the ad's own JSON: AdCreative.lead_form["words"], or Campaign.creative for an ad that is a post. No column, no migration. A switch that is off: its words are neither kept nor shown.
Everything typed here is read by the same word checks as the headline (routes_ad_creatives.check and send), in every language."""
import re
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

LINE, ACCESS = "adsTagline", "adsAccess"
for _k in (LINE, ACCESS): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop4", "normal", ["adsManager"])
MAX = {"tagline": 80, "offer": 60, "brand": 60, "alt": 200, "terms": 300}
KEYS = ("tagline", "offer", "brand", "hashtags", "terms", "alt", "captions", "langs")
LANGS = ("en", "ta", "hi", "te", "kn", "ml", "mr", "bn", "gu", "pa", "or", "as", "ur")
TAG = re.compile(r"^[^\W_][\w\u0900-\u0dff\u200c\u200d]{0,29}$")      # letters of any language and digits, no spaces
MOST_LINES = 60


class CaptionLine(BaseModel): at: float = Field(ge=0, le=60); until: float = Field(gt=0, le=60); text: str = Field(min_length=1, max_length=120)
class LangWords(BaseModel): title: str = Field("", max_length=80); body: str = Field("", max_length=500); tagline: str = Field("", max_length=80); offer: str = Field("", max_length=60); cta: str = Field("", max_length=20)
class WordsIn(BaseModel):
    tagline: str = Field(default="", max_length=80); offer: str = Field(default="", max_length=60); brand: str = Field(default="", max_length=60); hashtags: list[str] = Field(default_factory=list, max_length=5)
    terms: str = Field(default="", max_length=300); alt: str = Field(default="", max_length=200); captions: list[CaptionLine] = Field(default_factory=list, max_length=MOST_LINES); langs: dict[str, LangWords] = Field(default_factory=dict)


def _is(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def on(db: Session, u: M.User | None) -> bool: return _is(db, u, LINE)
def access(db: Session, u: M.User | None) -> bool: return _is(db, u, ACCESS)

def tags(xs: list[str]) -> list[str]:
    out = []
    for x in xs:
        t = str(x or "").strip().lstrip("#").strip()
        if not t: continue
        if not TAG.match(t): raise HTTPException(400, f"A hashtag is one word of letters and numbers, at most 30: “{t[:40]}”")
        if t.lower() not in {o.lower() for o in out}: out.append(t)
    return out

def clean(db: Session, owner: M.User | None, b: WordsIn) -> dict:
    """What is kept of the words somebody typed. Nothing typed: nothing kept."""
    line = lambda s: " ".join(str(s or "").split())
    out: dict = {}
    if on(db, owner): out |= {k: line(getattr(b, k)) for k in ("tagline", "offer", "brand", "terms")} | {"hashtags": tags(b.hashtags)}
    if access(db, owner):
        if bad := set(b.langs) - set(LANGS): raise HTTPException(400, f"Not a language we know: {', '.join(sorted(bad))}")
        for a, z in zip(sorted(b.captions, key=lambda c: c.at), sorted(b.captions, key=lambda c: c.at)[1:]):
            if z.at < a.until: raise HTTPException(400, f"Two caption lines stand at {z.at:g} seconds at the same time")
        if any(c.until <= c.at for c in b.captions): raise HTTPException(400, "A caption line ends after it starts")
        out |= {"alt": line(b.alt), "captions": [c.model_dump() | {"text": line(c.text)} for c in sorted(b.captions, key=lambda c: c.at)],
                "langs": {k: v for k, x in b.langs.items() if (v := {f: s for f, s in ((f, str(w or "").strip()) for f, w in x.model_dump().items()) if s})}}
    return {k: v for k, v in out.items() if v}

def of_campaign(db: Session, owner: M.User | None, cr: dict) -> dict:
    """The same words on a campaign that shows a post (Campaign.creative): checked, and written back cleaned."""
    if not any(k in cr for k in KEYS): return cr
    from pydantic import ValidationError
    try: b = WordsIn(**{k: cr[k] for k in KEYS if cr.get(k) is not None})
    except ValidationError as e: raise HTTPException(400, f"{'.'.join(map(str, e.errors()[0]['loc']))}: {e.errors()[0]['msg']}")
    w = clean(db, owner, b); refuse(db, w); return {**{k: v for k, v in cr.items() if k not in KEYS}, **w}

def text(w: dict | None) -> str:
    """Everything a person would read, for the word checks."""
    w = w or {}
    return " . ".join(x for x in [w.get("tagline"), w.get("offer"), w.get("brand"), *(w.get("hashtags") or []), w.get("terms"), w.get("alt"), *(c["text"] for c in w.get("captions") or []), *(s for l in (w.get("langs") or {}).values() for s in l.values())] if x)

def refuse(db: Session, w: dict) -> None:
    from .routes_ad_creatives import safety_settings
    from .system_voice import impersonates
    said = text(w)
    if not said: return
    if x := impersonates(said): raise HTTPException(400, f"An ad can't read like a LoopVib notice (found “{x}”)")
    if t := next((t for t in safety_settings(db)["blockedTerms"] if t.lower() in said.lower()), None): raise HTTPException(400, f"These words can't stand in an ad: {t}")

def about(db: Session, adv, c, owner: M.User | None) -> dict:
    """What an ad tells about itself besides its words: the kind of business and the last day it runs (§27). Its terms stand with the words."""
    return {"about": {"category": adv.category, "until": c.end_at}} if adv and on(db, owner) else {}

def shown(db: Session, w: dict | None, owner: M.User | None = None, reader: M.User | None = None) -> dict:
    """The words for an answer. Same names everywhere: the ad in a slot, the ad's own page, previews. reader: whose language to choose; then "langs" itself isn't sent."""
    if not w: return {}
    out = {k: w[k] for k in KEYS if k in w}
    if not on(db, owner): out = {k: v for k, v in out.items() if k not in ("tagline", "offer", "brand", "hashtags", "terms")}
    if not access(db, owner): out = {k: v for k, v in out.items() if k not in ("alt", "captions", "langs")}
    if reader is None: return out
    langs = out.pop("langs", None) or {}; mine = str((reader.settings or {}).get("lang") or (reader.profile or {}).get("lang") or "")[:2].lower()
    return {**out, **{k: v for k, v in langs.get(mine, {}).items() if v}, **({"lang": mine} if langs.get(mine) else {})}
