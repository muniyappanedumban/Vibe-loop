"""Who is known to be an adult. Not "isn't marked as a teen": an account without a date of birth is not known to be anything, and a gate that needs an adult
(money, business, leads, live, seats) stays shut until the date is added. Nothing a person already has is taken away: reading, export, cancelling and refunds ask nothing here."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter()
ADD = "Add your date of birth first (Edit profile). It can be set once."
ADULT = 18


def birth_of(u: M.User | None) -> str | None:
    b = (u.profile or {}).get("birthDate") if u else None
    from .routes_trust import age_of
    return b if isinstance(b, str) and age_of(b) is not None else None

def is_known_adult(u: M.User | None) -> bool:
    from .routes_trust import age_of
    b = birth_of(u)
    return bool(b) and age_of(b) >= ADULT and not (u.profile or {}).get("teen")

def is_minor(u: M.User | None) -> bool:
    """Marked as a teen, or young by the date of birth, whichever says so."""
    from .routes_trust import age_of
    return bool(u) and (bool((u.profile or {}).get("teen")) or ((b := birth_of(u)) is not None and age_of(b) < ADULT))

TEEN = "This protects people under 18 and can't be switched off."
def keep_teen_safe(db: Session, u: M.User, profile: dict) -> None:
    """A save that would make an under-18's account wider is refused, whatever screen it comes from. Admin: "Under-18s start private"."""
    from .user_app import setting
    if not is_minor(u) or not setting(db, "safety.teenDefaults"): return
    if profile.get("social_private") is False or profile.get("hidden") is False or profile.get("who_can_message") == "everyone": raise HTTPException(403, TEEN)

def need_adult(u: M.User, words: str, whose: str = "you") -> None:
    """words: why a person under 18 can't. Somebody else's age is never said: only that the account can't be used here."""
    if is_known_adult(u): return
    if whose != "you": raise HTTPException(403, f"{words} (this account has no confirmed age of 18 or more)")
    raise HTTPException(403, words if (u.profile or {}).get("teen") or birth_of(u) else f"{words}. {ADD}")


def may_meet(db: Session, a: M.User | None, b: M.User | None) -> bool:
    """Whether a feature may bring these two together or carry words between them. An under-18 and somebody who isn't one: only as friends."""
    from .v2common import are_friends
    return bool(a and b) and (is_minor(a) == is_minor(b) or are_friends(db, a.id, b.id))


class BirthIn(BaseModel): birthDate: str = Field(min_length=10, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$")

@router.get("/me/birth-date")
def get_birth(u: M.User = Depends(current_user)):
    return {"birthDate": birth_of(u), "canSet": birth_of(u) is None and not (u.profile or {}).get("teen"), "knownAdult": is_known_adult(u)}

@router.put("/me/birth-date")
def set_birth(b: BirthIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Once. A date that is there stays: otherwise a teen would be an adult by typing another one. Support corrects a real mistake."""
    from .private_account import fresh
    from .routes_trust import age_of, apply_age
    from .user_app import setting
    fresh(db, u)
    if birth_of(u) or (u.profile or {}).get("teen"): raise HTTPException(409, "Your date of birth is set already. If it is wrong, write to us in Speak Up.")
    age = age_of(b.birthDate)
    if age is None: raise HTTPException(400, "Enter a real date of birth (YYYY-MM-DD)")
    if age < (mn := setting(db, "safety.minAge")): raise HTTPException(403, f"VibeLoop is for people aged {mn} or more. Nothing was saved. If you typed the wrong date, enter it again.")
    apply_age(db, u, b.birthDate, age)
    audit(db, u.handle, "me.birth_date", "set"); db.commit()
    return get_birth(u)
