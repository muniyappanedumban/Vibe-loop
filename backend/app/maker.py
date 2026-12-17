"""Design maker + Story maker (owner 13 Dec 2026): who may use each tool, how many are free in a day, what the next one costs,
and reading a pasted link. All three switches are OFF by default.

Money: every number here is an admin setting (settings / maker). The price uses the one slab engine (slabs.py). Past the free
ones a paid tool answers 402 with the price; one more is paid with service credits, only at the price the person agreed to (maker_pay.py).
A person on a plan the admin lists uses the tool without a daily count; staff always may.

Paste a link: the server reads what the page shows the public (title, description, site name) through link_preview's checked
fetch. It never downloads the page's video, music or pictures and never returns a picture address, so a design or story made from
a link is our own layout and words about the same subject, with the source named. A person's own content is theirs to add."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import service_credits as SC
from . import slabs
from .config_resolver import BASE
from .db import get_db
from .perms import is_staff, perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["maker"])
TOOLS = ("design", "story", "photo", "style", "adpic", "advid", "clean", "scene")
SWITCH = {"design": "designMaker", "story": "storyMaker", "photo": "photoMaker", "style": "myStyle", "adpic": "adPictures", "advid": "adPictureVideo", "clean": "cleanSaves", "scene": "story3d"}      # clean: one saved photo or video without the watermark, clean_saves.py; ad pictures and ad videos: ad_pictures.py
MONTHLY = ("adpic", "advid", "clean")      # these can also have a limit for the month
LINK = "makerFromLink"; LIBRARY = "designLibrary"      # the ready-made designs: design_library.py
OUTPUTS = {"map": "storyMap", "timeline": "storyTimeline", "quiz": "storyQuiz", "comic": "storyComic"}      # what a story can become besides slides; each needs storyMaker too
KEYS = (*SWITCH.values(), LINK, *OUTPUTS.values(), "storyVideo", LIBRARY, "photoVideo", "adPictureMark", "story3dInvite")      # the video itself: maker_video.py
for _k in KEYS: BASE["features"].setdefault(_k, False)
PLANS = ("plus", "pro", "business", "enterprise")
DEFAULT = {"freePerDay": 5, "paid": False, "slab": None, "ads": False, "plans": []}
IST_MS = 19_800_000; DAY_MS = 86_400_000
WRITE = perm("config")


def person_rule(db: Session, u: M.User) -> str:
    """The admin's own rule for one person's clean saves: "" as everyone, "free" without a limit, "closed" none at all."""
    r = db.get(M.KV, ("clean_person", u.id)); v = (r.value or {}).get("rule") if r is not None else ""; return v if v in ("free", "closed") else ""

def packs_left(db: Session, uid: str, tool: str) -> int:
    """Bought in a pack and not used yet. A refunded pack counts for nothing."""
    r = db.get(M.KV, ("maker_pack", uid)); o = {k: v for k, v in ((r.value or {}).get(tool) or {}).items() if v > 0} if r is not None else {}
    return sum(o[i] for i in db.scalars(select(M.Order.id).where(M.Order.id.in_(o), M.Order.user_id == uid, M.Order.status == "paid"))) if o else 0

def _take_pack(db: Session, uid: str, tool: str) -> bool:
    from .kvutil import kv_lock
    r = kv_lock(db, "maker_pack", uid, {}); o = dict((r.value or {}).get(tool) or {}); ok = set(db.scalars(select(M.Order.id).where(M.Order.id.in_(o), M.Order.user_id == uid, M.Order.status == "paid"))) if o else set()
    i = next((k for k in o if o[k] > 0 and k in ok), None)
    if i is None: return False
    o[i] -= 1; r.value = {**(r.value or {}), tool: o}; return True

def tool_on(db: Session, u: M.User, tool: str) -> bool:
    from .realtime import feature
    return feature(db, u, "designMaker") if tool == "design" else feature(db, u, "photoMaker") if tool == "photo" else feature(db, u, "myStyle") if tool == "style" else feature(db, u, "adPictures") if tool == "adpic" else (feature(db, u, "adPictureVideo") and feature(db, u, "adPictures")) if tool == "advid" else (feature(db, u, "cleanSaves") and person_rule(db, u) != "closed") if tool == "clean" else (feature(db, u, "story3d") and feature(db, u, "storyMaker")) if tool == "scene" else feature(db, u, "storyMaker")      # the names are written out so the switch check can read them

def _tool(v, monthly: bool = False, free: int = DEFAULT["freePerDay"], pack: bool = False) -> dict:
    v = v if isinstance(v, dict) else {}
    n = v.get("freePerDay"); slab = v.get("slab")
    try: slab = slabs.validate(slab) if slab is not None else None
    except slabs.SlabError: slab = None
    return {"freePerDay": n if isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 1000 else free,
            "paid": v.get("paid") is True and slab is not None,          # paid without a price is not paid
            "slab": slab, "ads": v.get("ads") is True,
            "plans": [p for p in (v.get("plans") or []) if p in PLANS] if isinstance(v.get("plans"), list) else [],
            **({"perMonth": m if isinstance(m := v.get("perMonth"), int) and not isinstance(m, bool) and 0 <= m <= 30_000 else 0} if monthly else {}),
            **({"pack": {"n": k["n"], "paise": k["paise"]} if isinstance(k := v.get("pack"), dict) and isinstance(k.get("n"), int) and isinstance(k.get("paise"), int) and 2 <= k["n"] <= 1000 and 1 <= k["paise"] <= 200_000 else None} if pack else {})}      # 0 = no limit for the month

def rules(db: Session) -> dict:
    """The admin's rules for both tools. A missing or broken value falls back to the default (5 free a day, not paid, no ads)."""
    r = db.get(M.KV, ("settings", "maker")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {t: _rule(v.get(t), t) for t in TOOLS}

def _rule(v, t: str) -> dict: return _tool(v, t in MONTHLY, 0 if t == "clean" else DEFAULT["freePerDay"], t == "clean")      # clean saves start with none free: the admin decides

def day_of(now_ms: int) -> int: return (now_ms + IST_MS) // DAY_MS      # the day turns at midnight in India

def _key(uid: str, tool: str, now_ms: int) -> str: return f"{uid}:{tool}:{day_of(now_ms)}"

def _month(uid: str, tool: str, now_ms: int) -> str:
    import datetime as dt
    return f"{uid}:{tool}:m{dt.datetime.fromtimestamp((now_ms + IST_MS) / 1000, dt.timezone.utc):%Y%m}"

def month_used(db: Session, uid: str, tool: str, now_ms: int) -> int:
    r = db.get(M.KV, ("maker_use", _month(uid, tool, now_ms))); return int((r.value or {}).get("n", 0)) if r is not None else 0

def used(db: Session, uid: str, tool: str, now_ms: int) -> int:
    r = db.get(M.KV, ("maker_use", _key(uid, tool, now_ms))); return int((r.value or {}).get("n", 0)) if r is not None else 0

BUY_READY = True      # the payment side exists (maker_pay.py: service credits). Whether anything is sold NOW is can_buy(); until then the app says "coming later": no price, no 402.
EXTRA_CODE = {"design": "maker.design_extra", "story": "maker.story_extra", "photo": "maker.photo_extra", "style": "maker.style_extra", "adpic": "maker.adpic_extra", "advid": "maker.advid_extra", "clean": "maker.clean_extra", "scene": "maker.scene_extra"}     # one unit = one more finished design / story; spent when /maker/use counts it

def can_buy(db: Session, u: M.User, rule: dict) -> bool:
    if not (BUY_READY and rule["paid"]): return False
    from . import maker_pay
    return maker_pay.ready(db, u)

def unlimited(db: Session, u: M.User, rule: dict, tool: str = "") -> bool:
    if is_staff(u) or (tool == "clean" and person_rule(db, u) == "free"): return True
    if not rule["plans"]: return False
    from .rji_plans import tier_of
    return tier_of(db, u) in rule["plans"]

def price_of_next(rule: dict, paid_so_far: int) -> int:
    """Paise for one more after the free ones: the slab's total for n+1 minus its total for n, so a graduated slab charges each step at its own rate."""
    if not rule["paid"]: return 0
    try:
        more = slabs.compute(rule["slab"], paid_so_far + 1)["total"]
        return more - (slabs.compute(rule["slab"], paid_so_far)["total"] if paid_so_far else 0)
    except slabs.SlabError: return 0

def status(db: Session, u: M.User, tool: str, now_ms: int) -> dict:
    rule = rules(db)[tool]; on = tool_on(db, u, tool); n = used(db, u.id, tool, now_ms) if on else 0; free = unlimited(db, u, rule, tool)
    left = max(0, rule["freePerDay"] - n); most = rule.get("perMonth") or 0; gone = month_used(db, u.id, tool, now_ms) if on and most else 0
    if most: left = min(left, max(0, most - gone))
    buy = on and can_buy(db, u, rule)
    return {"on": on, "usedToday": n, "freePerDay": rule["freePerDay"], "freeLeft": None if free else left, "unlimited": free,
            "paid": rule["paid"], "buyReady": buy,
            "nextPaise": price_of_next(rule, max(0, n - rule["freePerDay"])) if buy and not free and not left else 0, "balancePaise": SC.balance(db, u.id)["available"] if buy else 0, "ads": rule["ads"] and not free, **({"perMonth": most, "monthLeft": None if free or not most else max(0, most - gone)} if tool in MONTHLY else {}),
            **({"credits": packs_left(db, u.id, tool), "pack": rule["pack"] if buy else None} if "pack" in rule else {})}

def outputs(db: Session, u: M.User) -> dict:
    from .realtime import feature
    on = tool_on(db, u, "story")      # the names are written out so the switch check can read them
    return {"map": on and feature(db, u, "storyMap"), "timeline": on and feature(db, u, "storyTimeline"), "quiz": on and feature(db, u, "storyQuiz"), "comic": on and feature(db, u, "storyComic")}

def _need(db: Session, u: M.User, tool: str):
    if not tool_on(db, u, tool): raise HTTPException(403, "This isn't available right now")


# ---------------------------------------------------------------- the person
@router.get("/maker")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from . import maker_video
    now = M.now_ms(); return {**{t: status(db, u, t, now) for t in TOOLS}, "fromLink": feature(db, u, "makerFromLink"), "video": feature(db, u, "storyVideo") and tool_on(db, u, "story"),
            "raji": {t: maker_video.raji_may(db, u, t) for t in ("design", "story")}, "outputs": outputs(db, u), "library": tool_on(db, u, "design") and feature(db, u, "designLibrary")}

class UseIn(BaseModel):
    """payPaise: the price the person was shown and said yes to; nothing is ever spent without it. idem: one per finished item, so a repeat of the same request pays once."""
    tool: Literal["design", "story", "photo", "style", "adpic", "advid", "clean", "scene"]; payPaise: int | None = Field(None, ge=1, le=200_000); idem: str = Field("", max_length=60)

class PackIn(BaseModel): tool: Literal["clean"]; payPaise: int = Field(ge=1, le=200_000); idem: str = Field(min_length=8, max_length=60)

@router.post("/maker/pack")
def buy_pack(b: PackIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """Several at once for one price, paid with service credits like a single one. The person says yes to the exact price they were shown."""
    _need(db, u, b.tool); rule = rules(db)[b.tool]
    from . import maker_pay
    from .kvutil import kv_lock
    if not can_buy(db, u, rule) or not rule.get("pack"): raise HTTPException(403, "Packs aren't sold right now")
    r = kv_lock(db, "maker_pack", u.id, {})
    if not maker_pay.paid(db, u, b.tool + ".pack", b.idem):
        p = rule["pack"]
        if b.payPaise != p["paise"]: raise HTTPException(402, {"message": "The price has changed", "paise": p["paise"], "balancePaise": SC.balance(db, u.id)["available"]})
        o = maker_pay.charge(db, u, b.tool + ".pack", "maker.clean_pack", p["paise"], b.idem)
        r.value = {**(r.value or {}), b.tool: {**((r.value or {}).get(b.tool) or {}), o.id: p["n"]}}
    db.commit(); return status(db, u, b.tool, M.now_ms())

@router.post("/maker/use")
def use(b: UseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts one finished design or story. Free ones first; past them a paid tool answers 402 with the price until the person agrees to it, a free-only tool 429 until tomorrow."""
    _need(db, u, b.tool); now = M.now_ms(); rule = rules(db)[b.tool]; key = _key(u.id, b.tool, now)
    from . import maker_pay
    from .kvutil import kv_lock
    row = kv_lock(db, "maker_use", key, {"n": 0}); n = int((row.value or {}).get("n", 0))      # two first uses at once: neither fails, both count
    if b.idem and maker_pay.paid(db, u, b.tool, b.idem): return status(db, u, b.tool, now)      # this very one is paid and counted already: the answer was lost on the way
    most = rule.get("perMonth") or 0; month = kv_lock(db, "maker_use", _month(u.id, b.tool, now), {"n": 0}) if b.tool in MONTHLY else None; gone = int((month.value or {}).get("n", 0)) if month is not None else 0
    if not unlimited(db, u, rule, b.tool) and (n >= rule["freePerDay"] or (most and gone >= most)):
        if "pack" in rule and _take_pack(db, u.id, b.tool): db.commit(); return status(db, u, b.tool, now)      # one out of a bought pack: the free ones of the day are not touched
        price = price_of_next(rule, max(0, n - rule["freePerDay"])) if can_buy(db, u, rule) else 0
        if price <= 0 and not rule["freePerDay"]: raise HTTPException(429, "This isn't part of your plan.")
        if price <= 0: raise HTTPException(429, "This month's free ones are used. More next month." if most and gone >= most else "Today's free ones are used. More tomorrow.")
        if b.payPaise != price: raise HTTPException(402, {"message": "Today's free ones are used", "paise": price, "balancePaise": SC.balance(db, u.id)["available"]})
        maker_pay.charge(db, u, b.tool, EXTRA_CODE[b.tool], price, b.idem)
    row.value = {**(row.value or {}), "n": n + 1}
    if month is not None: month.value = {**(month.value or {}), "n": gone + 1}
    db.commit(); return status(db, u, b.tool, now)

# ---------------------------------------------------------------- a design as a PDF
PAGES_MM = {"adpic": (210, 297), "resume": (210, 297), "invitation": (148, 185), "card": (89, 51), "photo": (127, 127), "compare": (120, 150), "slide": (120, 150), "look": (120, 150), "style": (210, 297)}      # A4; a card that fits an envelope; a visiting card; a 5 inch square
PNG_MAX_B64 = 8_000_000; SIDE_MAX = 2600

MORE_PAGES = 9
class PdfIn(BaseModel):
    kind: str = Field(max_length=24); png: str = Field(min_length=100, max_length=PNG_MAX_B64)
    more: list[str] = Field(default=[], max_length=MORE_PAGES)      # the other slides of a story, in order; only for kind slide

def design_pdf(kind: str, pngs: list[bytes]) -> bytes:
    """The pictures the phone drew, one on each page of the kind's size. Each is read as a picture and written out again, so nothing but pixels goes into the file."""
    import io
    from PIL import Image
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    w, h = (x * mm for x in PAGES_MM[kind]); out = io.BytesIO(); c = canvas.Canvas(out, pagesize=(w, h)); c.setTitle("Made with LoopVib")
    for png in pngs:
        try:
            im = Image.open(io.BytesIO(png))
            if im.format != "PNG" or max(im.size) > SIDE_MAX or min(im.size) < 50: raise ValueError
            im.load()
        except Exception: raise HTTPException(422, "That picture can't be made into a PDF")
        if im.mode in ("RGBA", "LA", "P"): flat = Image.new("RGB", im.size, "white"); flat.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[3]); im = flat
        else: im = im.convert("RGB")
        k = min(w / im.width, h / im.height); dw, dh = im.width * k, im.height * k
        c.drawImage(ImageReader(im), (w - dw) / 2, (h - dh) / 2, dw, dh); c.showPage()
    c.save(); return out.getvalue()

@router.post("/maker/design/pdf")
def make_pdf(b: PdfIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """One design as a PDF. Counting and paying are /maker/use; this only wraps the picture and keeps nothing."""
    import base64, binascii
    _need(db, u, "story" if b.kind == "slide" else "photo" if b.kind == "look" else "style" if b.kind == "style" else "adpic" if b.kind == "adpic" else "design")
    if b.kind not in PAGES_MM: raise HTTPException(422, "That page size is not known")
    if b.more and b.kind != "slide": raise HTTPException(422, "Only a story has more than one page")
    if sum(len(x) for x in (b.png, *b.more)) > PNG_MAX_B64: raise HTTPException(413, "Too large. Use fewer slides.")
    try: raw = [base64.b64decode(x, validate=True) for x in (b.png, *b.more)]
    except (binascii.Error, ValueError): raise HTTPException(422, "That picture can't be made into a PDF")
    return {"pdf": base64.b64encode(design_pdf(b.kind, raw)).decode(), "pages": len(raw)}

class LinkIn(BaseModel): url: str = Field(min_length=8, max_length=500); tool: Literal["design", "story"]

def _points(text: str | None) -> list[str]:
    out = [p.strip() for p in re.split(r"(?<=[.!?।])\s+|\s[|·•]\s", text or "") if len(p.strip()) > 3]
    return [p[:160] for p in out[:6]]

def outline(read: dict) -> dict:
    """What a design or a story may start from: the page's own public words and where they came from. No picture, video or sound."""
    site = read.get("siteName") or read.get("domain") or ""
    return {"title": read.get("title"), "about": read.get("description"), "points": _points(read.get("description")),
            "site": site, "source": read.get("url"), "credit": f"Source: {site}" if site else None}

@router.post("/maker/from-link")
def from_link(b: LinkIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .ratelimit import enforce_write, client_ip
    from . import link_preview
    _need(db, u, b.tool)
    if not feature(db, u, "makerFromLink"): raise HTTPException(403, "Making from a link is turned off")
    enforce_write("link_preview", u.id, client_ip(req))
    out = outline(link_preview.fetch(db, b.url))
    if not out["title"] and not out["about"]: raise HTTPException(422, "That page shows nothing we can read. Type what it is about instead.")
    return out


# ---------------------------------------------------------------- the admin
class ToolIn(BaseModel):
    freePerDay: int = Field(ge=0, le=1000); paid: bool = False; slab: dict | None = None; ads: bool = False
    plans: list[Literal["plus", "pro", "business", "enterprise"]] = Field(default_factory=list, max_length=4)

class MonthIn(ToolIn): perMonth: int = Field(0, ge=0, le=30_000)
class Pack(BaseModel): n: int = Field(ge=2, le=1000); paise: int = Field(ge=1, le=200_000)
class CleanIn(MonthIn): pack: Pack | None = None
class RulesIn(BaseModel): design: ToolIn; story: ToolIn; photo: ToolIn | None = None; style: ToolIn | None = None; adpic: MonthIn | None = None; advid: MonthIn | None = None; clean: CleanIn | None = None; scene: ToolIn | None = None      # None: as it is

def overview(db: Session) -> dict:
    from .config_resolver import resolve
    f = resolve(db, None)["features"]
    return {"switches": {k: f.get(k) is True for k in KEYS}, "rules": rules(db), "plans": list(PLANS), "slabTypes": list(slabs.TYPES)}

def _price_text(slab: dict) -> str:
    """The price as the second person reads it: the first ones, each in rupees."""
    one = {"paid": True, "slab": slab}; p = [price_of_next(one, n) for n in (0, 1, 9, 99)]
    return "free" if not any(p) else ", ".join(f"no. {n} ₹{x / 100:g}" for n, x in zip((1, 2, 10, 100), p))

def _pack_text(r: dict) -> str: return f", a pack of {r['pack']['n']} for ₹{r['pack']['paise'] / 100:g}" if r.get("pack") else ""

class SwitchIn(BaseModel): key: Literal["designMaker", "storyMaker", "photoMaker", "myStyle", "makerFromLink", "storyMap", "storyTimeline", "storyQuiz", "storyComic", "storyVideo", "designLibrary", "photoVideo", "adPictures", "adPictureVideo", "cleanSaves", "adPictureMark", "story3d", "story3dInvite"]; on: bool

@router.put("/admin/maker/switch")
def admin_switch(b: SwitchIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Through the one place that saves settings (lock, history, undo, audit log), as the map switches do."""
    from .travel import _set
    _set(db, "base", b.key, b.on, a); return overview(db)

@router.get("/admin/maker")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)): return overview(db)

@router.put("/admin/maker")
def admin_put(b: RulesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A price people pay (turning "paid" on, or another price while it is on) waits for a second finance person, also while maker-checker is off."""
    from . import makerchecker as MC
    v = b.model_dump(); v["photo"] = v["photo"] or rules(db)["photo"]; v["style"] = v["style"] or rules(db)["style"]
    for t in (*MONTHLY, "scene"): v[t] = v[t] or rules(db)[t]
    for t in TOOLS:
        if v[t]["slab"] is not None:
            try: slabs.validate(v[t]["slab"])
            except slabs.SlabError as e: raise HTTPException(422, f"{t}: {e}")
        if v[t]["paid"] and v[t]["slab"] is None: raise HTTPException(422, f"{t}: set a price before turning paid on")
    was = rules(db); new = {t: _rule(v[t], t) for t in TOOLS}
    money = [t for t in TOOLS if new[t]["paid"] and (not was[t]["paid"] or was[t]["slab"] != new[t]["slab"] or was[t].get("pack") != new[t].get("pack"))]
    if money and (g := MC.gate(db, a, "policy", "maker.rules", {"rules": v, "seen": was}, 0, "; ".join(f"{t} maker, one more after {new[t]['freePerDay']} free: {_price_text(new[t]['slab'])}{_pack_text(new[t])}" for t in money), always=True)): return g
    db.merge(M.KV(ns="settings", key="maker", value=v))
    audit(db, a.handle, "maker.rules", ", ".join(f"{t}: {v[t]['freePerDay']} free a day, {'paid' if v[t]['paid'] else 'free only'}" for t in TOOLS)); db.commit()
    return overview(db)

def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .kvutil import kv_lock
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); kv_lock(db, "settings", "maker", {})      # two approvals at once: one after the other
        if rules(db) != p["seen"]: raise HTTPException(409, "These rules changed since the request. Ask again.")
        return admin_put(RulesIn(**p["rules"]), ap, db)
    MC.register("maker.rules")(do)
_register()
