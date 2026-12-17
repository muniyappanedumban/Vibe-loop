"""Late parcels (admin, Shop > Delivery people): orders of stores that go by courier or post and are late: not sent in time, or past the promised day. Read only: the numbers come
from shop_send.py, staff decide on the order's own desk. The buyer's address and the slip's photo are never shown here."""
from sqlalchemy import String, literal_column, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA
from .shop_send import NS

P = S.ShopOrderPart
CHOICE = {"wait": "Waits", "money": "Wants the money back", "person": "Asked for a person"}


def late(db: Session, where: SA.Where, tab: str = "send", state: str = "", district: str = "", say: str = "") -> list[tuple]:
    """(part, order, store, what is kept) of the late ones, the longest late first."""
    now = M.now_ms(); out = []; field = "until" if tab == "way" else "by"; due = literal_column(f"cast(kv.value ->> '{field}' as bigint)")
    q = select(M.KV, P, S.ShopOrder, S.ShopStore).join(P, P.id == M.KV.key).join(S.ShopOrder, S.ShopOrder.id == P.order_id).join(S.ShopStore, S.ShopStore.id == P.store_id).where(M.KV.ns == NS, P.service == "courier", P.state.not_in((*S.OVER, "came_back", "placed", "delivered")), due < now)
    sent = literal_column("(kv.value ->> 'sentAt')", String); q = q.where(sent.is_not(None) if tab == "way" else sent.is_(None))
    if (here := where.sql(S.ShopStore.state_code, S.ShopStore.district)) is not None: q = q.where(here)
    for r, p, o, s in db.execute(q.order_by(due, P.id).limit(1000)):
        if (state and s.state_code != state) or (district and s.district != district) or (say and say not in f"{o.number} {s.name} {r.value.get('number') or ''}".lower()): continue
        out.append((p, o, s, r.value))
    return out


@SA.desk("late-parcels", "Late parcels", area="shop_drivers", group="Delivery people", busy=lambda db: bool(late(db, SA.Where()) or late(db, SA.Where(), "way")))
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = "way" if q.tab == "way" else "send"; off = int(q.after) if q.after.isdigit() else 0; rows = late(db, q.where, tab, q.state, q.district, q.q.strip().lower()); now = M.now_ms()
    return {"tabs": [{"key": "send", "name": "Not sent in time"}, {"key": "way", "name": "Late on the way"}], "head": ["Order", "Store", "City", "Company", "Should be", "Days late", "The buyer"], "note": "Only the company itself knows where a parcel is. Open the order to help.",
            "rows": [{"id": p.id, "cells": [o.number, s.name, s.town or "", (v.get("company") or {}).get("name") or "Not sent yet", {"at": (w := int(v["until" if tab == "way" else "by"]))}, (now - w) // 86_400_000, CHOICE.get(v.get("choice") or "", "")]} for p, o, s, v in rows[off:off + q.limit]], "next": str(off + q.limit) if len(rows) > off + q.limit else None}


@SA.one("late-parcels")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    p = db.get(P, rid); r = db.get(M.KV, (NS, rid)); s = db.get(S.ShopStore, p.store_id) if p else None; o = db.get(S.ShopOrder, p.order_id) if p else None
    if not (p and r and s and o) or p.service != "courier": return None
    v = r.value; day = lambda k: {"at": v[k]} if v.get(k) else {"unset": True}      # noqa: E731
    return {"title": f"Order {o.number}", "tags": [s.name], "place": {"state": s.state_code, "district": s.district}, "facts": [["To be sent by", "", day("by")], ["Sent", "", day("sentAt")], ["Company", "", (v.get("company") or {}).get("name") or {"unset": True}], ["Number", "", v.get("number") or {"unset": True}],
            ["Promised until", "", day("until")], ["What the company said last", "", str((v.get("step") or {}).get("text") if isinstance(v.get("step"), dict) else v.get("step") or "") or {"unset": True}], ["The buyer", "", CHOICE.get(v.get("choice") or "", "Has not chosen")]], "actions": []}
