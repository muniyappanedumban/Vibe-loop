"""R175 automatic ad-wallet top-up: the advertiser's settings and the admin's run (test mode only)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import auto_topup as AT
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter()


class AutoIn(BaseModel):
    enabled: bool; mandateAccepted: bool = False
    thresholdPaise: int = Field(default=0, ge=0, le=100_000_000); amountPaise: int = Field(default=0, ge=0, le=100_000_000)
    monthlyCapPaise: int = Field(default=0, ge=0, le=1_000_000_000)


@router.get("/business/wallet/auto-topup")
def get_auto(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    from .routes_money import settings
    a = my_adv(db, u); c = AT.cfg(db, a.id)
    return {**c, "switch": bool(settings(db)["adAutoTopup"]), "testMode": True, "usedThisMonth": AT.used_this_month(db, a.id)}


@router.put("/business/wallet/auto-topup")
def put_auto(b: AutoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .biz_access import GRANTS, role_in
    from .routes_advertisers import my_adv, policy
    from .routes_money import gate, settings
    gate(db, u, "money"); gate(db, u, "ads")
    from . import sandbox
    if not sandbox.enabled(): raise HTTPException(403, "Automatic top-up is test mode only")
    if not settings(db)["adAutoTopup"]: raise HTTPException(403, "Automatic top-up is not switched on")
    a = my_adv(db, u)
    if "billing.write" not in GRANTS.get(role_in(db, u)[1], set()): raise HTTPException(403, "Only billing managers can set automatic top-up")
    cur = AT.cfg(db, a.id)
    c = {"enabled": b.enabled, "thresholdPaise": b.thresholdPaise, "amountPaise": b.amountPaise, "monthlyCapPaise": b.monthlyCapPaise, "mandate": cur["mandate"]}
    if b.enabled:
        AT.validate(c, policy(db)["minTopup"])
        if not cur["mandate"]:
            if not b.mandateAccepted: raise HTTPException(400, "Accept the payment mandate first")
            c["mandate"] = AT.new_mandate()
    db.merge(M.KV(ns="autotopup", key=a.id, value=c))
    audit(db, u.handle, "business.autotopup", f"{a.id} enabled={b.enabled}")
    db.commit()
    return {**c, "switch": True}


@router.post("/admin/money/auto-topup/run")
def run_now(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    out = AT.run(db)
    audit(db, a.handle, "autotopup.run", f"topups={out.get('topups', 0)} ran={out['ran']}")
    db.commit()
    return out
