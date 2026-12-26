"""Is this person in the group? One place for switches, coupons, special accounts, families, employees and colleges (17 Dec, module 52).

Nothing is stored here. The owner of a kind registers one function that reads its own table, so who left is out with the next question, and there is no second list.
A key is "kind:id", or "kind:*" for everybody of that kind. A kind or an id that isn't there is a no. Names and rules for the others: .coord/MULTI_BRAND_GAPS_17DEC.md.
  GET /admin/people-groups?keys=      the kinds, for the admin's picker, and the names of the groups asked for (keys with commas between)
  GET /admin/people-groups/{kind}?q=  the groups of one kind: names of groups, never of people"""
import re
from typing import Callable, Iterable
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["access"])
KEY = re.compile(r"([a-z]{2,16}):(\*|[A-Za-z0-9_.-]{1,40})")
KINDS: dict[str, tuple[str, Callable, Callable | None]] = {}      # kind -> (name, of(db, uid) -> ids, choices(db, q) -> [{id, name}])


def register(kind: str, name: str, of: Callable[[Session, str], Iterable[str]], choices: Callable | None = None) -> None:
    if not KEY.fullmatch(f"{kind}:*"): raise ValueError(f"{kind}: small letters only, 2 to 16")
    if kind in KINDS and KINDS[kind][1] is not of: raise ValueError(f"{kind} is registered already")
    KINDS[kind] = (name, of, choices)

def valid(key: str) -> bool: return bool((m := KEY.fullmatch(key or "")) and m[1] in KINDS)

EVERYBODY = "creator:*"      # a new account starts as a creator, so nearly everybody is in it: good for a list of people, never for a price or a product only some may have
def narrow(key: str) -> bool: return valid(key) and key != EVERYBODY

def any_of(db: Session, uid: str | None, keys: Iterable[str]) -> set[str]:
    """Those of the keys this person is in now. Each kind is read once."""
    want: dict[str, set[str]] = {}
    for k in keys:
        if valid(k): kind, i = k.split(":", 1); want.setdefault(kind, set()).add(i)
    if not uid: return set()
    out = set()
    for kind, ids in want.items():
        have = set(KINDS[kind][1](db, uid))
        if have: out |= {f"{kind}:{i}" for i in ids if i == "*" or i in have}
    return out

def in_group(db: Session, uid: str | None, key: str) -> bool: return key in any_of(db, uid, (key,))

def mine(db: Session, uid: str) -> list[str]:
    """Every group of one person, for their own account page. One read for each kind: never for a list of people."""
    return [f"{kind}:{i or '*'}" for kind, (_, of, _c) in KINDS.items() for i in sorted(set(of(db, uid)))]


# ---------------------------------------------------------------- the kinds that are there already. "" = the kind has no groups inside
def _creator(db: Session, uid: str) -> list[str]: return [""] if db.scalar(select(M.User.role).where(M.User.id == uid)) == "creator" else []
def _business(db: Session, uid: str) -> list[str]:
    from .models_ads import Advertiser as A
    return list(db.scalars(select(A.id).where(A.owner_id == uid)))
def _plan(db: Session, uid: str) -> list[str]:
    S = M.Subscription; return list(db.scalars(select(S.plan_id).where(S.user_id == uid, S.status == "active", S.renews_at > M.now_ms())))
def _plans(db: Session, q: str) -> list[dict]:
    P = M.Plan; return [{"id": i, "name": n} for i, n in db.execute(select(P.id, P.name).where(P.name.ilike(f"%{q}%")).order_by(P.name).limit(50))]
def _hand(db: Session, uid: str) -> list[str]:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == "access_groups", M.KV.key == uid)); return [str(g) for g in (v or {}).get("groups") or []]
def _hands(db: Session, q: str) -> list[dict]:
    g = func.jsonb_array_elements_text(M.KV.value.cast(JSONB)["groups"]).label("g"); s = select(g).where(M.KV.ns == "access_groups", func.jsonb_typeof(M.KV.value.cast(JSONB)["groups"]) == "array").subquery()
    return [{"id": x, "name": x} for x in db.scalars(select(s.c.g).distinct().where(s.c.g.ilike(f"%{q}%")).order_by(s.c.g).limit(50))]
register("creator", "Creators", _creator); register("business", "Business accounts", _business); register("plan", "People with a plan", _plan, _plans); register("list", "Groups made by our team", _hand, _hands)


STAFF = perm("config.read")
@router.get("/admin/people-groups")
def kinds(keys: str = Query("", max_length=4000), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    want = {k for k in keys.split(",") if valid(k) and not k.endswith(":*")}; names = {}
    for kind in {k.split(":")[0] for k in want}:
        if c := KINDS[kind][2]: names |= {key: x["name"] for x in c(db, "") if (key := f"{kind}:{x['id']}") in want}
    return {"items": [{"kind": k, "name": n, "choices": c is not None} for k, (n, _, c) in KINDS.items()], "names": names}

@router.get("/admin/people-groups/{kind}")
def choices(kind: str, q: str = Query("", max_length=60), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if kind not in KINDS: raise HTTPException(404, "Not found")
    c = KINDS[kind][2]; like = q.strip().replace("%", "").replace("_", r"\_"); return {"items": [{"id": x["id"], "name": x["name"]} for x in (c(db, like) if c else [])][:50]}
