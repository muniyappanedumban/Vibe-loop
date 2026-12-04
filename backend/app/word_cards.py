"""R72 slice 4: word cards that turn to another Indian language (features.wordCards, OFF). The words are written by the team in the
admin (content.write), never machine-made. PUT replaces the whole list (audited); two admins saving at once: the last one wins: the owner's decision 6 wants a native speaker to check Indian languages, so the list
stays empty until somebody adds checked words. Each change is audited."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .security import audit, current_user

router = APIRouter()
NS, KEY = "word_cards", "all"


class Card(BaseModel):
    word: str = Field(min_length=1, max_length=40); lang: str = Field(pattern=r"^[a-z]{2,3}$")
    other: str = Field(min_length=1, max_length=40); otherLang: str = Field(pattern=r"^[a-z]{2,3}$")
    note: str = Field(default="", max_length=120); checkedBy: str = Field(min_length=2, max_length=60)   # who checked it, as decision 6 asks


class Cards(BaseModel): items: list[Card] = Field(default_factory=list, max_length=500)


def _all(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, KEY)); return list((r.value or {}).get("items") or []) if r else []


@router.get("/word-cards")
def cards(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "wordCards"): raise HTTPException(404, "Not available")
    return {"items": [{k: v for k, v in c.items() if k != "checkedBy"} for c in _all(db)]}


@router.get("/admin/word-cards")
def admin_cards(_: M.User = Depends(perm("content.read")), db: Session = Depends(get_db)):
    return {"items": _all(db)}


@router.put("/admin/word-cards")
def admin_put(b: Cards, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    kv_put(db, NS, KEY, {"items": [c.model_dump() for c in b.items]}); audit(db, a.handle, "word_cards.save", f"{len(b.items)} cards"); db.commit()
    return {"items": _all(db)}
