"""C/79: the banner, extra menu and footer links, footer note and search details of each website. Empty = exactly as built.

  GET /admin/site-look → {site: look}      PUT /admin/site-look/{site} {…, was, reason}     `was` = the look the page showed: 409 when somebody changed it since
Sites: "pages" (the pages this server makes: /@handle, /p/…, help) and the websites of web_properties. Those three read theirs from GET /web-properties → look.
Nothing here can remove what is built in: the menu, the legal links and the credit stay."""
import re, time
from fastapi import APIRouter, Depends, HTTPException
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit
from .web_properties import PROPS, HOST_RE

router = APIRouter(tags=["site"])
SITES = {"pages": "Public profile, post and help pages", **PROPS}; NS, CACHE_KEY = "site_look", "site:look"
PATH = re.compile(r"/(?![/\\])[A-Za-z0-9@._~/%?=&#-]{0,200}")

def _link(v: str) -> str:
    """A page of the same website (/help) or an https address. Never a script, a login or a port."""
    v = v.strip()
    if PATH.fullmatch(v): return v
    if m := re.fullmatch(r"https://([a-z0-9.-]+)(/[A-Za-z0-9@._~/%?=&#-]{0,250})?", v):
        if HOST_RE.match(m[1]): return v
    raise ValueError("A link is a page of this website (/help) or an https address")

class Link(BaseModel):
    text: str = Field(min_length=1, max_length=30); link: str = Field(max_length=300)
    _l = field_validator("link")(classmethod(lambda cls, v: _link(v)))
class Banner(BaseModel):
    text: str = Field(default="", max_length=160); link: str = Field(default="", max_length=300); until: int | None = Field(default=None, ge=0)      # ms; None = until it is taken away
    _l = field_validator("link")(classmethod(lambda cls, v: _link(v) if v.strip() else ""))
# B30 (hardcoded audit, 7 Dec): the landing website's own words. Empty = the text as built (landing/src). Plain text only.
COPY_KEYS = ("home.heroTitle", "home.heroLead", "home.ecoTitle", "home.tourTitle", "home.glowTitle", "home.glowLead", "home.hushTitle", "home.hushLead",
             "home.loopsTitle", "home.loopsLead", "home.hoodsTitle", "home.hoodsLead", "home.rajiTitle", "home.rajiLead", "home.myDayTitle", "home.myDayLead", "home.whoTitle", "home.safetyTitle", "home.howTitle", "home.valuesTitle",
             "home.langTitle", "home.langLead", "features.title", "features.lead", "company.privacyTitle", "company.aboutTitle", "company.helpTitle",
             "home.partsTitle", "home.travelTitle", "home.travelLead", "home.adsTitle", "home.adsLead", "home.faqTitle", "home.getTitle", "home.getLead", "home.joinTitle", "home.joinLead",
             "home.ringTitle", "home.ringLead", "home.printTitle", "home.printLead", "home.feelTitle", "home.feelLead",
             "features.studioPictureTitle", "features.studioPictureLead", "features.studioVideoTitle", "features.studioVideoLead", "features.studioVoiceTitle", "features.studioVoiceLead", "features.studioPersonTitle", "features.studioPersonLead")
BRAND_KEYS = ("brand.maker", "brand.tagline")      # owner 17 Dec: the line beside the logo and the tagline; also on the Ads Manager website. "-" = not shown
# landingLanguages / webLanguages (OFF): languages a native speaker checked ("languages.reviewed" = "ta,hi") and their words "<code>:<key>". No machine translation.
LANGS = ("hi", "ta", "te", "kn", "ml", "bn", "mr", "gu", "pa", "or")
WEB_KEYS = tuple(f"web.nav.{k}" for k in ("overview", "campaigns", "create", "library", "audiences", "leads", "analytics", "billing", "team", "settings")) + ("web.signOut",)
LANG_LIST = "languages.reviewed"
NAV_KEYS = tuple(f"nav.{k}" for k in ('home','features','creators','business','safety','our_other_apps','about','advertisers','help','contact','privacy','search','product','download_the_app','all_features','glow','hush','videos','local_groups','stories','raji','my_day','for_you','safety_and_privacy','wellbeing','enterprise','nxa_ride','nxa_ride_partner','all_our_apps','company','about_loopvib','legal','terms','house_rules','grievance_officer','refunds_and_cancellation','shipping_and_delivery','cookies','delete_your_account','child_safety_standards','why_loopvib','creator_stories','partner_with_us','press_kit','accessibility','is_loopvib_working','get_loopvib_for_android','get_loopvib_for_iphone'))      # landing menu and footer words (landing/src/lib/siteLook.ts NAV_WORDS): only in a reviewed language, English stays as built
STORIES, MOST_STORIES, STORY = "stories", 30, 700      # landingStories (OFF): what real people said, typed in by staff, one on a line: "Name | story"
def _base(k: str) -> str: return k.split(":", 1)[1] if ":" in k and k.split(":", 1)[0] in LANGS else k
def _lang_off(db: Session, site: str) -> bool:
    from .public_discover import on
    return site in ("landing", "adsPortal") and not on(db, "landingLanguages" if site == "landing" else "webLanguages")
def _on_site(db: Session, key: str) -> bool:
    from .public_discover import on
    return on(db, key)
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
def _plain(v: str, n: int) -> str:
    v = " ".join(str(v).split())
    if len(v) > n or "<" in v or ">" in v: raise ValueError(f"Plain text up to {n} characters")
    return v
def _stories(v: str) -> str:
    """One story on each line. The lines stay lines: the website reads them one by one."""
    out = []
    for x in str(v).splitlines():
        if not x.strip(" |\t"): continue
        name, _, told = _plain(x, STORY).partition("|"); name, told = name.strip(), told.replace("|", "/").strip()
        if not name or not told: raise ValueError("Write each story as: Name | story")
        out.append(f"{name} | {told}")
    if len(out) > MOST_STORIES: raise ValueError(f"Up to {MOST_STORIES} stories")
    return "\n".join(out)
class FeatureText(BaseModel):
    tagline: str = Field(default="", max_length=140); summary: str = Field(default="", max_length=600)
    @field_validator("tagline")
    @classmethod
    def check_tagline(cls, v): return _plain(v, 140)
    @field_validator("summary")
    @classmethod
    def check_summary(cls, v): return _plain(v, 600)

def _store(v: str, host: str) -> str:
    """The app's page in an official store, or empty while the app is not there yet."""
    v = v.strip()
    if not v or re.fullmatch(rf"https://{re.escape(host)}/[A-Za-z0-9@._~/%?=&#-]{{1,250}}", v): return v
    raise ValueError(f"A store link starts with https://{host}/")

class Stores(BaseModel):
    """Where the app can be downloaded (owner, 13 Dec). Empty = the website says the store page is not open yet."""
    play: str = Field(default="", max_length=300); appStore: str = Field(default="", max_length=300)
    _p = field_validator("play")(classmethod(lambda cls, v: _store(v, "play.google.com")))
    _a = field_validator("appStore")(classmethod(lambda cls, v: _store(v, "apps.apple.com")))

# 26 Dec (S9.41, S9.43, S9.46): the parts of the landing home page (landing/src/lib/siteLook.ts HOME_PARTS, the same list), its questions, and what search results say about one page.
HOME_PARTS = ("inside", "main", "who", "safety", "travel", "ads", "learn", "offers", "how", "values", "lang", "faq", "get", "join")
HomePart = Literal["inside", "main", "who", "safety", "travel", "ads", "learn", "offers", "how", "values", "lang", "faq", "get", "join"]
PAGE_PATH = re.compile(r"/[a-z0-9][a-z0-9-]{0,40}(?:/[a-z0-9][a-z0-9-]{0,40}){0,2}")
class FaqWords(BaseModel):
    """Staff's words for a question the website was built with. Empty = as built."""
    q: str = Field(default="", max_length=160); a: str = Field(default="", max_length=900)
    _q = field_validator("q")(classmethod(lambda cls, v: _plain(v, 160))); _a = field_validator("a")(classmethod(lambda cls, v: _plain(v, 900)))
class Question(FaqWords):
    """A question staff wrote themselves."""
    q: str = Field(min_length=3, max_length=160); a: str = Field(min_length=3, max_length=900)
    link: str = Field(default="", max_length=300); linkText: str = Field(default="", max_length=40); page: Literal["home", "help"] = "home"
    _l = field_validator("link")(classmethod(lambda cls, v: _link(v) if v.strip() else "")); _t = field_validator("linkText")(classmethod(lambda cls, v: _plain(v, 40)))
class PageWords(BaseModel):
    title: str = Field(default="", max_length=70); description: str = Field(default="", max_length=300); hide: bool = False      # hide: asks search engines to leave this page out
    _t = field_validator("title")(classmethod(lambda cls, v: _plain(v, 70))); _d = field_validator("description")(classmethod(lambda cls, v: _plain(v, 300)))

class Look(BaseModel):
    banner: Banner = Banner(); header: list[Link] = Field(default_factory=list, max_length=4); footer: list[Link] = Field(default_factory=list, max_length=8)
    note: str = Field(default="", max_length=200); title: str = Field(default="", max_length=70); description: str = Field(default="", max_length=300)
    hideFromSearch: bool = False
    stores: Stores = Stores()      # landing only
    hidePages: list[Literal["features", "products", "creators", "business", "advertisers", "about"]] = Field(default_factory=list, max_length=6)   # R160: landing only; legal, safety, help, contact and sign-in pages always stay
    texts: dict[str, str] = Field(default_factory=dict, max_length=(len(COPY_KEYS) + len(BRAND_KEYS) + len(WEB_KEYS) + len(NAV_KEYS)) * (len(LANGS) + 1) + 2)      # B30: landing only; key → plain text (empty key = as built)
    features: dict[str, FeatureText] = Field(default_factory=dict, max_length=80)      # B30: landing only; feature slug → tagline/summary
    hideFeatures: list[str] = Field(default_factory=list, max_length=80)      # B30: landing only; slugs left out of the features lists
    stepFeatures: list[str] = Field(default_factory=list, max_length=80)      # landing only: said as "being switched on step by step" also while its switch is on
    homeHide: list[HomePart] = Field(default_factory=list, max_length=len(HOME_PARTS))      # landing only: parts of the home page that are not shown; its first screen always stays
    homeOrder: list[HomePart] = Field(default_factory=list, max_length=len(HOME_PARTS))      # landing only: empty = the order it was built in
    faqWords: dict[str, FaqWords] = Field(default_factory=dict, max_length=60)      # landing only: a built-in question's id → staff's words
    hideFaq: list[str] = Field(default_factory=list, max_length=60)      # landing only: ids of built-in questions that are not shown
    questions: list[Question] = Field(default_factory=list, max_length=30)      # landing only: staff's own questions, in this order after the built-in ones
    pages: dict[str, PageWords] = Field(default_factory=dict, max_length=120)      # landing only: the page's address → its words in search results; the home page has title and description above
    themes: list[Literal["light", "dark", "glass"]] = Field(default_factory=lambda: ["light", "dark"], min_length=1, max_length=3)      # landing only: the looks a visitor may pick (as built: light and dark)
    theme: Literal["system", "light", "dark", "glass"] = "system"      # landing only: the look before a visitor picks one; system = the visitor's own phone or computer setting
    @field_validator("texts")
    @classmethod
    def check_texts(cls, v):
        bad = [k for k in v if k not in (LANG_LIST, STORIES) and _base(k) not in COPY_KEYS + BRAND_KEYS + WEB_KEYS + NAV_KEYS or (_base(k) in WEB_KEYS + NAV_KEYS and ":" not in k)]
        if bad: raise ValueError(f"Unknown text: {bad[0]}")
        if (c := [x.strip() for x in str(v.get(LANG_LIST) or "").split(",") if x.strip()]) and any(x not in LANGS for x in c): raise ValueError("Languages are written as short codes, for example ta,hi")
        return {k: _stories(t) if k == STORIES else _plain(t, 80 if _base(k) in BRAND_KEYS + WEB_KEYS + NAV_KEYS else 600) for k, t in v.items() if str(t).strip()}
    @field_validator("features")
    @classmethod
    def check_features(cls, v):
        if any(not SLUG.match(k) for k in v): raise ValueError("A feature is named by its slug (a-z, 0-9, -)")
        return {k: t for k, t in v.items() if t.tagline or t.summary}
    @field_validator("homeHide", "homeOrder")
    @classmethod
    def check_parts(cls, v):
        if len(set(v)) != len(v): raise ValueError("A part of the home page is named once")
        return v
    @field_validator("faqWords")
    @classmethod
    def check_faq_words(cls, v):
        if any(not SLUG.match(k) for k in v): raise ValueError("A question is named by its short name (a-z, 0-9, -)")
        return {k: t for k, t in v.items() if t.q or t.a}
    @field_validator("questions")
    @classmethod
    def check_questions(cls, v):
        if len({(x.page, x.q.lower()) for x in v}) != len(v): raise ValueError("The same question is there twice")
        return v
    @field_validator("pages")
    @classmethod
    def check_pages(cls, v):
        if any(not PAGE_PATH.fullmatch(k) for k in v): raise ValueError("A page is named by its address, for example /features/hush")
        return {k: t for k, t in v.items() if t.title or t.description or t.hide}
    @field_validator("hideFeatures", "stepFeatures", "hideFaq")
    @classmethod
    def check_hide_features(cls, v):
        if any(not SLUG.match(k) for k in v): raise ValueError("A feature or a question is named by its short name (a-z, 0-9, -)")
        return sorted(set(v))
    @field_validator("themes")
    @classmethod
    def check_themes(cls, v):
        return [t for t in ("light", "dark", "glass") if t in v]      # each once, always in this order
    @model_validator(mode="after")
    def check_theme(self):
        if self.theme != "system" and self.theme not in self.themes: raise ValueError("The first look must be one of the looks visitors may pick")
        return self
EMPTY = Look().model_dump()

def looks(db: Session) -> dict[str, dict]:
    rows = {k.key: k.value for k in db.query(M.KV).filter(M.KV.ns == NS)}
    return {s: {**EMPTY, **(rows.get(s) or {})} for s in SITES}

def shown(db: Session, site: str) -> dict | None:
    """What visitors get; None while nothing was set. A banner whose time is over is gone."""
    v = cache.get_or_set(CACHE_KEY, 30, lambda: looks(db)).get(site, EMPTY)
    if (u := v["banner"]["until"]) and u <= time.time() * 1000: v = {**v, "banner": EMPTY["banner"]}
    if any(k == LANG_LIST or ":" in k for k in v["texts"]) and _lang_off(db, site): v = {**v, "texts": {k: t for k, t in v["texts"].items() if k != LANG_LIST and ":" not in k}}      # other languages only while its switch is on
    if STORIES in v["texts"] and not _on_site(db, "landingStories"): v = {**v, "texts": {k: t for k, t in v["texts"].items() if k != STORIES}}      # typed in, but not shown to anybody yet
    if v["texts"].get(LANG_LIST): v = {**v, "texts": {**v["texts"], LANG_LIST: ",".join(complete_langs(site, v["texts"]))}}      # 27 Dec: a language is offered only when every word of it is there
    return v if v != EMPTY else None


def needed_keys(site: str, texts: dict) -> tuple[str, ...]:
    """The words a language must have before the website offers it: every built text of that site, and a brand line only when staff show one."""
    own = COPY_KEYS if site == "landing" else WEB_KEYS if site == "adsPortal" else ()
    return own + tuple(k for k in BRAND_KEYS if (texts.get(k) or "").strip() not in ("", "-"))


def missing_words(site: str, texts: dict, code: str) -> list[str]:
    return [k for k in needed_keys(site, texts) if not (texts.get(f"{code}:{k}") or "").strip()]


def complete_langs(site: str, texts: dict) -> list[str]:
    """The reviewed languages whose every word is there. One with a gap would show English in its place: nothing falls through to English."""
    return [c for c in (x.strip() for x in (texts.get(LANG_LIST) or "").split(",")) if c in LANGS and not missing_words(site, texts, c)]

def check_site(site: str, b: "Look") -> None:
    """The parts only one website has (422 for the others); shared with look_versions."""
    if b.hidePages and site != "landing": raise HTTPException(422, "Only the landing website has pages that can be hidden")
    if (b.stores.play or b.stores.appStore) and site != "landing": raise HTTPException(422, "Only the landing website shows the store links")
    if ((b.texts and not (site == "adsPortal" and all(k == LANG_LIST or _base(k) in BRAND_KEYS + WEB_KEYS for k in b.texts))) or b.features or b.hideFeatures or b.stepFeatures) and site != "landing": raise HTTPException(422, "Only the landing website's text can be changed here")
    if site != "landing" and (b.homeHide or b.homeOrder or b.faqWords or b.hideFaq or b.questions or b.pages): raise HTTPException(422, "Only the landing website has these parts, questions and pages")
    if site != "landing" and (b.themes != EMPTY["themes"] or b.theme != EMPTY["theme"]): raise HTTPException(422, "Only the landing website has looks for visitors here; the Ads Manager follows the app's Appearance")
    if site == "landing" and any(_base(k) in WEB_KEYS for k in b.texts): raise HTTPException(422, "Those words belong to the Ads Manager website")

class LookIn(Look): was: Look; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/site-look")
def get_looks(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return looks(db)

@router.put("/admin/site-look/{site}")
def put_look(site: str, b: LookIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if site not in SITES: raise HTTPException(404, "Unknown website")
    check_site(site, b)
    r = kv_lock(db, NS, site, {}); new = b.model_dump(exclude={"was", "reason"})
    if {**EMPTY, **(r.value or {})} != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed this website since. Load it again")
    r.value = new; changed = [k for k in new if new[k] != b.was.model_dump()[k]]
    audit(db, a.handle, "site.look", f"{site} ({b.reason}): " + "; ".join(f"{k}: {str(b.was.model_dump()[k])[:300]} → {str(new[k])[:300]}" for k in changed)); db.commit(); cache.delete(CACHE_KEY)
    return new

from .config_resolver import BASE as _BASE      # noqa: E402
from .feature_registry import META as _META      # noqa: E402
_BASE["features"].setdefault("webLanguages", False); _META["webLanguages"] = ("website", "vibeloop8", "normal", [])      # UX 26 Dec: a language picker on the Ads Manager website, reviewed words only
