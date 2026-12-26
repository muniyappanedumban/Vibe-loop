"""Next phase (owner yes 21 Dec), vibeloop6: the state's own season, every switch OFF (next_phase.IDEAS 43, 45, 50).

  festivalCalendar  (43)  the festivals of the person's state; staff enter each year's dates (nothing guessed), the app themes on the day
  motherTongue      (45)  the state's language offered first (a suggestion only: the person's own language setting always wins)
  examMode          (50)  board-exam weeks per state set by staff: a quiet-feed hint for the app; the person can say "not for me"

Per-person and per-state rollout come from the Feature Center (realtime.feature resolves both); RAJI 1.0 may only suggest.
Staff data lives in KV ns "state_season" (keys "festival_dates", "exam_weeks", "langs"); the person's own off is KV ns "state_season_me".
"""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .kvutil import kv_put
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["state-season"]); NS, ME = "state_season", "state_season_me"
WRITE = perm("config.write")

# The festivals each state is known for (names only; the dates change every year and come from staff).
FESTIVALS: dict[str, list[str]] = {
    "TN": ["Pongal", "Puthandu", "Karthigai Deepam", "Deepavali"], "KL": ["Onam", "Vishu", "Thrissur Pooram"], "KA": ["Ugadi", "Mysuru Dasara", "Deepavali"],
    "AP": ["Ugadi", "Sankranti", "Dasara"], "TS": ["Bathukamma", "Bonalu", "Ugadi"], "MH": ["Ganesh Chaturthi", "Gudi Padwa", "Diwali"],
    "WB": ["Durga Puja", "Poila Baisakh", "Kali Puja"], "GJ": ["Navratri", "Uttarayan", "Diwali"], "PB": ["Baisakhi", "Lohri", "Gurpurab"],
    "OD": ["Rath Yatra", "Raja", "Durga Puja"], "AS": ["Bihu"], "DL": ["Diwali", "Holi", "Eid"], "UP": ["Diwali", "Holi", "Chhath"], "BR": ["Chhath", "Holi", "Diwali"],
    "RJ": ["Teej", "Gangaur", "Diwali"], "GA": ["Carnival", "Shigmo", "Christmas"],
}
# The language most people of the state read (ISO 639-1); staff may change a row ("langs").
LANG: dict[str, str] = {"TN": "ta", "PY": "ta", "KL": "ml", "KA": "kn", "AP": "te", "TS": "te", "MH": "mr", "GA": "kok", "WB": "bn", "TR": "bn", "GJ": "gu", "PB": "pa",
                        "OD": "or", "AS": "as", "DL": "hi", "UP": "hi", "BR": "hi", "RJ": "hi", "MP": "hi", "HR": "hi", "JH": "hi", "CG": "hi", "UK": "hi", "HP": "hi"}


def _on(db: Session, u: M.User | None, key: str) -> bool:
    from . import realtime
    return realtime.feature(db, u, key) is True


def _kv(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return dict(r.value or {}) if r else {}


def _today() -> str:
    return (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).date().isoformat()   # India date


@router.get("/me/season")
def my_season(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person's state has now: festivals with dates staff entered, the state's language, an exam week. Each part only when its switch is on for them."""
    st = (u.state or "").upper(); today = _today(); mine = _kv(db, ME, u.id); out: dict = {"state": st}
    if _on(db, u, "festivalCalendar") and not mine.get("noFestivals"):
        dates = _kv(db, NS, "festival_dates").get(st, {})
        out["festivals"] = sorted(({"name": n, "date": dates[n], "today": dates[n] == today} for n in FESTIVALS.get(st, []) if dates.get(n, "") >= today), key=lambda f: f["date"])[:5]
        from . import festival_looks as FL      # the one catalogue: its confirmed days of this state are listed here too, each name once
        if _on(db, u, FL.KEY):
            v = FL.pack(db); hide = set(mine.get("hide") or ()); have = {FL.find(f["name"], st) for f in out["festivals"]}
            out["festivals"] = sorted([*(f for f in out["festivals"] if FL.find(f["name"], st) not in hide), *({"name": x["name"], "date": x["date"], "today": x["date"] == today} for x in FL.ahead(v, [st], FL.today(), 90, hide) if x["id"] not in have and not x["hidden"] and x["kind"] != "remembrance" and x["date"] >= today)], key=lambda f: f["date"])[:5]
    if _on(db, u, "motherTongue"):
        lang = _kv(db, NS, "langs").get(st) or LANG.get(st)
        if lang: out["language"] = lang
    if _on(db, u, "examMode") and not mine.get("noExam"):
        wk = next((w for w in _kv(db, NS, "exam_weeks").get(st, []) if w.get("from", "") <= today <= w.get("to", "")), None)
        if wk: out["exam"] = {"label": wk.get("label", ""), "until": wk["to"]}
    return out


class Mine(BaseModel):
    noFestivals: bool | None = None; noExam: bool | None = None


@router.put("/me/season")
def put_mine(b: Mine, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = {**_kv(db, ME, u.id), **b.model_dump(exclude_none=True)}; kv_put(db, ME, u.id, v); db.commit(); return v


class Staff(BaseModel):
    festival_dates: dict[str, dict[str, str]] | None = None     # {"TN": {"Pongal": "2027-01-14"}}
    exam_weeks: dict[str, list[dict]] | None = Field(None)       # {"TN": [{"from": "2027-03-01", "to": "2027-03-25", "label": "Class 12 exams"}]}
    langs: dict[str, str] | None = None                          # {"TN": "ta"}


def _date(s: str) -> str:
    try: return dt.date.fromisoformat(s).isoformat()
    except Exception: raise HTTPException(422, f"Not a date: {s}")


@router.get("/admin/season")
def get_staff(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"festivals": FESTIVALS, "defaultLangs": LANG, **{k: _kv(db, NS, k) for k in ("festival_dates", "exam_weeks", "langs")}}


@router.put("/admin/season")
def put_staff(b: Staff, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if b.festival_dates is not None:
        from .config_resolver import invalidate; invalidate(db)      # festival_looks reads these days too, with the settings
        kv_put(db, NS, "festival_dates", {s.upper(): {n: _date(d) for n, d in v.items() if n in FESTIVALS.get(s.upper(), [])} for s, v in b.festival_dates.items()})
    if b.exam_weeks is not None:
        rows = {s.upper(): [{"from": _date(w.get("from", "")), "to": _date(w.get("to", "")), "label": str(w.get("label", ""))[:60]} for w in v] for s, v in b.exam_weeks.items()}
        if any(w["from"] > w["to"] for v in rows.values() for w in v): raise HTTPException(422, "An exam week ends before it starts")
        kv_put(db, NS, "exam_weeks", rows)
    if b.langs is not None: kv_put(db, NS, "langs", {s.upper(): l[:5] for s, l in b.langs.items()})
    audit(db, a.handle, "season.set", ",".join(k for k, v in b.model_dump().items() if v is not None)); db.commit()
    return get_staff(a, db)
