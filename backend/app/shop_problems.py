"""Problems of all services in one list for staff (owner 27 Dec, spec 41: problems and disputes; problemDesk, OFF, staff only).

It reads what is there and decides nothing: a reported order is settled at Orders, a warning at Warnings and blocking, a question about a payment at Questions about payments,
a payment dispute at Payment disputes, a lift or a visit at its own desk. The row opens that desk. What is kept here is who has it and the notes only staff read:
in the case itself (shop_cases.agent_id, notes) or, for the others, in KV problem_desk/<kind>:<id> {agent, notes, closed}.
A lift or a visit has no "settled" of its own, so staff close it here in words. Nobody sees or writes notes about a problem they are part of. Never a door, a phone number or a code."""
import dataclasses
from typing import Callable
from fastapi import HTTPException
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_lift as L, models_shop as S, shop_admin as SA
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_lock
from .models_recon import Refund

PART = "problemDesk"; NS = "problem_desk"; DAY = 86_400_000; BACK_DAYS = 30
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop10", "normal", [SA.MASTER]))
PB, P, O, ST, C, LO, BK = S.ShopProblem, S.ShopOrderPart, S.ShopOrder, S.ShopStore, S.ShopCase, L.LiftOrder, S.ShopBooking
TABS = {"": "For us now", "mine": "Mine", "wait": "Waiting for the other side", "done": "Settled"}
WHAT = {"damaged": "Came damaged", "wrong": "Wrong product", "missing": "Something is missing", "spoilt": "Spoilt", "unwanted": "Return", "size": "Wrong size"}
WANT = {"money": "Money back", "new": "A new one"}

@dataclasses.dataclass
class Row: kind: str; id: str; what: str; who: object; at: int; state: str; agent: str | None = None
@dataclasses.dataclass(frozen=True)
class Kind: name: str; right: str; by_place: bool; find: Callable; one: Callable; desk: str; closes: bool = False


# ---------------------------------------------------------------- who has it, notes, closed
W = aliased(M.KV)      # under its own name: the bank's disputes are KV rows themselves
def _agent_is(kind: str, col, uid: str): return exists().where(W.ns == NS, W.key == func.concat(f"{kind}:", col), W.value["agent"].as_string() == uid)
def _closed(kind: str, col): return exists().where(W.ns == NS, W.key == func.concat(f"{kind}:", col), W.value["closed"].as_string().is_not(None))
def _side(db: Session, kind: str, rid: str) -> dict:
    if kind in ("case", "money"): c = db.get(C, rid); return {"agent": c.agent_id, "notes": c.notes or []} if c else {}
    r = db.get(M.KV, (NS, f"{kind}:{rid}")); return dict(r.value or {}) if r else {}
def _agents(db: Session, rows: list[Row]) -> None:
    keys = {f"{r.kind}:{r.id}": r for r in rows if r.kind not in ("case", "money")}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(keys))): keys[r.key].agent = (r.value or {}).get("agent")
def _names(db: Session, ids) -> dict: return dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({i for i in ids if i} or {""}))).all())
def _page(sel, at, rid, cur: tuple | None, n: int):
    if cur: sel = sel.where(or_(at < cur[0], (at == cur[0]) & (rid < cur[1])))
    return sel.order_by(at.desc(), rid.desc()).limit(n)
def _here(q: SA.Ask, st, di) -> list: return [x for x in (q.where.sql(st, di),) if x is not None] + ([st == q.state] if q.state else []) + ([di == q.district] if q.district else [])


# ---------------------------------------------------------------- the five places a problem can come from. find(db, a, q, tab, cursor, n) -> rows, the newest first
def _orders(db, a, q, tab, cur, n):
    w = {"wait": [PB.state == "open"], "done": [PB.state.in_(("agreed", "refused"))], "mine": [PB.state.in_(("open", "staff")), _agent_is("order", PB.id, a.id)]}.get(tab, [PB.state == "staff"])
    if q.q: w.append(O.number.icontains(q.q, autoescape=True) | ST.name.icontains(q.q, autoescape=True) | (PB.id == q.q))
    say = {"open": "The store must answer", "staff": "Asked us", "agreed": "The buyer was right", "refused": "The store was right"}
    return [Row("order", r.id, f"{o.number}: {WHAT.get(r.what, r.what)}", s.name, r.at, say.get(r.state, r.state)) for r, o, s in
            db.execute(_page(select(PB, O, ST).join(P, P.id == PB.part_id).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(*w, *_here(q, ST.state_code, ST.district)), PB.at, PB.id, cur, n)).all()]

def _cases(db, a, q, tab, cur, n):
    from . import shop_cases as K
    now = M.now_ms(); late = (C.state == "open") & (C.answer_by <= now); out: list[Row] = []; most = 1 if q.where.all and not q.state else 10
    w = {"wait": [C.state == "open", C.answer_by > now], "done": [C.state.in_(("decided", "dropped"))], "mine": [C.agent_id == a.id, C.state.in_(("open", "answered"))]}.get(tab, [or_(C.state == "answered", late)])
    for _ in range(most):      # a case has no place of its own: looked at one by one
        got = list(db.scalars(_page(select(C).where(C.about != "money", *w), C.at, C.id, cur, 100 if q.q or most > 1 else n)))
        for c in got:
            if K.is_note(c): continue
            x = K.who_of(db, c.about, c.about_id); p = x[2] if x else {"state": None, "district": None}; name = x[1] if x else "Left LoopVib"
            if not q.where.covers(p["state"], p["district"]) or (q.state and p["state"] != q.state) or (q.district and p["district"] != q.district) or (q.q and q.q.lower() not in f"{c.id} {name}".lower()): continue
            out.append(Row("case", c.id, f"{K.KINDS[K.kind_of(c)]}: {K.MISTAKES[K.mistake_of(c)][0]}", name, c.at, {"open": "No answer came" if (c.answer_by or 0) <= now else "They can still answer", "answered": "They answered", "decided": "Decided", "dropped": "Taken back"}.get(c.state, c.state), c.agent_id))
        if len(out) >= n or len(got) < 100: break
        cur = (got[-1].at, got[-1].id)
    return out[:n]

def _money(db, a, q, tab, cur, n):
    from .money_sending import SAY, _name
    if tab == "wait": return []
    w = [C.state != "asked"] if tab == "done" else [C.state == "asked", *([C.agent_id == a.id] if tab == "mine" else [])]
    if q.q: w.append(C.reason.icontains(q.q, autoescape=True) | (C.id == q.q))
    return [Row("money", c.id, f"Payment: {c.reason[:80]}", _name(db, c), c.at, SAY.get(c.state, c.state), c.agent_id) for c in db.scalars(_page(select(C).where(C.about == "money", *w), C.at, C.id, cur, n))]

def _bank(db, a, q, tab, cur, n):
    if tab == "wait": return []
    V = M.KV.value; st = V["status"].as_string(); at = V["at"].as_float(); w = [st.in_(("won", "lost"))] if tab == "done" else [st.in_(("open", "unmatched")), *([_agent_is("bank", M.KV.key, a.id)] if tab == "mine" else [])]
    if q.q: w.append((M.KV.key == q.q) | V["orderId"].as_string().icontains(q.q, autoescape=True) | V["providerRef"].as_string().icontains(q.q, autoescape=True))
    say = {"open": "Answer the bank", "unmatched": "No order found", "won": "We were right", "lost": "The buyer got it back"}
    return [Row("bank", r.key, f"The bank asks: {(r.value.get('reason') or 'no reason given')[:80]}", r.value.get("provider") or "", int(r.value["at"]), say.get(r.value["status"], r.value["status"])) for r in db.scalars(_page(select(M.KV).where(M.KV.ns == "disputes", *w), at, M.KV.key, cur, n))]

def _lifts(db, a, q, tab, cur, n):
    from .lift_desks import KIND, STATE
    if tab == "wait": return []
    now = M.now_ms(); MIN = 60_000; bad = or_(LO.state.in_(("booked", "here")) & (LO.begin_at < now - 15 * MIN), (LO.state == "riding") & (LO.end_at < now - 30 * MIN), LO.tries > 2, LO.state == "not_there") & (LO.at > now - BACK_DAYS * DAY)
    w = [_closed("lift", LO.id)] if tab == "done" else [bad, ~_closed("lift", LO.id), *([_agent_is("lift", LO.id, a.id)] if tab == "mine" else [])]
    if q.q: w.append(LO.number.icontains(q.q, autoescape=True) | (LO.id == q.q))
    return [Row("lift", o.id, f"{o.number}: {KIND.get(o.service, o.service)}", f"{o.from_name} to {o.to_name}", o.at, "Closed" if tab == "done" else STATE.get(o.state, o.state) + (", late" if o.state in ("booked", "here", "riding") else "")) for o in db.scalars(_page(select(LO).where(*w, *_here(q, LO.state_code, LO.district)), LO.at, LO.id, cur, n))]

def _homes(db, a, q, tab, cur, n):
    from .home_services import PART as HOME
    if tab == "wait": return []
    w = [_closed("home", BK.id)] if tab == "done" else [or_(BK.state == "missed", BK.data["home"]["ticket"].as_string().is_not(None)), BK.at > M.now_ms() - BACK_DAYS * DAY, ~_closed("home", BK.id), *([_agent_is("home", BK.id, a.id)] if tab == "mine" else [])]
    if q.q: w.append(ST.name.icontains(q.q, autoescape=True) | (BK.id == q.q))
    return [Row("home", b.id, f"Visit: {b.what}", s.name, b.at, "Closed" if tab == "done" else "Nobody came" if b.state == "missed" else "They asked for help") for b, s in db.execute(_page(select(BK, ST).join(ST, ST.id == BK.store_id).where(ST.kind.in_(list(HOME)), *w, *_here(q, ST.state_code, ST.district)), BK.at, BK.id, cur, n)).all()]


# ---------------------------------------------------------------- one of them: title, place, facts, the people it is about, open or not
def _place(s) -> dict: return {"state": s.state_code, "district": s.district} if s else {"state": None, "district": None}
def _money_back(db: Session, p: P, rid: str) -> list:
    """What went back for this report, with its own number."""
    from .shop_pay import BACK
    k = db.get(M.KV, (BACK, p.id)); xs = [x for x in ((k.value or {}).get("refunds") or [] if k else []) if x.get("key") == f"problem:{rid}"]; out = []
    for x in xs: r = db.get(Refund, x.get("refundId") or ""); out.append(["Money back", f"Number {r.id}, {r.status}" if r else "By hand", {"paise": int(x.get("gross") or 0) + int(x.get("buyerFee") or 0)}])
    return out
def _order_one(db, rid):
    r = db.get(PB, rid); p = db.get(P, r.part_id) if r else None; o = db.get(O, p.order_id) if p else None; s = db.get(ST, p.store_id) if p else None
    if not s: return None
    return {"title": f"{o.number}, {s.name}", "place": _place(s), "open": r.state in ("open", "staff"), "people": {r.buyer_id, s.owner_id}, "row": p.id, "result": {"agreed": "The buyer was right", "refused": "The store was right"}.get(r.state, "Not decided yet"),
            "facts": [["What", WANT.get(r.want, r.want), WHAT.get(r.what, r.what)], ["In their words", "", r.text], ["Pictures", "Open the order to see them", len(r.media or [])], ["The answer", "", r.answer or "No answer yet"], *_money_back(db, p, r.id)]}
def _case_one(db, rid):
    from . import shop_cases as K
    c = db.get(C, rid)
    if not c or c.about == "money" or K.is_note(c): return None
    x = K.who_of(db, c.about, c.about_id)
    return {"title": x[1] if x else "Left LoopVib", "place": x[2] if x else _place(None), "open": c.state in ("open", "answered"), "people": {c.person_id}, "row": c.id, "result": {"decided": "It stands", "dropped": "Taken back"}.get(c.state, "Not decided yet"),
            "facts": [["What", K.KINDS[K.kind_of(c)], K.MISTAKES[K.mistake_of(c)][0]], ["Reason", "", c.reason], ["Their side", "", c.answer or "No answer yet"], *([["Order or report", "", c.steps[0]["order"]]] if (c.steps or [{}])[0].get("order") else []), *([["Amount", "", {"paise": c.penalty}]] if c.penalty else [])]}
def _money_one(db, rid):
    from .money_sending import SAY, _name
    c = db.get(C, rid)
    if not c or c.about != "money": return None
    return {"title": _name(db, c), "place": {}, "open": c.state == "asked", "people": {c.person_id}, "row": c.id, "result": SAY.get(c.state, c.state), "facts": [["Question", "", c.reason], ["Payment", "", c.steps[0].get("ref") or "Not about one payment"], ["The answer", "", next((x.get("why", "") for x in reversed(c.steps) if x["what"] == "answered"), "No answer yet")]]}
def _bank_one(db, rid):
    k = db.get(M.KV, ("disputes", rid)); d = k.value if k else None
    if not d: return None
    o = db.get(M.Order, d.get("orderId") or "")
    return {"title": f"Payment dispute {d.get('providerRef') or rid}", "place": {}, "open": d["status"] in ("open", "unmatched"), "people": {o.user_id, o.creator_id} if o else set(), "row": None, "result": {"won": "We were right", "lost": "The buyer got it back"}.get(d["status"], "Not decided yet"),
            "facts": [["The bank says", "", d.get("reason") or "No reason given"], ["Payment company", "", d.get("provider") or ""], ["Order", "", d.get("orderId") or "Not found"], ["Amount", "", {"paise": int(d.get("amount") or 0)}], *([["Answer the bank by", "", {"at": d["dueAt"]}]] if d.get("dueAt") else [])]}
def _lift_one(db, rid):
    from .lift_desks import KIND, STATE
    o = db.get(LO, rid)
    if not o: return None
    return {"title": f"{o.number}, {KIND.get(o.service, o.service)}", "place": {"state": o.state_code, "district": o.district}, "open": True, "people": {o.person_id, o.driver_id}, "row": o.id, "result": "Not closed yet",
            "facts": [["Way", "", f"{o.from_name} to {o.to_name}"], ["Begins", "", {"at": o.begin_at}], ["State", "", STATE.get(o.state, o.state)], *([["Wrong codes typed", "", o.tries]] if o.tries > 2 else []), *([["Why", "", o.why]] if o.why else [])]}
def _home_one(db, rid):
    from .home_services import is_home
    b = db.get(BK, rid); s = db.get(ST, b.store_id) if b else None
    if not s or not is_home(s): return None
    t = ((b.data or {}).get("home") or {}).get("ticket")
    return {"title": f"{b.what}, {s.name}", "place": _place(s), "open": True, "people": {b.user_id, s.owner_id}, "row": b.id, "result": "Not closed yet", "facts": [["When", "", {"at": b.from_at}], ["What happened", "", "Nobody came" if b.state == "missed" else "They asked for help"], *([["Help ticket", "", t]] if t else []), *([["Why", "", b.why]] if b.why else [])]}

KINDS = {"order": Kind("Shop order", "shop_help", True, _orders, _order_one, "orders"), "case": Kind("Warning", "shop_help", True, _cases, _case_one, "warnings"), "money": Kind("Payment question", "shop_money", False, _money, _money_one, "money-asks"),
         "bank": Kind("Payment dispute", "finance", False, _bank, _bank_one, ""), "lift": Kind("Lift", "shop_help", True, _lifts, _lift_one, "lift-now", True), "home": Kind("Home service", "shop_help", True, _homes, _home_one, "home-visits", True)}
def _allowed(db: Session, a: M.User, where: SA.Where, write: bool = False) -> list[str]: return [k for k, v in KINDS.items() if (v.by_place or where.all) and SA._may(db, a, v.right, write)]


# ---------------------------------------------------------------- the desk
def _cursor(s: str) -> tuple | None:
    at, _, rest = s.partition("~"); return (int(at), rest) if at.isdigit() and rest else None

@SA.desk("problems", "All problems", area="shop_help", group="Support", part=PART)
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows: list[Row] = []; cur = _cursor(q.after)
    for k in _allowed(db, a, q.where):
        if (q.state or q.district) and not KINDS[k].by_place: continue
        rows += KINDS[k].find(db, a, q, q.tab, cur, q.limit + 1)
    rows.sort(key=lambda r: (r.at, r.id), reverse=True); more = len(rows) > q.limit; rows = rows[:q.limit]; _agents(db, rows); who = _names(db, [r.agent for r in rows])
    return {"tabs": [[k, v] for k, v in TABS.items()], "head": ["What", "From", "About", "Who has it", "State", "Since"], "next": f"{rows[-1].at}~{rows[-1].id}" if more else None,
            "rows": [{"id": f"{r.kind}:{r.id}", "cells": [r.what, KINDS[r.kind].name, r.who, who.get(r.agent, "Nobody yet"), r.state, {"at": r.at}]} for r in rows], "note": "Only what you may see is here. Each one is decided at its own desk; lifts and visits are closed here."}

def _read(db: Session, a: M.User, rid: str) -> tuple[str, str, dict] | None:
    k, _, i = rid.partition(":")
    if k not in _allowed(db, a, SA.where_of(db, a)): return None
    x = KINDS[k].one(db, i); return (k, i, x) if x else None

@SA.one("problems")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    got = _read(db, a, rid)
    if not got: return None
    k, i, x = got; d = KINDS[k]; side = _side(db, k, i); own = a.id in x["people"]; shut = side.get("closed"); is_open = x["open"] and not shut; notes = [] if own else side.get("notes") or []; who = _names(db, [side.get("agent"), *(n["by"] for n in notes), (shut or {}).get("by")]); acts = []
    if is_open and not own:
        if side.get("agent") != a.id: acts.append({"key": "take", "name": "I take it"})
        else: acts.append({"key": "leave", "name": "Somebody else can take it"})
        acts.append({"key": "give", "name": "Give it to somebody", "fields": [{"key": "who", "name": "Their @name", "kind": "text", "value": None, "must": True}]})
    if not own: acts.append({"key": "note", "name": "Write a note for staff", "fields": [{"key": "text", "name": "Note", "note": "The person never sees it", "kind": "text", "value": None, "must": True}]})
    if d.closes and is_open and not own: acts.append({"key": "close", "name": "Close it", "fields": [{"key": "result", "name": "What came of it", "kind": "text", "value": None, "must": True}]})
    if shut and not own: acts.append({"key": "open", "name": "Open it again"})
    from .shop_admin import DESKS
    page = "disputes" if k == "bank" else f"shop?desk={d.desk}&open={x['row']}"; name = "Payment disputes" if k == "bank" else DESKS[d.desk].name
    return {"title": x["title"], "tags": [d.name, "Settled" if not is_open else "Open"], "place": x["place"], "link": {"page": page, "name": name}, "actions": acts,
            "facts": [["Number", "", i], ["Who has it", "", who.get(side.get("agent"), "Nobody yet")], ["Result", f"{who.get(shut['by'], 'Left')}, closed" if shut else "", shut["text"] if shut else x["result"]], *x["facts"], *[["Note for staff only", who.get(n["by"], "Left"), n["text"]] for n in notes]]}

@SA.act("problems")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    k, _, i = rid.partition(":")
    if k not in _allowed(db, a, SA.where_of(db, a), True): raise HTTPException(403, "You can read this one, not change it")
    c = db.get(C, i, with_for_update=True, populate_existing=True) if k in ("case", "money") else None; r = None if c else kv_lock(db, NS, rid)
    if action not in {x["key"] for x in (_one(db, a, rid) or {}).get("actions") or []}: raise HTTPException(409, "This can't be done now. Open it again to see what can")
    now = M.now_ms(); side = {"agent": c.agent_id, "notes": list(c.notes or [])} if c else dict(r.value or {}); before = side.get("agent"); said = "Saved"
    if action == "take":
        side["agent"] = a.id; said = "It is yours"
    elif action == "leave": side["agent"] = None; said = "Somebody else can take it"
    elif action == "give":
        u = db.scalar(select(M.User).where(M.User.handle == "@" + str(v.get("who") or "").strip().lstrip("@"))); x = KINDS[k].one(db, i); p = x["place"]
        if not u or u.id in x["people"] or k not in _allowed(db, u, SA.where_of(db, u), True) or not (SA.where_of(db, u).all or SA.where_of(db, u).covers(p.get("state"), p.get("district"))): raise HTTPException(422, "Nobody of the staff with that name can work on this one")
        side["agent"] = u.id; said = f"{u.handle} has it now"
        if u.id != before: db.add(M.Notice(user_id=u.id, kind="account", title="A problem for you", body="Open All problems in the admin. It is under Mine.", route=None, params={}))
    elif action in ("note", "close"):
        t = str(v.get("text" if action == "note" else "result") or "").strip()[:500]
        if len(t) < 2: raise HTTPException(422, "Write it in words")
        if action == "note": side["notes"] = [*(side.get("notes") or [])[-49:], {"by": a.id, "at": now, "text": t}]; said = "Written down for staff"
        else: side["closed"] = {"by": a.id, "at": now, "text": t}; said = "Closed"
    elif action == "open": side.pop("closed", None); said = "It is open again"
    if c: c.agent_id, c.notes = side.get("agent"), side.get("notes") or None
    else: r.value = {x: y for x, y in side.items() if y}
    return {"said": said}

@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    if not SA.live(db, PART): return None
    q = SA.Ask(w, limit=200); n = sum(len(KINDS[k].find(db, a, q, "", None, 201)) for k in _allowed(db, a, w)); return {"name": "Problems for us now", "value": n, "note": "", "desk": "problems"} if n else None


def erase(db: Session, uid: str) -> None:
    """Somebody leaves: what staff wrote about their orders, lifts and visits goes. Notes in a case stay with that case (shop_cases)."""
    from sqlalchemy import delete
    for kind, sel in (("order", select(PB.id).where(PB.buyer_id == uid)), ("lift", select(LO.id).where(or_(LO.person_id == uid, LO.driver_id == uid))), ("home", select(BK.id).where(BK.user_id == uid))):
        db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(select(func.concat(f"{kind}:", sel.subquery().c.id)))), execution_options={"synchronize_session": False})
