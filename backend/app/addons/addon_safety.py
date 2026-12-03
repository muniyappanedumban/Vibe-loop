"""R152 section 10: safety for the add-ons that can hurt somebody (Confession Box, Expense Cards, Gift Pool, Shared Budget, Mood Weather, Check-in Circle, Local Deals).
Reports go through Speak Up, so they land in the staff queue that exists (warn, remove, suspend, audit log, time limits). No second queue, no new table.
A report shows staff whose it is; the person who reports never learns it. Nothing here hides a note from people who blocked its writer: that would tell them who wrote it.
Old moods, notes and nods are only deleted when admin sets a number of days (addons.keep*Days, 0 = keep)."""
from sqlalchemy import delete
from sqlalchemy.orm import Session
from .. import models as M
from ..models import now_ms
from ..routes_speakup import register_target
from .routes_addons_b6 import B6CheckIn, B6Gift
from .routes_addons_b9 import Budget, BudgetSpend, Confession, ConfessionBox
from .routes_addons_b10 import B10Nod, B10NodArea
from .routes_addons_b12 import B12Deal, get_deal
from .routes_addons_b15 import B15CardShare, B15PayCard
from .routes_addons_b16 import B16Weather

DAY = 86_400_000

def _member(db: Session, u: M.User, cid: str | None) -> bool:
    c = db.get(M.Conv, cid or ""); return bool(c) and u.id in (c.members or [])

def _drop(model, what: str):
    def remove(db: Session, i: str) -> str | None:
        if not (x := db.get(model, i)): return None
        db.delete(x); return f"removed {what}:{i}"
    return remove

def _in_chat(kind: str, model, label, owner, conv=lambda db, x: x.conv_id, removable: bool = True, insiders=None):      # not removable: a whole group's list, not one person's words
    def info(db: Session, i: str): x = db.get(model, i); return {"label": label(x)[:700], "userId": owner(x)} if x else None
    register_target(kind, info=info, visible=lambda db, u, i: bool(x := db.get(model, i)) and _member(db, u, conv(db, x)), remove=_drop(model, kind) if removable else None, others_only=True, keep=True, insiders=insiders)

def _box_conv(db: Session, x): return getattr(db.get(ConfessionBox, x.box_id), "conv_id", None)
def confession_insiders(db: Session, i: str) -> set[str]:
    x = db.get(Confession, i); c = db.get(M.Conv, _box_conv(db, x) or "") if x else None
    return set(c.members or []) if c else set()
_in_chat("confession", Confession, lambda x: f"Confession Box note: {x.text}", lambda x: x.user_id, _box_conv, insiders=confession_insiders)
_in_chat("giftpool", B6Gift, lambda x: f"Gift Pool for {x.for_name}: {x.idea}", lambda x: x.organiser_id, removable=False)
_in_chat("budget", Budget, lambda x: f"Shared Budget: {x.title}", lambda x: x.created_by, removable=False)
_in_chat("spend", BudgetSpend, lambda x: f"Shared Budget entry: {x.note}", lambda x: x.user_id, lambda db, x: getattr(db.get(Budget, x.budget_id), "conv_id", None))
_in_chat("mood", B16Weather, lambda x: f"Mood Weather note: {x.note}", lambda x: x.user_id)
_in_chat("checkin", B6CheckIn, lambda x: f"Check-in note: {x.note}", lambda x: x.user_id)

def _card_info(db: Session, i: str): c = db.get(B15PayCard, i); return {"label": f"Payee card: {c.name}, {c.upi}"[:700], "userId": c.owner_id} if c else None
def _card_seen(db: Session, u: M.User, i: str) -> bool:
    from sqlalchemy import select
    return any(_member(db, u, s.conv_id) for s in db.scalars(select(B15CardShare).where(B15CardShare.card_id == i)))
register_target("paycard", info=_card_info, visible=_card_seen, remove=_drop(B15PayCard, "paycard"), others_only=True, keep=True)

def _deal_info(db: Session, i: str): d = db.get(B12Deal, i); return {"label": f"Local deal: {d.shop}, {d.text}"[:700], "userId": d.user_id, "hidden": d.hidden} if d else None
def _deal_seen(db: Session, u: M.User, i: str) -> bool:
    from fastapi import HTTPException
    try: get_deal(db, i, u); return True
    except HTTPException: return False
def _deal_hide(db: Session, i: str) -> str | None:
    d = db.get(B12Deal, i)
    if not d: return None
    d.hidden = True; return f"hidden deal:{i}"
register_target("deal", info=_deal_info, visible=_deal_seen, remove=_deal_hide, others_only=True, keep=True)

KEEP = (("addons.keepMoodDays", (B16Weather, B6CheckIn)), ("addons.keepConfessionDays", (Confession,)), ("addons.keepNodDays", (B10Nod, B10NodArea)))
def sweep(db: Session) -> int:
    """Deletes what is older than admin's number of days. 0 (the default) keeps everything."""
    from ..routes_addons import on
    n = 0
    for key, models in KEEP:
        if not (days := int(on(db, None, key) or 0)): continue
        for m in models: n += db.execute(delete(m).where(m.at < now_ms() - days * DAY)).rowcount or 0
    db.commit(); return n
