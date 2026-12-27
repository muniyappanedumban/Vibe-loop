"""contentPlan (owner 27 Dec; under `shop`, OFF): twelve weeks of what a store can show, with a first text from RAJI. Part of the page "Grow my store".
  GET  /shop/stores/{sid}/plan12                     the twelve weeks, worked out from the store's own products, or {"from": null} before it is begun
  POST /shop/stores/{sid}/plan12                     begins this week; again: a new plan, the old texts go
  POST /shop/stores/{sid}/plan12/{n}/draft {lang}    a text for that week (en, ta, ml). RAJI writes on our own computers only (prefer server); without RAJI a ready sentence
  PUT  /shop/stores/{sid}/plan12/{n} {text?, done?}  the store's own words, and "done"
NOTHING IS POSTED FROM HERE: the app opens the ordinary new-post page with the text in it, and a person posts.
Facts and prices come from the store's live products (shop_growth.feed_items). A text with a number that isn't in them is dropped. When a price changed since the text was written, the week says so.
Festival weeks are those of the festival planner (ad_tools.festivals, adsFestival), so only days a person checked; on such a day nothing is sold.
KV "storeplan" <store> = {owner, from: Monday, weeks: {n: {text, lang, by: raji | words | you, done, price, productId}}}"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-growth"]); WRITE = write_limit("shop"); PART, NS, WEEKS = "contentPlan", "storeplan", 12; Lang = Literal["en", "ta", "ml"]; N = Path(ge=1, le=WEEKS)
SA.PARTS[PART] = ("12 weeks of posts", "A plan of what a store can show, with a first text. Nothing is posted by itself.", "Growth"); BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "normal", [SA.MASTER]))
TOPICS = ("product", "people", "product", "ask", "product", "making", "product", "thanks", "product", "ask", "product", "people")      # half the weeks show a product, the others the store itself
# said out loud, the way a shopkeeper talks; no claim, no number but the price
SAY = {"en": {"product": "Have you tried our {p}? {price}Come and have a look at {s}.", "price": "It is ₹{r}. ", "people": "Hello from {s}. Today we show you who packs your orders.", "ask": "What should we bring to {s} next? Tell us in the comments.", "making": "People ask us how we work at {s}. Come, we show you.",
              "thanks": "Thank you for buying from {s}. What did you like most?", "festival": "{f} wishes from all of us at {s}."},
       "ta": {"product": "எங்க {p} பார்த்தீங்களா? {price}ஒரு தடவை {s} வந்து பாருங்க.", "price": "விலை ₹{r}. ", "people": "{s}-லிருந்து வணக்கம். உங்க ஆர்டரை யார் பேக் பண்றாங்கன்னு இன்னைக்கு காட்டுறோம்.", "ask": "{s}-ல அடுத்து என்ன கொண்டு வரலாம்? கமெண்ட்ல சொல்லுங்க.", "making": "{s}-ல நாங்க எப்படி வேலை செய்றோம்னு நிறைய பேர் கேக்குறாங்க. வாங்க, காட்டுறோம்.",
              "thanks": "{s}-ல வாங்கினதுக்கு நன்றி. உங்களுக்கு எது ரொம்ப பிடிச்சது?", "festival": "{s} சார்பா எல்லாருக்கும் {f} வாழ்த்துகள்."},
       "ml": {"product": "ഞങ്ങളുടെ {p} കണ്ടോ? {price}ഒന്ന് {s}-ൽ വന്നു നോക്കൂ.", "price": "വില ₹{r}. ", "people": "{s}-ൽ നിന്ന് നമസ്കാരം. നിങ്ങളുടെ ഓർഡർ ആരാണ് പാക്ക് ചെയ്യുന്നതെന്ന് ഇന്ന് കാണിക്കാം.", "ask": "{s}-ൽ അടുത്തതായി എന്തു കൊണ്ടുവരണം? കമന്റിൽ പറയൂ.", "making": "{s}-ൽ ഞങ്ങൾ എങ്ങനെ ജോലി ചെയ്യുന്നു എന്ന് പലരും ചോദിക്കാറുണ്ട്. വരൂ, കാണിക്കാം.",
              "thanks": "{s}-ൽ നിന്ന് വാങ്ങിയതിന് നന്ദി. ഏതാണ് ഏറ്റവും ഇഷ്ടപ്പെട്ടത്?", "festival": "{s}-ലെ എല്ലാവരുടെയും {f} ആശംസകൾ."}}
NAME = {"en": "English", "ta": "Tamil in Tamil script", "ml": "Malayalam in Malayalam script"}; ABOUT = {"product": "show this product", "people": "show who works in the store", "ask": "ask people what the store should bring next", "making": "show how the store works", "thanks": "thank the buyers and ask what they liked", "festival": "festival wishes, without selling anything"}


def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = B.store_of(db, u, sid, "products")
    if not (B.on(db, u, "shop", s) and B.on(db, u, PART, s)): raise HTTPException(404, "Not available")
    return s
def _today() -> dt.date: return dt.datetime.now(B.IST).date()

def products(db: Session, sid: str) -> list[dict]:
    """The store's live products that are there to sell, what sold most in 90 days first."""
    from .shop_growth import feed_items
    P, O, L = S.ShopOrderPart, S.ShopOrder, S.ShopOrderLine
    sold = dict(db.execute(select(L.product_id, func.sum(L.qty)).join(P, P.id == L.part_id).join(O, O.id == P.order_id).where(P.store_id == sid, P.state == "delivered", O.at >= M.now_ms() - 90 * B.DAY).group_by(L.product_id)).all())
    return sorted((x for x in feed_items(db, sid, 200) if x["stock"] != 0), key=lambda x: (-int(sold.get(x["id"], 0)), x["title"], x["id"]))[:WEEKS]

def festivals(db: Session, u: M.User, s: S.ShopStore) -> list[dict]:
    from .ad_tools import festivals as F
    try: return F(state=s.state_code if len(s.state_code or "") == 2 else "", u=u, db=db)["items"]
    except HTTPException: return []      # the festival planner is off for this person

def weeks(db: Session, u: M.User, s: S.ShopStore, v: dict) -> list[dict]:
    start = dt.date.fromisoformat(v["from"]); have = products(db, s.id); live = {x["id"]: x for x in have}; days = festivals(db, u, s); out = []; i = 0
    for n in range(1, WEEKS + 1):
        a = start + dt.timedelta(days=7 * (n - 1)); b = a + dt.timedelta(days=6); w = (v.get("weeks") or {}).get(str(n)) or {}; topic = TOPICS[n - 1]; p = None; f = next((x for x in days if a.isoformat() <= x["date"] <= b.isoformat()), None)
        if topic == "product":
            p = live.get(w.get("productId")) or (have[i % len(have)] if have else None); i += 1
        if f: topic, p = "festival", None
        out.append({"n": n, "from": a.isoformat(), "to": b.isoformat(), "topic": topic, "product": {"id": p["id"], "name": p["title"], "price": p["price"], "picture": p["picture"]} if p else None, "festival": {"name": f["name"], "date": f["date"]} if f else None,
                    "text": w.get("text") or "", "lang": w.get("lang"), "by": w.get("by"), "done": bool(w.get("done")), "missing": topic == "product" and not p,
                    "changed": bool(w.get("text")) and (w.get("topic") != topic or (topic == "product" and (not p or w.get("productId") != p["id"] or w.get("price") != p["price"])))})
    return out
def _view(db: Session, u: M.User, s: S.ShopStore) -> dict:
    r = db.get(M.KV, (NS, s.id)); t = _today()
    return {"from": r.value["from"], "today": t.isoformat(), "weeks": weeks(db, u, s, r.value)} if r else {"from": None, "today": t.isoformat(), "weeks": []}

@router.get("/shop/stores/{sid}/plan12")
def plan(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, u, _store(db, u, sid))

@router.post("/shop/stores/{sid}/plan12")
def begin(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, u, sid); t = _today(); r = kv_lock(db, NS, s.id); r.value = {"owner": s.owner_id, "from": (t - dt.timedelta(days=t.weekday())).isoformat(), "weeks": {}}
    db.commit(); return _view(db, u, s)

def _put(db: Session, s: S.ShopStore, n: int, **f) -> None:
    r = kv_lock(db, NS, s.id)
    if not r.value.get("from"): raise HTTPException(404, "Begin the plan first")
    ws = dict(r.value.get("weeks") or {}); ws[str(n)] = {**(ws.get(str(n)) or {}), **f}; r.value = {**r.value, "weeks": ws}; db.commit()

def rupees(paise: int) -> str: return f"{paise // 100:,}" if paise % 100 == 0 else f"{paise / 100:,.2f}"
def ready(w: dict, s: S.ShopStore, lang: str) -> str:
    t, p = SAY[lang], w["product"]; price = t["price"].format(r=rupees(p["price"])) if p and p["price"] else ""
    return t[w["topic"]].format(s=s.name, p=p["name"] if p else "", price=price, f=w["festival"]["name"] if w["festival"] else "")

def raji(db: Session, u: M.User, w: dict, s: S.ShopStore, lang: str) -> str | None:
    """RAJI's own words from the same facts, or None. Our own computers only; a number or a word that isn't allowed drops it."""
    from . import rji_models
    from .rji_ai import gate
    from .rji_biz import keeps_to_facts
    from .rji_extra import allowed, config
    facts = f"Store: {s.name}. To do: {ABOUT[w['topic']]}." + (f" Product: {w['product']['name']}." + (f" Price: ₹{rupees(w['product']['price'])}." if w["product"]["price"] else "") if w["product"] else "") + (f" Festival: {w['festival']['name']}." if w["festival"] else "")
    rule = f"Write one short post for a small shop in India, in {NAME[lang]}, two or three short sentences, the way the shopkeeper would say it out loud to a customer. Use only the facts given. Never add a price, number, offer, place, health claim or promise that is not written there. No hashtags. Only the text."
    try:
        g = gate(db, u, "chat"); got = rji_models.generate(db, u, g["tier"], [{"from": "system", "text": rule}, {"from": "user", "text": facts}], prefer="server")
    except Exception: return None      # RAJI is off, used up or not answering: the ready sentence
    t = " ".join(((got or {}).get("text") or "").split()).strip("\"“”"); return t if 10 <= len(t) <= 400 and keeps_to_facts(t, facts) and allowed(t, config(db)["notAllowed"]) else None

class DraftIn(BaseModel): lang: Lang = "en"
@router.post("/shop/stores/{sid}/plan12/{n}/draft")
def draft(b: DraftIn, sid: str, n: int = N, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); r = db.get(M.KV, (NS, s.id))
    if not r: raise HTTPException(404, "Begin the plan first")
    w = weeks(db, u, s, r.value)[n - 1]
    if w["missing"]: raise HTTPException(409, "Add a product to your store first")
    t = raji(db, u, w, s, b.lang); p = w["product"]; _put(db, s, n, text=t or ready(w, s, b.lang), lang=b.lang, by="raji" if t else "words", topic=w["topic"], productId=p["id"] if p else None, price=p["price"] if p else None); return _view(db, u, s)

class WeekIn(BaseModel): text: str | None = Field(None, max_length=600); done: bool | None = None
@router.put("/shop/stores/{sid}/plan12/{n}")
def week(b: WeekIn, sid: str, n: int = N, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, u, sid); r = db.get(M.KV, (NS, s.id))
    if not r: raise HTTPException(404, "Begin the plan first")
    w = weeks(db, u, s, r.value)[n - 1]; p = w["product"]; f: dict = {}
    if b.text is not None: f = {"text": b.text.strip(), "by": "you", "topic": w["topic"], "productId": p["id"] if p else None, "price": p["price"] if p else None}
    if b.done is not None: f["done"] = b.done
    if f: _put(db, s, n, **f)
    return _view(db, u, s)

def erase(db: Session, uid: str) -> None: db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))))
