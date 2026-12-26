"""Warnings, money taken off and blocking in the shop (owner 16 Dec; shop page "Warnings, money off, blocking"). The same steps for buyers, stores and delivery people. Machines point things out, people decide.

  warning   what happened, with proof. Nothing is taken. The person says "I understand" or "This is not right"; after the answer time it counts by itself, an objection is read by a person first.
  hide      one product or link is taken out of the shop until it is settled. It comes back as it was when the person was right.
  money     only after two warnings that count, with proof, for a mistake the admin gave an amount to, never more than that. The person has the answer time.
  block     a buyer, a store or a delivery person stops. After two warnings that count, never before, and the person has the answer time (to stop at once: staff pause a delivery person).
            Running orders go on to their end, what was earned is still paid. A blocked buyer makes no new orders; old orders, bills, help and money back stay.
A buyer has no wallet, so no money is taken off a buyer. A complaint that was right never counts against the buyer, also when it turns out right later.
point_out(): RAJI or another machine leaves a note for staff. The person isn't told, nothing counts, until a person of the staff gives a warning.
Two people, always: who opens a case never decides it, and an objection after the decision is read by somebody who did neither. Nobody decides about themselves.
"My side" and the own cases stay open while the shop is off, and for a blocked store or driver:
  GET /shop/cases · GET /shop/cases/{id} · POST /shop/cases/{id}/ok · POST /shop/cases/{id}/answer {text, photos}
Money is only ever a line in LoopVib's own wallet for plans and fees (shop_pay.penalise and give_back). No bank, no earnings."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_money as SM, shop_pay as SP
from .shop_brands import files
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"])
DAY = 86_400_000; APPEAL = 30 * DAY; C = S.ShopCase
KINDS = {"warning": "A warning", "hide": "Taken out of the shop", "money": "Money taken off", "block": "Account stopped"}
ASKS = {"money": "Money may be taken off", "block": "Account may be stopped"}      # until a person has decided
# what can go wrong, and for whom. The amounts are the admin's; none is filled in here.
MISTAKES = {"wrong_parcel": ("Wrong parcel given", "driver"), "false_delivered": ("“Delivered” was not true", "driver"), "damage": ("Damaged on the way", "driver"), "left_job": ("Left a job without a reason", "driver"),
            "wrong_goods": ("Wrong, damaged or spoilt goods sent", "store"), "not_sent": ("An accepted order was not sent", "store"), "false_goods": ("Not what the page says, or a false brand", "store"), "false_reviews": ("False reviews", "store"),
            "data": ("A buyer's details used for something else", "both"), "fraud": ("Deceiving a buyer, a store or LoopVib", "both"), "banned": ("Something that may not be sold", "store"), "other": ("Another rule of the shop", "both"),
            "false_claim": ("A complaint that was not true", "buyer"), "same_photo": ("The same photo used for two complaints", "buyer")}
CLAIMS = ("false_claim", "same_photo")      # these name the complaint itself
MACHINE = "raji"


def rules(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "mistakes")); v = r.value if r and isinstance(r.value, dict) else {}; d, n = v.get("answerDays"), v.get("countDays")
    return {"answerDays": d if type(d) is int and 7 <= d <= 30 else 7, "countDays": n if type(n) is int and 30 <= n <= 3650 else 365, "most": {k: n for k in MISTAKES if type(n := (v.get("most") or {}).get(k)) is int and n > 0}}

def kind_of(c: C) -> str: return (c.steps or [{}])[0].get("kind", "warning")
def mistake_of(c: C) -> str: return (c.steps or [{}])[0].get("mistake", "other")
def opener(c: C) -> str: return (c.steps or [{}])[0].get("by", "")
def _step(c: C, what: str, by: str, **more) -> None: c.steps = [*(c.steps or []), {"what": what, "by": by, "at": M.now_ms(), **more}]
def _appealed(c: C) -> bool: return any(x["what"] == "appeal" for x in c.steps or [])

def is_note(c: C) -> bool: return (c.steps or [{}])[0].get("what") == "noted"
def fits(mistake: str, about: str) -> bool: return mistake in MISTAKES and MISTAKES[mistake][1] in ("both", side_of(about))

def who_of(db: Session, about: str, rid: str) -> tuple[str, str, dict] | None:
    """(the person asked, name, place) of a buyer, a store, a delivery person, a product or a link. A buyer has no place here: staff for all of India look at those."""
    from .models_shop_drivers import ShopDriver
    if about == "buyer":
        w = db.get(M.User, rid) if db.scalar(select(S.ShopOrder.id).where(S.ShopOrder.buyer_id == rid).limit(1)) or db.scalar(select(S.ShopBooking.id).where(S.ShopBooking.user_id == rid).limit(1)) else None
        return (rid, f"@{w.handle.lstrip('@')}", {"state": None, "district": None}) if w else None
    if about == "driver":
        d = db.get(ShopDriver, rid); w = db.get(M.User, rid) if d else None
        if not w: return None
        s = d.state_code or ""; return rid, f"@{w.handle.lstrip('@')}", {"state": s or None, "district": None}
    i = db.get(S.ShopItem, rid) if about in ("product", "link") else None; s = db.get(S.ShopStore, i.store_id if i else rid) if i or about == "store" else None
    if not s: return None
    return s.owner_id, (db.get(M.Product, rid).title if i else s.name), {"state": s.state_code or None, "district": s.district or None}

def side_of(about: str) -> str: return about if about in ("driver", "buyer") else "store"

def _was_right(db: Session, ref: str | None) -> bool:
    """Was this complaint of the buyer right, or isn't it settled? Then it never counts against them."""
    b = db.get(S.ShopProblem, ref) if ref else None; return b is not None and b.state != "refused"

def _counts(db: Session, c: C, now: int) -> bool:
    """Does this warning count? Not while an objection is unread, not before the person could answer, and not for a buyer whose complaint was right."""
    if c.about == "buyer" and _was_right(db, (c.steps or [{}])[0].get("order")): return False
    return c.state == "decided" or (c.state == "open" and (any(x["what"] == "ok" for x in c.steps or []) or (c.answer_by or 0) < now))

def _store(db: Session, about: str, rid: str) -> str:
    """Whose warnings count together: one store with its products and links (not the owner's other stores), one delivery person, one buyer."""
    return ((i := db.get(S.ShopItem, rid)) and i.store_id) or rid if about in ("product", "link") else rid

def warnings(db: Session, person: str, about: str, rid: str) -> list[C]:
    """The warnings that count (admin: countDays) about this store, this delivery person or this buyer."""
    now = M.now_ms(); side = (about,) if side_of(about) != "store" else ("store", "product", "link"); root = _store(db, about, rid)
    return [c for c in db.scalars(select(C).where(C.person_id == person, C.about.in_(side), C.at > now - rules(db)["countDays"] * DAY, C.state.in_(("open", "decided"))).order_by(C.at))
            if kind_of(c) == "warning" and not is_note(c) and _store(db, c.about, c.about_id) == root and _counts(db, c, now)]

def behind(db: Session, c: C) -> list[C]:
    """The warnings behind this request that still hold, and newer ones. One that was taken back is out; one that only got old while this waited stays."""
    now = M.now_ms(); old = [w for x in (c.steps or [{}])[0].get("of") or [] if (w := db.get(C, x)) and w.state in ("open", "decided") and _counts(db, w, now)]
    return list({w.id: w for w in [*old, *warnings(db, c.person_id, c.about, c.about_id)]}.values())

HOLDS = C.state.in_(("decided", "answered"))
def holds(c: C) -> bool:
    """A decision counts until it is taken back, also while an objection waits to be read."""
    return c.state != "dropped" and any(x["what"] == "decided" for x in c.steps or [])

def may_buy(db: Session, uid: str) -> bool:
    """Not for a buyer who was stopped. Two of the warnings behind the stop must still hold: a complaint that turned out right opens the account again."""
    for c in db.scalars(select(C).where(C.about == "buyer", C.about_id == uid, HOLDS)):
        if kind_of(c) == "block" and holds(c) and sum(not _was_right(db, (w.steps or [{}])[0].get("order")) and w.state != "dropped" for x in c.steps[0].get("of") or [] if (w := db.get(C, x))) >= SM.WARNINGS: return False
    return True

def must_buy(db: Session, u: M.User) -> None:
    """At the start of every new order, booking and print."""
    if not may_buy(db, u.id): raise HTTPException(403, "You can't place new orders in the shop. Your old orders, bills and help stay open. See Account standing")

def _show(db: Session, i: S.ShopItem) -> None:
    if p := db.get(M.Product, i.product_id): p.active = i.state == "live"

def stopped(db: Session, about: str, rid: str) -> bool:
    """A stop that two people decided: another desk may not open this store or delivery person again."""
    return any(kind_of(c) == "block" and holds(c) for c in db.scalars(select(C).where(C.about == about, C.about_id == rid, HOLDS)))

def proof_of(db: Session, ref: str, person: str) -> list[str]:
    """The photos of one order part (its number) or one complaint, as they were taken then, when this person had a hand in it."""
    from .models_shop_drivers import ShopJob
    b = db.get(S.ShopProblem, ref); part = b.part_id if b else ref; p = db.get(S.ShopOrderPart, part)
    if not p or not (p.seller_id == person or (b.buyer_id == person if b else db.scalar(select(S.ShopOrder.buyer_id).where(S.ShopOrder.id == p.order_id)) == person) or db.scalar(select(ShopJob.id).where(ShopJob.order_ref == part, ShopJob.driver_id == person))): raise HTTPException(400, "That order isn't this person's")
    return [*(b.media or [] if b else []), *db.scalars(select(S.ShopProof.media_url).where(S.ShopProof.part_id == part, S.ShopProof.gone_at.is_(None)).order_by(S.ShopProof.at))][:6]

def own_view(db: Session, ref: str, person: str, about: str, urls: list[str]) -> list[str]:
    """Which of these photos the person it is about gets: what their own side took, or what the order showed them anyway. A photo at the buyer's door that the driver took isn't for the store,
    and a buyer's complaint photo isn't for the driver. Staff see all; the person is told how many more there are."""
    from .models_shop_drivers import ShopJob
    if about == "buyer": return urls
    b = db.get(S.ShopProblem, ref); part = b.part_id if b else ref; theirs = set(b.media or []) if b else set()
    drove = set(db.scalars(select(ShopJob.driver_id).where(ShopJob.order_ref == part))); shots = {x.media_url: x for x in db.scalars(select(S.ShopProof).where(S.ShopProof.part_id == part))}
    def ok(u: str) -> bool:
        if u in theirs: return about != "driver"
        x = shots.get(u); return x is not None and (x.by_id == person or x.step != "delivered" or (about != "driver" and x.by_id is not None and x.by_id not in drove))
    return [u for u in urls if ok(u)]

def shown(c: C) -> list[str]: return [x for x in c.proof or [] if x in ((c.steps or [{}])[0].get("shown") or [])]

def _keep(db: Session, c: C) -> None:
    """The person (their part of it) and the staff can open the proof as long as the case is there, also when the order's own people can't any more."""
    from . import media_scope as MS
    for x in c.proof or []:
        if (f := db.get(M.MediaFile, MS._mid(x) or "")): db.merge(M.MediaUse(media_id=f.id, place="shop_case", ref_id=c.id if x in shown(c) else f"staff:{c.id}", audience=MS.AUDIENCE, owner_id=f.owner_id))

def may_see(db: Session, me: M.User, ref: str) -> bool:
    """ref: the case, or "staff:" and the case for a photo the person doesn't get. Staff only for their own places, as at the desk."""
    from .perms import user_perms
    cid = ref.removeprefix("staff:"); c = db.get(C, cid)
    if c is None: return False
    if me.id == c.person_id: return ref == cid and not is_note(c)
    if "shop_help.read" not in user_perms(db, me): return False
    w = who_of(db, c.about, c.about_id); p = w[2] if w else {"state": None, "district": None}; near = SA.where_of(db, me); return near.opens("warnings") and near.covers(p["state"], p["district"])

def _link(db: Session, viewer: str, url: str) -> str:
    from .media_scope import _mid, viewer_links
    from .routes_media import signed_attachment
    f = db.get(M.MediaFile, _mid(url) or ""); return viewer_links(db, url, viewer) if f and f.public else signed_attachment({"url": url})["url"]

def _tell(db: Session, c: C, title: str, body: str) -> None:
    db.add(M.Notice(user_id=c.person_id, kind="account", title=title[:120], body=body[:300], route="ShopCase", params={"id": c.id}))


def open_case(db: Session, a: M.User, about: str, rid: str, kind: str, mistake: str, reason: str, *, order: str = "", amount: int | None = None) -> C:
    w = who_of(db, about, rid)
    if not w: raise HTTPException(404, "Not found")
    person, name, _ = w
    if person == a.id: raise HTTPException(403, "Somebody else must look at this one")
    if kind not in KINDS or not fits(mistake, about): raise HTTPException(400, "Choose what went wrong")
    if about == "buyer":
        if kind == "money": raise HTTPException(400, "No money is taken off a buyer")
        if mistake in CLAIMS and not (order and db.get(S.ShopProblem, order)): raise HTTPException(400, "Enter the number of the complaint")
        if _was_right(db, order): raise HTTPException(409, "This complaint was right, or it isn't settled yet. It can't count against the buyer")
    if (kind == "hide") != (about in ("product", "link")) and kind != "warning": raise HTTPException(400, "This can't be done here")
    db.get(M.User, person, with_for_update={"key_share": True}, populate_existing=True)      # one case at a time for one person
    if same := next((c for c in db.scalars(select(C).where(C.about == about, C.about_id == rid, C.state.in_(("open", "answered")))) if not is_note(c) and kind_of(c) == kind and (kind != "warning" or mistake_of(c) == mistake and c.at > M.now_ms() - DAY)), None): raise HTTPException(409, f"There is already an open one: {same.id}")
    if order and (same := next((c for c in db.scalars(select(C).where(C.person_id == person, C.state.in_(("open", "answered", "decided")))) if not is_note(c) and c.steps[0].get("order") == order and mistake_of(c) == mistake and (kind_of(c) == kind or {kind_of(c), kind} == {"warning", "money"})), None)):
        raise HTTPException(409, f"This mistake in this order has a case already: {same.id}. One mistake counts once")
    proof = proof_of(db, order, person) if order else []; r = rules(db); had = warnings(db, person, about, rid); n = len(had); most = None
    if kind == "money":
        most = r["most"].get(mistake)
        if n < SM.WARNINGS: raise HTTPException(409, "Two warnings come first")
        if not proof: raise HTTPException(409, "Proof is needed")
        if most is None: raise HTTPException(409, "The amount for this mistake is not set")
        if type(amount) is not int or not 0 < amount <= most: raise HTTPException(409, "More than the amount set for this mistake")
    if kind == "block" and n < SM.WARNINGS: raise HTTPException(409, "Two warnings come first")
    if kind == "block" and not proof and not any(x.proof for x in had): raise HTTPException(409, "Proof is needed")
    now = M.now_ms(); c = C(about=about, about_id=rid, person_id=person, reason=reason.strip()[:600], proof=proof, penalty=amount if kind == "money" else None, answer="", answer_by=now + r["answerDays"] * DAY, state="open", at=now,
                            steps=[{"what": "opened", "kind": kind, "mistake": mistake, "by": a.id, "at": now, "order": order or None, "most": most, "warnings": n, "of": [x.id for x in had], "shown": own_view(db, order, person, about, proof) if proof else []}])
    db.add(c); db.flush(); _keep(db, c)
    if kind == "hide" and (i := db.get(S.ShopItem, rid, with_for_update=True, populate_existing=True)) and i.state in ("live", "hidden"):      # blocked, not waiting: a store that edits a waiting one could bring it back itself
        _step(c, "was", a.id, state=i.state); i.state, i.reason = "blocked", "LoopVib is looking at this product"; _show(db, i)
    _tell(db, c, ASKS.get(kind, KINDS[kind]), f"{name}: {MISTAKES[mistake][0]}. " + ("Nothing is taken off your money. " if kind == "warning" else "") + f"You have {r['answerDays']} days to tell your side.")
    return c


def decide(db: Session, a: M.User, c: C, yes: bool, why: str) -> None:
    now = M.now_ms(); k = kind_of(c); seen = {opener(c), *(x["by"] for x in c.steps or [] if x["what"] in ("decided", "dropped"))}
    if c.state not in ("open", "answered"): raise HTTPException(409, "This is settled already")
    if yes and c.about == "buyer" and _was_right(db, c.steps[0].get("order")): raise HTTPException(409, "A complaint of this buyer was right. Take this back")
    if yes and k in ("money", "block") and len(behind(db, c)) < SM.WARNINGS: raise HTTPException(409, "A warning behind this was taken back, or its objection isn't read yet")
    if a.id in seen or a.id == c.person_id: raise HTTPException(403, "Another person has to decide this one")
    early = any(x["what"] == "ok" for x in c.steps or [])
    if yes and c.state == "open" and (c.answer_by or 0) > now and not early: raise HTTPException(409, "The person still has time to answer")
    again = _appealed(c); c.state = "decided" if yes else "dropped"; c.decided_by, c.decided_at = a.id, now; _step(c, c.state, a.id, why=why[:300])
    if again and not yes: _undo(db, a, c)
    elif yes and not again: _do(db, a, c, why)
    if k == "hide" and not yes and (i := db.get(S.ShopItem, c.about_id, with_for_update=True, populate_existing=True)) and i.state == "blocked" and (was := next((x["state"] for x in c.steps if x["what"] == "was"), None)): i.state, i.reason = was, ""; _show(db, i)
    _tell(db, c, "Final answer" if again else KINDS[k], (("It stays as it was. " if again else "Decided by a person. ") if yes else "You were right. This is taken back. ") + why)

def _do(db: Session, a: M.User, c: C, why: str) -> None:
    from .models_shop_drivers import ShopDriver
    k = kind_of(c)
    if k == "money":
        n = [x.at for x in behind(db, c)]
        case = {"id": c.id, "warnings": n, "proof": c.proof, "toldAt": c.at, "answer": c.answer or any(x["what"] == "ok" for x in c.steps), "decidedBy": a.id, "decidedAt": c.decided_at, "amount": c.penalty, "most": rules(db)["most"].get(mistake_of(c)), "why": MISTAKES[mistake_of(c)][0]}
        SP.penalise(db, c.person_id, side_of(c.about), case)
    elif k == "hide" and (i := db.get(S.ShopItem, c.about_id, with_for_update=True, populate_existing=True)): i.state, i.reason = "blocked", why[:300]; _show(db, i)
    elif k == "block" and c.about == "store" and (s := db.get(S.ShopStore, c.about_id, with_for_update=True, populate_existing=True)) and s.state != "closed": _step(c, "was", a.id, state=s.state); s.state, s.reason, s.decided_at = "blocked", why[:300], M.now_ms(); s.version += 1
    elif k == "block" and c.about == "driver" and (d := db.get(ShopDriver, c.about_id, with_for_update=True, populate_existing=True)):
        _step(c, "was", a.id, state=d.state); d.state, d.reason, d.decided_at = "blocked", why[:300], M.now_ms(); d.version += 1
        from . import shop_drivers as SD; SD.stop_work(db, d)      # off duty, and what isn't picked up yet goes to somebody else; a packet on the way is brought

def _undo(db: Session, a: M.User, c: C) -> None:
    """The objection was right: the money goes back, the account opens as it was. A store or driver that was paused then is paused now."""
    from .models_shop_drivers import ShopDriver
    k = kind_of(c); was = next((x["state"] for x in reversed(c.steps or []) if x["what"] == "was"), None)
    if k == "money":
        side = side_of(c.about); SP.lock(db, f"{side}:{c.person_id}"); lines = SP.wallet(db, c.person_id, side); key = f"penalty:{c.id}"; took = next((x for x in lines if x["key"] == key), None)
        if took and lines[-1]["kind"] == "leave": raise HTTPException(409, "This wallet is closed. Give the money back by hand, then decide")
        if took: SP.give_back(db, c.person_id, side, key, -took["amount"], f"back:{c.id}", "Your objection was right", a.id)
    elif k == "block" and c.about in ("store", "driver"):      # a buyer has no row of their own: may_buy() reads the case
        x = db.get(S.ShopStore if c.about == "store" else ShopDriver, c.about_id, with_for_update=True, populate_existing=True)
        if x and x.state == "blocked" and was and was != "blocked" and not _other_block(db, c): x.state, x.reason = was, ""; x.version += 1

def _other_block(db: Session, c: C) -> bool:
    return any(kind_of(x) == "block" and holds(x) for x in db.scalars(select(C).where(C.about == c.about, C.about_id == c.about_id, C.id != c.id, HOLDS)))


def point_out(db: Session, about: str, rid: str, mistake: str, why: str, *, order: str = "", by: str = MACHINE) -> C | None:
    """A machine saw something (two photos alike, "delivered" far from the door). Staff read it, nobody else; it counts for nothing. Once for one thing. The caller commits."""
    w = who_of(db, about, rid)
    if not w or not fits(mistake, about): return None
    for c in db.scalars(select(C).where(C.about == about, C.about_id == rid).order_by(C.at.desc()).limit(50)):
        if is_note(c) and mistake_of(c) == mistake and (c.steps[0].get("order") or "") == order: return c
    c = C(about=about, about_id=rid, person_id=w[0], reason=why.strip()[:600], proof=[], answer="", state="noted", at=M.now_ms(), steps=[{"what": "noted", "kind": "warning", "mistake": mistake, "by": by, "at": M.now_ms(), "order": order or None}]); db.add(c); db.flush(); return c


# ---------------------------------------------------------------- the person's own side: never behind a switch
def _out(db: Session, c: C, full: bool = False) -> dict:
    """Never who of the staff it was."""
    def pic(x): return _link(db, c.person_id, x)
    now = M.now_ms(); k = kind_of(c); w = who_of(db, c.about, c.about_id); said = [x for x in c.steps or [] if x["what"] in ("answer", "appeal")]
    can = (c.state == "open" and not said) or (c.state == "decided" and not _appealed(c) and (c.decided_at or 0) > now - APPEAL)
    o = {"id": c.id, "kind": k, "title": KINDS[k], "about": c.about, "name": w[1] if w else "", "mistake": MISTAKES[mistake_of(c)][0], "order": (c.steps or [{}])[0].get("order"), "reason": c.reason, "state": c.state, "penalty": c.penalty, "at": c.at, "answerBy": c.answer_by,
         "canAnswer": can, "canAccept": c.state == "open" and not said and not any(x["what"] == "ok" for x in c.steps or []), "final": _appealed(c) and c.state in ("decided", "dropped")}
    if k == "warning": o["number"], o["of"] = min(SM.WARNINGS, sum(x.at <= c.at and x.id != c.id for x in warnings(db, c.person_id, c.about, c.about_id)) + 1), SM.WARNINGS
    if full:
        o |= {"proof": [pic(x) for x in shown(c)], "more": len(c.proof or []) - len(shown(c)), "answers": [{"text": x.get("text", ""), "photos": [pic(y) for y in x.get("photos") or []], "at": x["at"]} for x in said],
              "steps": [{"what": x["what"], "at": x["at"], "why": x.get("why", "")} for x in c.steps or [] if x["what"] != "was"]}
    return o

def _mine(db: Session, u: M.User, cid: str, lock: bool = False) -> C:
    c = db.get(C, cid, with_for_update=True, populate_existing=True) if lock else db.get(C, cid)
    if not c or c.person_id != u.id or c.about == "money" or is_note(c): raise HTTPException(404, "Not found")
    return c

@router.get("/shop/cases")
def cases(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"items": [_out(db, c) for c in db.scalars(select(C).where(C.person_id == u.id, C.about != "money").order_by(C.at.desc()).limit(100)) if not is_note(c)]}

@router.get("/shop/cases/{cid}")
def case(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(db, _mine(db, u, cid), True)

@router.post("/shop/cases/{cid}/ok")
def understood(cid: str, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    c = _mine(db, u, cid, True)
    if not _out(db, c)["canAccept"]: raise HTTPException(409, "There is nothing to answer now")
    _step(c, "ok", u.id); db.commit(); return _out(db, c, True)

class AnswerIn(BaseModel): text: str = Field(min_length=5, max_length=2000); photos: list[str] = Field(default_factory=list, max_length=4)

@router.post("/shop/cases/{cid}/answer")
def answer(cid: str, b: AnswerIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    c = _mine(db, u, cid, True); text = b.text.strip()
    if not _out(db, c)["canAnswer"]: raise HTTPException(409, "There is nothing to answer now")
    if len(text) < 5: raise HTTPException(400, "Tell us what happened")
    _step(c, "appeal" if c.state == "decided" else "answer", u.id, text=text, photos=files(db, u.id, b.photos, 4)); c.answer = text; c.state = "answered"
    audit(db, u.handle, "shop.case.answer", c.id); db.commit(); return _out(db, c, True)


# ---------------------------------------------------------------- the staff's desk
def _choices(about: str) -> list: return [[k, v[0]] for k, v in MISTAKES.items() if fits(k, about)]
TABS = {"": "To decide", "noted": "Pointed out", "open": "Waiting for an answer", "done": "Settled"}

@SA.desk("warnings", "Warnings and blocking", area="shop_help", group="Support", busy=lambda db: db.scalar(select(C.id).where(C.state.in_(("open", "answered"))).limit(1)) is not None)
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); r = rules(db); rows = []
    for s in db.scalars(select(S.ShopStore).where(or_(S.ShopStore.id == q.q, S.ShopStore.name.icontains(q.q, autoescape=True)), S.ShopStore.state != "draft").order_by(S.ShopStore.name).limit(20)) if len(q.q) > 2 else ():
        if q.where.covers(s.state_code, s.district): rows.append({"id": f"store:{s.id}", "cells": [s.name, "Store", "", s.state, {"at": s.at}]})
    for about in ("driver", "product", "buyer") if len(q.q) > 1 and " " not in q.q else ():
        if (w := who_of(db, about, q.q)) and q.where.covers(w[2]["state"], w[2]["district"]): rows.append({"id": f"{about}:{q.q}", "cells": [w[1], about.title(), "", "", ""]})
    want = C.state == "noted" if q.tab == "noted" else C.state.in_(("decided", "dropped")) if q.tab == "done" else (C.state == "open") & (C.answer_by > now) if q.tab == "open" else or_(C.state == "answered", (C.state == "open") & (C.answer_by <= now))
    sel = select(C).where(want).order_by(C.at.desc())
    if q.after.isdigit(): sel = sel.where(C.at < int(q.after))
    got = list(db.scalars(sel.limit(q.limit * (1 if q.where.all else 5))))
    for c in got:
        w = who_of(db, c.about, c.about_id); p = w[2] if w else {"state": None, "district": None}
        if not q.where.covers(p["state"], p["district"]) or (q.state and p["state"] != q.state) or (q.district and p["district"] != q.district) or (q.q and q.q.lower() not in f"{c.id} {w[1] if w else ''}".lower()): continue
        rows.append({"id": c.id, "cells": [w[1] if w else "Not here any more", KINDS[kind_of(c)], MISTAKES[mistake_of(c)][0], {"open": "Waiting for an answer" if (c.answer_by or 0) > now else "No answer came", "answered": "Answered", "decided": "Decided", "dropped": "Taken back", "noted": "Pointed out, nobody was told"}[c.state], {"at": c.at}]})
    return {"head": ["Who", "What", "Why", "Now", "Since"], "rows": rows, "tabs": [[k, v] for k, v in TABS.items()], "next": str(got[-1].at) if len(got) >= q.limit else None, "note": "Search a store by its name or number, or paste the number of a buyer, a delivery person or a product, to open a new one.",
            "settings": [{"key": "answerDays", "name": "Days to answer", "note": "7 to 30", "kind": "number", "value": r["answerDays"]}, {"key": "countDays", "name": "Days a warning counts", "note": "30 to 3650", "kind": "number", "value": r["countDays"]}, *({"key": k, "name": v[0], "note": "The most that can be taken off. Ask your lawyer first", "kind": "paise", "value": r["most"].get(k)} for k, v in MISTAKES.items() if v[1] != "buyer")]}

@SA.one("warnings")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    about, _, ref = rid.partition(":")
    if ref:
        w = who_of(db, about, ref) if about in ("buyer", "store", "driver", "product", "link") else None
        if not w: return None
        n = warnings(db, w[0], about, ref); what = {"key": "mistake", "name": "What went wrong", "kind": "choice", "choices": _choices(about), "must": True}; order = {"key": "order", "name": "Number of the order or complaint (its photos are the proof)", "kind": "text"}
        acts = [{"key": "warn", "name": "Give a warning", "fields": [what, order]}]
        if about in ("product", "link"): acts.append({"key": "hide", "name": "Take it out of the shop", "danger": True, "fields": [what, order]})
        elif about != "buyer": acts.append({"key": "money", "name": "Ask to take money off", "danger": True, "fields": [what, {**order, "must": True}, {"key": "amount", "name": "Amount", "kind": "paise", "must": True}]})
        if about not in ("product", "link"): acts.append({"key": "block", "name": "Ask to stop this account", "danger": True, "fields": [what, order]})
        return {"title": w[1], "tags": [f"{len(n)} warnings count"], "place": w[2], "table": {"head": ["Warning", "When"], "rows": [[MISTAKES[mistake_of(c)][0], {"at": c.at}] for c in n]}, "actions": acts}
    c = db.get(C, rid)
    if not c or c.about == "money": return None      # a question about a payment has its own desk (money_sending.py)
    w = who_of(db, c.about, c.about_id); names = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({x["by"] for x in c.steps or []}))).all()); done = c.state in ("decided", "dropped")
    names[MACHINE] = "RAJI"
    say = {"opened": "Opened", "noted": "Pointed out", "used": "A warning was given", "ok": "“I understand”", "answer": "Their side", "appeal": "Doesn't agree with the decision", "decided": "Decided", "dropped": "Taken back", "was": "Before that"}
    return {"title": w[1] if w else "Not here any more", "tags": [KINDS[kind_of(c)], c.state], "place": w[2] if w else {"state": None, "district": None},
            "facts": [["What went wrong", "", MISTAKES[mistake_of(c)][0]], ["Reason", "", c.reason], *([["Amount", "", {"paise": c.penalty}]] if c.penalty else []), *([["Answer until", "", {"at": c.answer_by}]] if c.answer_by else []), *([["Their side", "", c.answer]] if c.answer else [])],
            "pictures": [_link(db, a.id, x) for x in [*(c.proof or []), *(y for s in c.steps or [] for y in s.get("photos") or [])]],
            "table": {"head": ["Step", "Who", "When"], "rows": [[say.get(x["what"], x["what"]), names.get(x["by"], "Left"), {"at": x["at"]}] for x in c.steps or []]},
            "actions": [{"key": "warn", "name": "Give a warning", "danger": True}, {"key": "drop", "name": "Nothing is wrong"}] if c.state == "noted" and a.id != c.person_id else [] if done or c.state == "noted" or a.id in (opener(c), c.person_id) or any(x["by"] == a.id for x in c.steps if x["what"] in ("decided", "dropped")) else [{"key": "yes", "name": "It stands", "danger": True}, {"key": "no", "name": "Take it back"}]}

@SA.act("warnings")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    about, _, ref = rid.partition(":")
    if ref:
        c = open_case(db, a, about, ref, {"warn": "warning"}.get(action, action), str(values.get("mistake") or ""), reason, order=str(values.get("order") or "").strip()[:40], amount=values.get("amount")); return {"said": "Sent. The person can tell their side", "id": c.id}
    c = db.get(C, rid, with_for_update=True, populate_existing=True)
    if c.state == "noted":
        if action == "warn": n = open_case(db, a, c.about, c.about_id, "warning", mistake_of(c), reason, order=c.steps[0].get("order") or ""); _step(c, "used", a.id, case=n.id)
        else: _step(c, "dropped", a.id, why=reason[:300])
        c.state, c.decided_by, c.decided_at = "dropped", a.id, M.now_ms(); return {"said": "Sent. The person can tell their side" if action == "warn" else "Put away. Nobody was told"}
    decide(db, a, db.get(C, rid, with_for_update=True, populate_existing=True), action == "yes", reason); return {"said": "Decided"}

@SA.save("warnings")
def _save(db: Session, a: M.User, values: dict) -> None:
    r = kv_lock(db, "shop", "mistakes"); v = dict(r.value or {}); most = dict(v.get("most") or {})
    for k, n in values.items():
        if k == "answerDays":
            if type(n) is not int or not 7 <= n <= 30: raise HTTPException(400, "Use 7 to 30 days")
            v[k] = n
        elif k == "countDays":
            if type(n) is not int or not 30 <= n <= 3650: raise HTTPException(400, "Use 30 to 3650 days")
            v[k] = n
        elif n is None: most.pop(k, None)
        elif type(n) is not int or not 0 < n <= 10_000_000: raise HTTPException(400, "Enter an amount")
        else: most[k] = n
    r.value = {**v, "most": most}

@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    if not w.all: return None
    n = sum(1 for _ in db.scalars(select(C.id).where(or_(C.state == "answered", (C.state == "open") & (C.answer_by <= M.now_ms()))).limit(1000))); return {"name": "Warnings to decide", "value": n, "note": "", "desk": "warnings"}
