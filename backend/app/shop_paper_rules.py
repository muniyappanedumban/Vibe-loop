"""Which papers are asked besides those of a kind (owner 16 Dec 12:50: "new papers can be added at any time, for everyone, a kind, a place or one person").

    asked(db, "store", store=s)      [{key, name, level: needed | optional, photo, number, ends, againDays, checkedBy, why, until}]: only what the admin added here
    asked(db, "driver", user=u, place={"state": "TN", "district": "TN:salem"})
The papers of a kind (food: FSSAI) stay in shop_needs.rule(); shop_needs.look() joins the two, and "not asked" here never takes a kind's own paper away. The papers themselves are in the
Trust vault (trust_docs), where a person who may open papers looks at them; here only the rules, how they stand, and the answer. GST and Udyam are never more than optional.
The closest rule wins: the person or the store asked by name, the store's kind, the city, the state, everyone."""
import datetime as dt
import re
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_times as T, trust as TR
from .kvutil import kv_lock
from .trust_models import DOC_KINDS, NEVER_NEEDED, TrustDoc

NS, KEY, ONE = "shop", "papers", "shoppaperask"      # ONE: what one person was asked for, key = the person
SIDES = {"store": "Stores", "driver": "Delivery people", "buyer": "Buyers", "creator": "Creators"}
NAMES = {"pan": "PAN", "aadhaar": "Aadhaar, last 4 digits only", "passport": "Passport", "driving_licence": "Driving licence", "voter_id": "Voter card", "gstin": "GST number", "udyam": "Udyam", "bank": "Bank account", "business_reg": "Business registration",
         "professional_licence": "Professional licence", "charity_reg": "Charity registration", "selfie": "Own photo", "regulator_licence": "Licence for this kind", "shop_proof": "Photo of the shop", "fssai": "FSSAI licence or registration"}
LEVEL = [["needed", "Needed"], ["optional", "Optional"], ["no", "Not asked"]]; BY = {"raji": "RAJI", "person": "A person", "both": "RAJI, then a person"}; IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
WHY = ["The photo is not clear. Take it again in good light", "The name is not the same as in your account", "The number does not match the photo", "This paper has ended. Add the new one", "A page or a side is missing", "This is another paper than the one we asked for"]      # ready reasons, in plain words

def _rules(db: Session) -> dict[str, dict]:
    r = db.get(M.KV, (NS, KEY), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _one(db: Session, uid: str) -> dict[str, dict]:
    r = db.get(M.KV, (ONE, uid), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def name_of(db: Session, code: str) -> str:
    return NAMES.get(code) or next((g["name"] for g in _rules(db).values() if g["paper"] == code), code)
def known(db: Session, code: str) -> bool:
    """May a paper with this code be added in the vault? (trust.add_doc) The ones the admin made begin with own-."""
    return code in DOC_KINDS or any(g["paper"] == code for g in _rules(db).values()) or bool(code.startswith("own-") and db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ONE, M.KV.value[code].is_not(None))))

def _shape(code: str, g: dict) -> dict:
    return {"key": code, "name": NAMES.get(code) or g["name"], "level": "optional" if code in NEVER_NEEDED else g["level"], "photo": g.get("photo", True), "number": g.get("number", False), "ends": g.get("ends", False), "againDays": g.get("again"),
            "checkedBy": g.get("by") or "person", "why": g.get("why") or "", "until": g.get("until")}

def asked(db: Session, side: str, store: S.ShopStore | None = None, user: M.User | None = None, place: dict | None = None) -> list[dict]:
    p = place or {}; state, city = (store.state_code, store.district) if store else (p.get("state"), p.get("district")); near = ["IN", *(k for k in (state, city) if k)]
    if store: near += ([f"kind:{store.kind.split('.')[0]}", f"kind:{store.kind}"] if store.kind else []) + [f"store:{store.id}"]
    best: dict[str, tuple[int, dict]] = {}
    for g in _rules(db).values():
        if g.get("on") and g["side"] == side and g["who"] in near:
            n = max(i for i, k in enumerate(near) if k == g["who"])
            if g["paper"] not in best or n >= best[g["paper"]][0]: best[g["paper"]] = (n, g)
    uid = user.id if user else store.owner_id if store else None
    for code, g in (_one(db, uid) if uid else {}).items():
        if g["side"] == side and g.get("store") in (None, store.id if store else None): best[code] = (99, g)
    return sorted((_shape(c, g) for c, (_, g) in best.items() if g["level"] != "no"), key=lambda x: (x["level"] != "needed", x["name"]))


# ---------------------------------------------------------------- what to ask
WHO = [["everyone", "Everyone"], ["kind", "One kind of store"], ["place", "A state or city"], ["store", "One store"]]
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
def _choices(db: Session) -> list: return [*([k, NAMES[k]] for k in NAMES if k in DOC_KINDS), *([c, n] for c, n in {g["paper"]: g["name"] for g in _rules(db).values() if g["paper"] not in NAMES}.items()), ["new", "A new paper"]]
def _fields(db: Session, g: dict | None = None) -> list[dict]:
    g = g or {}; who, _, which = (g.get("who") or "everyone").partition(":"); who, which = ("everyone", None) if who in ("IN", "everyone") else (who, which) if who in ("kind", "store") else ("place", g["who"])
    return [*([] if g else [_f("paper", "Paper", "choice", True, choices=_choices(db)), _f("name", "Name of a new paper", note="Only for a new paper"), _f("side", "For", "choice", True, choices=[list(x) for x in SIDES.items()])]), _f("who", "Where", "choice", True, choices=WHO, value=who),
            _f("which", "Which one", note="Empty for everyone. TN, TN:salem, a kind's code, or the number of a store", value=which), _f("level", "How", "choice", True, choices=LEVEL, value=g.get("level")), _f("photo", "Photo", "switch", value=g.get("photo", True)), _f("number", "Number", "switch", value=g.get("number", False)),
            _f("ends", "Has an end date", "switch", value=g.get("ends", False)), _f("again", "Ask again after, days", "number", note="Empty: never. 30 to 3650", value=g.get("again")), _f("by", "Checked by", "choice", choices=[list(x) for x in BY.items()], value=g.get("by") or "person"),
            _f("why", "Why we ask", must=True, note="People read this. Up to 200 letters", value=g.get("why"))]

def _paper(db: Session, v: dict) -> tuple[str, str]:
    code, name = v.get("paper"), str(v.get("name") or "").strip()
    if code == "new":
        if not 3 <= len(name) <= 60: raise HTTPException(422, "A new paper needs a name, 3 to 60 letters")
        if re.search(r"a+dh?aa?r", name, re.I): raise HTTPException(422, "Use the Aadhaar line of the list: only its last 4 digits are ever kept")
        if (old := next((c for c, n in _choices(db) if n.lower() == name.lower()), None)) and old != "new": return old, name
        return "own-" + M.nid("p")[-10:].lower(), name
    if code not in dict(_choices(db)): raise HTTPException(422, "Choose a paper")
    return code, name_of(db, code)

def _why(v: dict) -> str:
    w = str(v.get("why") or "").strip()
    if not 5 <= len(w) <= 200: raise HTTPException(422, "Why we ask: 5 to 200 letters")
    return w

def _rule(db: Session, v: dict, old: dict | None) -> dict:
    if set(v) - {f["key"] for f in _fields(db, old)}: raise HTTPException(422, "Unknown field")
    code, name = (old["paper"], old["name"]) if old else _paper(db, v); side = old["side"] if old else v.get("side")
    if side not in SIDES: raise HTTPException(422, "Choose who it is for")
    if v.get("who") in ("kind", "store") and side != "store": raise HTTPException(422, "One kind or one store: only for stores")
    if v.get("who") == "plan": raise HTTPException(422, "Choose where")
    who = T._target(db, v); level, by, again = v.get("level"), v.get("by") or "person", v.get("again")
    if level not in dict(LEVEL) or by not in BY: raise HTTPException(422, "Choose how it is asked and who checks it")
    if level == "needed" and code in NEVER_NEEDED: raise HTTPException(422, f"{name} is always optional")
    if any(not isinstance(v.get(k) or False, bool) for k in ("photo", "number", "ends")): raise HTTPException(422, "On or off")
    if level != "no" and not v.get("photo") and not v.get("number"): raise HTTPException(422, "Ask for a photo, a number or both")
    if again is not None and (isinstance(again, bool) or not isinstance(again, int) or not 30 <= again <= 3650): raise HTTPException(422, "Ask again: 30 to 3650 days")
    return {"paper": code, "name": name, "side": side, "who": who, "level": level, "photo": bool(v.get("photo")), "number": bool(v.get("number")), "ends": bool(v.get("ends")), "again": again, "by": by, "why": _why(v)}

@SA.desk("ask-papers", "Papers: what to ask", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    side = q.tab or "store"; rows = sorted(((i, g) for i, g in _rules(db).items() if g["side"] == side and q.q.lower() in g["name"].lower()), key=lambda x: (x[1]["name"], x[1]["who"]))
    return {"note": "The papers of a kind, such as FSSAI for food, are set in Kinds of products. GST and Udyam are always optional.", "tabs": [list(x) for x in SIDES.items()], "head": ["Paper", "Where", "How", "Asks for", "Checked by", "Again after", "On"], "next": None,
            "rows": ([] if q.q else [{"id": "new", "cells": ["Add one", "", "", "", "", "", ""]}]) + [{"id": i, "cells": [g["name"], "Everyone" if g["who"] == "IN" else T._who(db, g["who"]), dict(LEVEL)[g["level"]], " and ".join(w for k, w in (("photo", "photo"), ("number", "number"), ("ends", "end date")) if g[k]), BY[g["by"]], f"{g['again']} days" if g["again"] else "Never", g["on"]]} for i, g in rows]}

@SA.one("ask-papers")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "New paper to ask", "place": {}, "actions": [{"key": "add", "name": "Add, starts off", "fields": _fields(db)}]}
    g = _rules(db).get(rid)
    if not g: return None
    return {"title": g["name"], "tags": [SIDES[g["side"]], dict(LEVEL)[g["level"]], "On" if g["on"] else "Off"], "place": {}, "facts": [["Where", "", "Everyone" if g["who"] == "IN" else T._who(db, g["who"])], ["Why we ask", "People read this", g["why"]]],
            "actions": [{"key": "off" if g["on"] else "on", "name": "Turn off" if g["on"] else "Turn on"}, {"key": "change", "name": "Change", "fields": _fields(db, g)}, {"key": "remove", "name": "Remove", "danger": True}]}

@SA.act("ask-papers")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, NS, KEY); all_ = _rules(db); had = all_.get(rid)
    if action in ("add", "change"):
        g = _rule(db, v, had); rid = M.nid("spr") if action == "add" else rid
        if any(i != rid and (x["paper"], x["side"], x["who"]) == (g["paper"], g["side"], g["who"]) for i, x in all_.items()): raise HTTPException(409, "This paper is already in the list for them. Change that line")
        all_[rid] = {**g, "on": bool(had and had["on"])}
    elif action == "remove": all_.pop(rid)
    else: all_[rid] = {**had, "on": action == "on"}
    r.value = all_; return {"said": "Removed" if action == "remove" else "Saved"}


# ---------------------------------------------------------------- one person's papers
STATE = {"added": "To check", "in_review": "To check", "accepted": "Right", "refused": "Not right", "reupload": "Asked again", "expired": "Ended"}
ST = S.ShopStore
def _ends(d: TrustDoc) -> bool: return d.status == "expired" or bool(d.valid_until and d.valid_until <= M.now_ms())
def _needs(db: Session, s: S.ShopStore) -> list[str]:
    try: from . import shop_needs as N
    except ImportError: return ["fssai"] if "fssai" in DOC_KINDS else []
    return [p["paper"] for p in N.look(db, s)["papers"]]

def _who_is(db: Session, rid: str) -> tuple[S.ShopStore | None, M.User | None]:
    if rid.startswith("u:"): return None, db.get(M.User, rid[2:])
    s = db.get(ST, rid); return s, db.get(M.User, s.owner_id) if s else None

def _docs(db: Session, s: S.ShopStore | None, u: M.User) -> tuple[dict[str, dict], list[TrustDoc]]:
    """Only papers the shop asks for: a passport added for something else is not shown here."""
    want = {p["key"]: p for side in (["store"] if s else ["driver", "buyer", "creator"]) for p in asked(db, side, s, u)}
    if s: want = {**{c: {"key": c, "name": name_of(db, c), "level": "needed", "until": None} for c in _needs(db, s)}, **want}
    return want, list(db.scalars(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.kind.in_(want), TrustDoc.status != "withdrawn").order_by(TrustDoc.at.desc()).limit(50)))

def _sees(db: Session, a: M.User) -> None:
    if not SA._may(db, a, "trust_docs"): raise HTTPException(403, "Papers are for staff who may open papers. The owner gives this right in Roles")

@SA.desk("papers", "One person's papers", area="shop_stores", group="Sellers", also="trust_docs")
def people(db: Session, a: M.User, q: SA.Ask) -> dict:
    _sees(db, a); from .shop_desks import _off, _page, _place
    tab = q.tab or "wait"; off = _off(q); kinds = {g["paper"] for g in _rules(db).values()} | ({"fssai", "regulator_licence"} & set(DOC_KINDS)) | set(NEVER_NEEDED); w = _place(q, [ST.owner_id != a.id])
    has = lambda *st: select(TrustDoc.id).where(TrustDoc.user_id == ST.owner_id, TrustDoc.kind.in_(kinds), TrustDoc.status.in_(st)).exists()      # noqa: E731
    if q.q: w.append(ST.name.icontains(q.q, autoescape=True) | ST.owner_id.in_(select(M.User.id).where(M.User.handle == "@" + q.q.strip().lstrip("@").lower())))
    elif tab != "all": w.append(has(*{"wait": ("added", "in_review"), "no": ("refused", "reupload"), "ended": ("expired",)}.get(tab, ("added",))))
    rows = list(db.scalars(select(ST).where(*w).order_by(ST.name, ST.id).offset(off).limit(q.limit + 1))); out = [{"id": s.id, "cells": [s.name, s.kind, f"{s.town} {s.pin}".strip(), s.state]} for s in rows[:q.limit]]
    if q.q and q.where.all and (u := db.scalar(select(M.User).where(M.User.handle == "@" + q.q.strip().lstrip("@").lower(), M.User.id != a.id))): out.append({"id": f"u:{u.id}", "cells": [u.handle, "Person", "", ""]})
    return {"note": "Search a store's name, or the exact @name of a person.", "tabs": [["wait", "To check"], ["no", "Not right"], ["ended", "Ended"], ["all", "All stores"]], "head": ["Who", "Kind", "Place", "Store is"], "rows": out, "next": _page(rows, q, off)}

@SA.one("papers")
def person(db: Session, a: M.User, rid: str) -> dict | None:
    _sees(db, a); s, u = _who_is(db, rid)
    if not u or u.id == a.id: return None
    want, ds = _docs(db, s, u); own = _one(db, u.id); last = {}
    for d in ds: last.setdefault(d.kind, d)
    rows = [[p["name"], p["level"].capitalize(), "Ended" if (d := last.get(c)) and _ends(d) else STATE[d.status] if d else "To add", (d.reason if d and d.status in ("refused", "reupload") else p.get("why")) or "", {"at": d.valid_until} if d and d.valid_until else {"at": p["until"]} if p.get("until") else ""] for c, p in want.items()]
    acts = []
    for d in last.values():
        n = want[d.kind]["name"]
        if d.status in ("added", "in_review", "reupload") and not _ends(d): acts.append({"key": f"yes:{d.id}"[:30], "name": f"{n}: right"})
        if d.status in ("added", "in_review", "accepted"): acts.append({"key": f"no:{d.id}"[:30], "name": f"{n}: not right", "danger": True, "fields": [_f("ready", "What is wrong", "choice", choices=[[str(i), w] for i, w in enumerate(WHY)]), _f("why", "Or in your own words", note="The person reads this and what to do")]})
    mine = [c for c, g in own.items() if g.get("store") == (s.id if s else None)]
    acts.append({"key": "more", "name": "Ask for one more paper", "fields": [_f("paper", "Paper", "choice", True, choices=_choices(db)), _f("name", "Name of a new paper", note="Only for a new paper"), *([] if s else [_f("side", "As", "choice", True, choices=[[k, w] for k, w in SIDES.items() if k != "store"])]), _f("why", "Why we ask", must=True, note="The person reads this"), _f("until", "Until which day", "date", True)]})
    if mine: acts.append({"key": "less", "name": "Don't ask for it any more", "fields": [_f("paper", "Paper", "choice", True, choices=[[c, name_of(db, c) if c in NAMES else own[c]["name"]] for c in mine])]})
    if s and _block(db, a, s.id): acts.append({"key": "pause", "name": "Pause the store: no new orders", "danger": True})
    return {"title": s.name if s else u.handle, "tags": [s.state] if s else [], "place": {"state": s.state_code, "district": s.district} if s else {}, "table": {"head": ["Paper", "", "How it stands", "Why", "Until"], "rows": rows},
            "files": [{"name": f"{want[d.kind]['name']}, picture {i + 1}", "path": f"/admin/trust/docs/{d.id}/file/{i}"} for d in last.values() for i in range(len(d.files_enc or []))], "facts": [["Opening a picture", "Asks for a reason, is written down, and never shows a full Aadhaar number", ""]] if any(d.files_enc for d in last.values()) else [], "actions": acts}

def _block(db: Session, a: M.User, sid: str) -> bool:
    d = SA.DESKS.get("sellers"); return bool(d and d.act and "block" in {x["key"] for x in (d.one(db, a, sid) or {}).get("actions") or []})

@SA.act("papers")
def decide(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    s, u = _who_is(db, rid)
    if action == "pause": return SA.DESKS["sellers"].act(db, a, rid, "block", reason, {})
    if action in ("more", "less"):
        r = kv_lock(db, ONE, u.id); own = _one(db, u.id)
        if action == "less":
            if (own.get(v.get("paper")) or {"store": 0}).get("store") != (s.id if s else None): raise HTTPException(404, "It isn't asked")
            own.pop(v["paper"]); r.value = own; return {"said": "Not asked any more"}
        code, name = _paper(db, v); side = "store" if s else v.get("side"); why = _why(v)
        if side not in SIDES or (side == "store") != bool(s): raise HTTPException(422, "Choose as what")
        try: until = int((dt.datetime.combine(dt.date.fromisoformat(str(v.get("until"))), dt.time(23, 59), IST)).timestamp() * 1000)
        except ValueError: raise HTTPException(422, "Choose a day")
        if not M.now_ms() < until < M.now_ms() + 366 * B.DAY: raise HTTPException(422, "Choose a day within a year from now")
        if code in own and own[code].get("store") != (s.id if s else None): raise HTTPException(409, "This person is asked for this paper already")
        r.value = {**own, code: {"name": name, "side": side, "store": s.id if s else None, "level": "optional" if code in NEVER_NEEDED else "needed", "photo": True, "number": code in DOC_KINDS and code not in ("selfie", "shop_proof", "aadhaar"), "by": "person", "why": why, "until": until, "at": M.now_ms()}}
        B.tell(db, u.id, "We need one more paper", f"{name}: {why}", "ShopStoreHome" if s else "Badges", s.id if s else ""); return {"said": "Asked"}
    if not SA._may(db, a, "trust_docs", True): raise HTTPException(403, "Deciding about papers is for staff who may do that. The owner gives this right in Roles")
    how, _, did = action.partition(":"); d = next((x for x in _docs(db, s, u)[1] if x.id.startswith(did)), None)
    if not d: raise HTTPException(404, "Not found")
    if how == "yes": say = ""
    else:
        ready = v.get("ready"); say = str(v.get("why") or "").strip() or (WHY[int(ready)] if ready in {str(i) for i in range(len(WHY))} else "")
        if len(say) < 5: raise HTTPException(422, "Say what is wrong and what to do: the person reads it")
    TR.decide_doc(d.id, TR.DocDecideIn(action="accept" if how == "yes" else "reupload", reason=say[:300], remark=reason[:500], seen=d.version), a, db)      # its own rules hold: not your own, a reason for every no, the message, the history
    return {"said": "Right" if how == "yes" else "Sent back with the reason"}
