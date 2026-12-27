"""The one chat of a shop order (owner, 16 Dec 2026: order news and the bill inside the Hush chat). features.shop and shopOrderChat, OFF. Made like the chat of a Lift (lift_chat.py).

When the store says yes, a Hush chat of the buyer, the store's owner and the one who said yes opens, with the order's number as its name and a line for each step. Nobody owns it and nobody
can be added. The delivery person isn't in it: what a buyer and a store say to each other isn't theirs to read. Admin's hours after the end it closes; what was said stays readable.
The bill is never copied into the chat: the buttons under it ask the order's own page, so only those who may see it get it, also later."""
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_drivers as D, shop_orders as OR
from .config_resolver import BASE
from .feature_registry import META
from .routes_chat import add_message
from .routes_groups import G, save
from .session_end import after_commit
from .shop_times import TIMES, rule

PART, HOUR, NOBODY = "shopOrderChat", 3_600_000, "loopvib"      # NOBODY: the owner of the chat; no account has this name as its id
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("chat", "vibeloop4", "normal", ["shop"]))
TIMES["shopChatH"] = (72, 1, 720, "hours", "The chat stays open after an order", "Orders")
SAY = {"accepted": "The store said yes. Ask here about this order.", "packed": "Packed.", "picked_up": "On the way.", "delivered": "Delivered. The bill is under this chat.", "cancelled": "Cancelled.", "came_back": "It went back to the store."}
DRIVER = {"taken": "{a} brings it and goes to the store now.", "at_door": "{a} is at the door."}

def chat_id(pid: str) -> str: return f"cvs_{pid}"[:40]
def chat(db: Session, pid: str, lock: bool = False) -> M.Conv | None: return db.get(M.Conv, chat_id(pid), with_for_update=lock, populate_existing=lock)

def _say(db: Session, c: M.Conv, text: str) -> None:
    from .lift_chat import _fresh
    by = next((u for i in c.members or [] if (u := db.get(M.User, i))), None)
    if by: add_message(db, c, by, "system", text); after_commit(db, _fresh, list(c.members), c.id)

def on_move(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, frm: str, to: str) -> None:
    """shop_orders.ON_MOVE, in the same transaction."""
    from . import shop_hush as SH
    if SH.on_move(db, o, p, frm, to): return      # shopInHush: the order came from the store's 1:1 chat and is told there, not in a second chat
    s = db.get(S.ShopStore, p.store_id); c = chat(db, p.id, True)
    if not c:
        buyer, owner = db.get(M.User, o.buyer_id), db.get(M.User, s.owner_id)
        if to != "accepted" or not buyer or not owner or o.way == "outside" or not (B.on(db, buyer, PART) and B.on(db, owner, PART, s)): return
        by = next((x.get("by") for x in reversed(p.steps or []) if x["to"] == "accepted" and x.get("who") == "S"), None)
        ids = list(dict.fromkeys(i for i in (buyer.id, owner.id, by if by in B.people_of(db, s, "orders") else None) if i))
        if len(ids) < 2: return
        c = M.Conv(id=chat_id(p.id), title=f"{o.number}: {s.name}"[:80], group=True, members=ids, created_by=NOBODY, module="hush", visibility="private", state={**{i: {} for i in ids}, G: {"owner": NOBODY, "admins": [], "approval": True, "shop": {"order": o.id, "part": p.id, "store": s.id, "buyer": buyer.id}}})
        db.add(c); db.flush()
    why = (p.steps or [{}])[-1].get("why") if to in ("cancelled", "came_back") else None
    if text := SAY.get(to): _say(db, c, text + (f" {why}" if why else ""))
    if to in S.OVER: g = dict((c.state or {}).get(G) or {}); save(c, {**g, "endsAt": M.now_ms() + rule(db, "shopChatH", s) * HOUR})

def on_step(db: Session, j, old: str) -> None:
    """What only the delivery person's own steps say. The others come with the order itself."""
    from . import shop_hush as SH
    if SH.on_step(db, j, old): return
    if j.work == "parcels" or j.state == old or j.state not in DRIVER or not (c := chat(db, j.order_ref, True)): return
    w = db.get(M.User, j.driver_id) if j.driver_id else None
    if w: _say(db, c, DRIVER[j.state].format(a=w.name.split(" ")[0]))

def facts(c: M.Conv, uid: str) -> dict:
    """For the buttons under the chat (routes_chat.conv_json)."""
    x = ((c.state or {}).get(G) or {}).get("shop") if c.group else None
    return {"shopOrder": {"order": x["order"], "part": x["part"], "store": None if uid == x["buyer"] else x["store"]}} if x else {}

OR.ON_MOVE.append(on_move); D.ON_STEP.append(on_step)
