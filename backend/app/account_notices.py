"""What people are told about their account (owner's module 56, 17 Dec), on the notices, words and mail there are. features.accountNotices, OFF.

  told(db, uid, key, route=None, params=None, **values)     any file: one notice in staff's words (notice_words.WORDS), in the caller's transaction
  GET|PUT /admin/notice-ways {key, push, mail, reason}      which way a kind goes. In the app always; the phone and e-mail are staff's choice
E-mail goes only to an address the person proved, through the mail service in Plugs, and only for account things: never news or promotions. No SMS, ever.
The person's own choices (quiet hours, kinds, pause) hold as for every other notice: push.py decides."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["notices"]); CFG = "noticeWays"
BASE["features"].setdefault("accountNotices", False); META["accountNotices"] = ("core", "vibeloop6", "normal", [])
# key -> may it go by e-mail at all, and what happens while staff chose nothing (push, mail)
KINDS = {"account.state": (True, False, True), "account.stopped": (True, False, True), "account.back": (True, True, True), "benefit.on": (True, True, False), "benefit.soon": (True, True, False), "benefit.off": (True, True, False), "coupon.on": (False, True, False),
         "invite.work": (True, True, False), "booking.yes": (True, True, False), "invoice.ready": (True, True, False), "team.news": (False, True, False)}

STOP: set[str] = set()      # kinds that staff may also stop altogether (booking_notices.py)

def ways(db: Session) -> dict:
    v = (r.value or {}) if (r := db.get(M.KV, ("appcfg", CFG))) else {}
    return {k: {"push": bool((v.get(k) or {}).get("push", push)), "mail": may and bool((v.get(k) or {}).get("mail", mail)), "mayMail": may, "send": k not in STOP or (v.get(k) or {}).get("send") is not False, "mayStop": k in STOP} for k, (may, push, mail) in KINDS.items()}


def told(db: Session, uid: str, key: str, route: str | None = None, params: dict | None = None, **values) -> bool:
    """False while the switch is off. Nothing is committed here. Give `once` a text to say a thing one time only."""
    from .feature_center import may
    from .notice_words import lang_of, say
    once = values.pop("once", None); u = db.get(M.User, uid)
    if not u or key not in KINDS or not may(db, u, "accountNotices"): return False
    if once:
        from .ads_notices import _once
        if not _once(db, f"acc:{uid}:{key}:{once}"[:120]): return False
    w = ways(db)[key]; title, body = say(db, key, lang_of(db, u), **values)
    db.add(M.Notice(user_id=uid, kind="account", title=title, body=body, route=route, params={**(params or {}), **({} if w["push"] else {"noPush": True})}))
    if w["mail"]:
        from .pay_notices import mail_later
        mail_later(db, u, title, body)
    return True


class WayIn(BaseModel): key: str = Field(max_length=40); push: StrictBool; mail: StrictBool; send: StrictBool = True; reason: str = Field(min_length=3, max_length=300)
@router.get("/admin/notice-ways")
def get_ways(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .notice_words import NEEDS, WORDS, _on
    from .pay_notices import mailed
    from .providers import smtp
    on = {f: _on(db, f) for f in set(NEEDS.values())}
    return {"items": [{"key": k, "when": WORDS[k][0], "off": k in NEEDS and not on[NEEDS[k]], **w} for k, w in ways(db).items()], "mailReady": bool(smtp.config(db)), "mails": mailed(db)}
@router.put("/admin/notice-ways")
def put_ways(b: WayIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if b.key not in KINDS: raise HTTPException(404, "No such notice")
    if b.mail and not KINDS[b.key][0]: raise HTTPException(422, "This one never goes by e-mail")
    if not b.send and b.key not in STOP: raise HTTPException(422, "People need this one: it can't be stopped")
    r = kv_lock(db, "appcfg", CFG); r.value = {**(r.value or {}), b.key: {"push": b.push, "mail": b.mail, **({} if b.send else {"send": False})}}
    audit(db, a.handle, "notice.ways", f"{b.key}: phone {b.push}, e-mail {b.mail}{'' if b.send else ', stopped'} ({b.reason})"[:300]); db.commit(); return get_ways(a, db)
