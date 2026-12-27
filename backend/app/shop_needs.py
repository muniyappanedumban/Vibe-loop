"""Which papers a store needs, by kind (owner, 16 Dec): food needs FSSAI, also food in a grocery; GST is always optional; every other kind opens without a licence; what the law licenses (medicine) stays closed until
staff open that kind. Who checks: RAJI (readable, the name fits, the number has the right form, not ended), a person, or both. We never say "checked by the government".
The papers themselves are in the Trust vault (trust_docs). RAJI's answer is written by vibeloop10's reader with said(): for exactly that file, so a new file is looked at again."""
from sqlalchemy import or_, select, true
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .crypto_store import decrypt
from .kvutil import kv_put

NAMES = {"fssai": "FSSAI licence or registration", "gstin": "GST number", "udyam": "Udyam", "business_reg": "Business registration", "regulator_licence": "Licence for this kind", "professional_licence": "Professional licence", "shop_proof": "Photo of the shop"}
CHECKS = ("raji", "person", "both"); NS = "shoppaper"
# Where neither the kind nor one above it says anything. Keys: the first word of a kind's code or of a store's kind.
START = {**{k: {"papers": {"fssai": "needed", "gstin": "optional"}, "by": "both"} for k in ("food", "homefood", "home-food", "kitchen", "cloud-kitchen", "restaurant", "cafe", "bakery", "sweets")},
         **{k: {"papers": {"regulator_licence": "needed"}, "by": "person", "closed": True} for k in ("medicine", "pharmacy", "health-medicine")}}
BRAND_FIRST = ("fashion", "clothes", "shoes", "phones", "electronics", "watches", "bags", "beauty")      # where nothing is said: copies are common here. Other kinds: no hold, the report button and a look after a report
PLAIN = {"papers": {"gstin": "optional"}, "by": "raji", "closed": False}

def rule(db: Session, kind: str | None, kinds: dict | None = None) -> dict:
    """{"papers": {code: needed | optional}, "by", "closed"} of a kind with what it takes from the kinds above."""
    chain = []; get = (lambda i: kinds.get(i)) if kinds is not None else (lambda i: db.get(S.ShopKind, i)); k = get(kind) if kind else None
    while k and len(chain) < 6: chain.append(k); k = get(k.parent_id) if k.parent_id else None
    first = START.get((kind or "").split(".")[0], PLAIN); own = any(k.needs or k.checked_by for k in chain); out = {"papers": dict((PLAIN if own else first)["papers"]), "by": first["by"], "closed": bool(first.get("closed")) and not any(k.checked_by and not k.closed for k in chain)}
    for k in reversed(chain):      # the nearest one has the last word
        for n in k.needs or []: p, how = (n, "needed") if isinstance(n, str) else (n["paper"], n.get("how", "needed")); out["papers"][p] = how
        if k.checked_by: out["by"] = k.checked_by
        elif k.needs and any(n == "fssai" for n in k.needs): out["by"] = "both"
        out["closed"] |= k.closed
    out["papers"] = {p: h for p, h in out["papers"].items() if h in ("needed", "optional")}; return out

def brand_first(db: Session, kind: str | None) -> bool:
    k = db.get(S.ShopKind, kind) if kind else None; n = 0
    while k and n < 6:
        if k.brand_first is not None: return k.brand_first
        k = db.get(S.ShopKind, k.parent_id) if k.parent_id else None; n += 1
    return any(w in BRAND_FIRST for w in (kind or "").split("."))

def brand_ok(db: Session, s: S.ShopStore, i: S.ShopItem, title: str) -> bool:
    """A brand staff said no to is never shown. Another one waits for its paper only in the kinds the admin chose."""
    from .shop_brands import state
    st = state(db, s.id, i.brand, title); return st in ("none", "yes") or (st != "no" and not brand_first(db, i.kind_id or s.kind))

def said(db: Session, uid: str, paper: str, doc_id: str, ok: bool, why: str = "") -> None:
    """RAJI's answer for one file of the owner. The caller commits."""
    kv_put(db, NS, f"{uid}:{paper}", {"doc": doc_id, "ok": bool(ok), "why": why[:300], "at": M.now_ms()})

def paper(db: Session, uid: str, code: str, by: str) -> dict:
    """{"paper", "name", "state": missing | looking | again | ended | right, "until", "why", "doc"}"""
    from .trust_models import TrustDoc
    ds = list(db.scalars(select(TrustDoc).where(TrustDoc.user_id == uid, TrustDoc.kind == code, TrustDoc.status != "withdrawn").order_by(TrustDoc.at.desc()))); now = M.now_ms(); base = {"paper": code, "name": NAMES.get(code, code), "until": None, "why": None, "doc": None, "at": ds[0].at if ds else None, "tries": ds[0].tries if ds else 0, "second": bool(ds and ds[0].second_why)}
    if not ds: return {**base, "state": "missing"}
    best = None
    for d in ds:      # an older one that is right counts while the new one is being looked at
        r = db.get(M.KV, (NS, f"{uid}:{code}")); v = r.value if r and r.value.get("doc") == d.id else None; yes = d.status in ("accepted", "old") or (by == "raji" and bool(v and v["ok"]) and d.status not in ("refused", "reupload"))
        st = "ended" if d.status == "expired" or (d.valid_until and d.valid_until <= now) else "right" if yes else "again" if d.status in ("refused", "reupload") or (v and not v["ok"]) else "looking"
        x = {**base, "state": st, "until": d.valid_until, "why": (d.reason or (v or {}).get("why") or None) if st == "again" else None, "doc": d.id}
        if best is None or (st == "right" and best["state"] != "right"): best = x
    return best

def kinds_of(db: Session, s: S.ShopStore) -> list[str]: return list(dict.fromkeys([s.kind, *db.scalars(select(S.ShopItem.kind_id).where(S.ShopItem.store_id == s.id, S.ShopItem.kind_id.isnot(None), S.ShopItem.state.in_(("waiting", "live"))).distinct())]))
def look(db: Session, s: S.ShopStore, kinds: list[str] | None = None) -> dict:
    from .shop_paper_rules import asked
    """The whole list of a store: {"papers": [...], "by", "closed", "ok"}. ok = every needed paper is right and no kind is closed."""
    rs = [rule(db, k) for k in (kinds if kinds is not None else kinds_of(db, s))] or [PLAIN]; need: dict[str, str] = {}
    for r in rs:
        for p, h in r["papers"].items(): need[p] = "needed" if "needed" in (h, need.get(p)) else h
    by = "both" if any(r["by"] == "both" for r in rs) else "person" if any(r["by"] == "person" for r in rs) else "raji"; more = {x["key"]: x for x in asked(db, "store", s)}; ps = [{**paper(db, s.owner_id, p, by), "how": h} for p, h in need.items() if p not in more or h == "needed"]; shut = any(r["closed"] for r in rs)
    for c, x in more.items():      # what the admin asks besides: for everyone, a place, this store or this person
        had = next((p for p in ps if p["paper"] == c), None); add = {"ask": x["why"] or None, "by": x["checkedBy"], "due": x["until"], "photo": x["photo"], "number": x["number"], "ends": x["ends"]}
        if had: had.update(add)
        else:
            p = paper(db, s.owner_id, c, x["checkedBy"]); again = x["againDays"] and p["state"] == "right" and p["at"] + x["againDays"] * B.DAY < M.now_ms()
            ps.append({**p, **({"state": "ended", "why": "We ask for this paper again after some time"} if again else {}), "name": x["name"], "how": x["level"], **add})
    ps.sort(key=lambda p: (p["how"] != "needed", p["name"])); return {"papers": ps, "by": by, "closed": shut, "ok": not shut and all(fine(p) for p in ps)}

def fine(p: dict) -> bool:
    """Right, not needed, or asked with a day that hasn't come yet."""
    return p["state"] == "right" or p["how"] != "needed" or bool(p.get("due") and p["due"] > M.now_ms())

def stop(db: Session, s: S.ShopStore, kind: str | None) -> str | None:
    """Why a product of this kind can't be shown yet, or None."""
    r = look(db, s, [kind] if kind else []) if kind else None
    if not r or r["ok"]: return None
    return "This kind isn't open yet" if r["closed"] else "Add your " + next(p["name"] for p in r["papers"] if not fine(p))

def sweep(db: Session) -> dict:
    """A needed paper that ended: no new orders until a new one is right. A notification 30 and 7 days before, each once."""
    now = M.now_ms(); n = {"told": 0, "stopped": 0}; ks = {k.id: k for k in db.scalars(select(S.ShopKind))}; strict = [k for k in {*ks, *START} if "needed" in rule(db, k, ks)["papers"].values()]
    from .shop_paper_rules import ONE, _rules
    wide = [g["who"] for g in _rules(db).values() if g.get("on") and g["side"] == "store" and g["level"] == "needed"]; ids = list(db.scalars(select(S.ShopStore.id).where(S.ShopStore.state.in_(("open", "paused")), or_(S.ShopStore.kind.in_(strict), *([true()] if "IN" in wide else []), S.ShopStore.state_code.in_(wide), S.ShopStore.district.in_(wide), S.ShopStore.id.in_([w[6:] for w in wide if w.startswith("store:")]), *[S.ShopStore.kind.startswith(w[5:]) for w in wide if w.startswith("kind:")], S.ShopStore.owner_id.in_(select(M.KV.key).where(M.KV.ns == ONE)), S.ShopStore.settings["paperEnded"].as_string().isnot(None), select(S.ShopItem.product_id).where(S.ShopItem.store_id == S.ShopStore.id, S.ShopItem.state == "live", S.ShopItem.kind_id.in_(strict)).exists()))))
    for i in ids:
        s = db.get(S.ShopStore, i, with_for_update=True, populate_existing=True); v = dict(s.settings or {}); r = look(db, s); gone = next((p for p in r["papers"] if not fine(p) and (p["state"] == "ended" or p.get("due"))), None)
        if gone and not v.get("paperEnded"): s.settings = {**v, "paperEnded": gone["paper"]}; n["stopped"] += 1; B.tell(db, s.owner_id, "A paper has ended", f"{s.name} takes no new orders until the new one is right: {gone['name']}", "ShopStoreHome", s.id)
        elif v.get("paperEnded") and not gone and r["ok"]: v.pop("paperEnded"); s.settings = v; B.tell(db, s.owner_id, "Your store is open again", s.name, "ShopStoreHome", s.id)
        for p in r["papers"]:
            for d in (7, 30):
                if p["how"] == "needed" and p["state"] == "right" and p["until"] and 0 < p["until"] - now <= d * B.DAY:
                    mark = f"{p['doc']}:{d}"; told = v.get("told") or []
                    if mark not in told: v["told"] = [*told, mark][-10:]; s.settings = v; n["told"] += 1; B.tell(db, s.owner_id, "A paper ends soon", f"{p['name']}: {d} days or less. Add the new one now.", "ShopStoreHome", s.id)
                    break
        db.commit()
    return n

def read(db: Session, s: S.ShopStore, code: str) -> dict:
    """RAJI looks at the paper in the vault, on the server. Words of a phone never count. What it can't read, a person looks at. The caller commits."""
    from . import shop_reading as R
    from .trust_models import TrustDoc
    p = next((p for p in look(db, s)["papers"] if p["paper"] == code), None); d = db.get(TrustDoc, p["doc"]) if p and p["doc"] else None; o = db.get(M.User, s.owner_id)
    if d is None or p["state"] != "looking": return {"paper": p, "says": []}
    text = R.text_of(d)
    if text is None: return {"paper": p, "says": ["A person will look at this paper"]}
    r = R.check(code, text, [s.name, o.name], s.pin); f = r["fits"]; number = decrypt(d.number_enc) if d.number_enc else None; same = number is None or number in r["numbers"]
    ok = r["readable"] and f["name"] is True and f["form"] is True and f["time"] is not False and same; says = R.says(code, r) + ([] if same else ["The number on the photo isn't the number you typed."])
    if ok or f["name"] is False or f["time"] is False or not r["readable"] or not same: said(db, s.owner_id, code, d.id, ok, " ".join(says)); db.flush()
    return {"paper": next(x for x in look(db, s)["papers"] if x["paper"] == code), "says": says}
