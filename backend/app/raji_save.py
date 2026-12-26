"""Two small RAJI helpers (owner "OK all", 16 Dec). Both OFF, and each person may switch them off for themselves.

features.rajiSaveAnswer   save a RAJI answer as a PDF or an Excel file. The words come from the person's own screen, the file goes straight back; nothing is kept here.
features.rajiFormIdeas    questions a lead form could ask, for its kind or its purpose. Fixed lists, so nothing leaves our server and it costs nothing; the owner of the form picks."""
import base64, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit

for _k, _need in {"rajiSaveAnswer": ["rji"], "rajiFormIdeas": ["rji", "leadForms"]}.items():
    BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop4", "normal", _need); _FC.USER_OFF.add(_k)

router = APIRouter(tags=["rji"])
MIME = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def _need(db: Session, u: M.User, switch: str) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if feature(db, u, switch) is not True or not on_for(db, u): raise HTTPException(404, "Not available")


# ---------- an answer as a file ----------
_MARK = re.compile(r"\*\*|__|`")

def _rule(s: str) -> bool:
    """The line under a table's head, or a drawn line: only dashes, bars and colons."""
    return "--" in s and not s.strip("|:- \t")

def cells(line: str) -> list[str] | None:
    """The cells of one table line ("| a | b |"), or None when it is plain words."""
    s = line.strip()
    return [_MARK.sub("", c).strip() for c in s.strip("|").split("|")] if s.startswith("|") and s.count("|") > 2 else None

def parts(text: str) -> list[tuple[str, str]]:
    """The answer as (kind, words), in the look the call summary's PDF already has."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or _rule(s): continue
        if c := cells(s): out.append(("item", " · ".join(x for x in c if x)))
        elif m := re.match(r"#{1,4}\s(.+)", s): out.append(("head", _MARK.sub("", m[1]).strip()))
        elif m := re.match(r"[-*•]\s(.+)", s): out.append(("item", _MARK.sub("", m[1]).strip()))
        else: out.append(("text", _MARK.sub("", s)))
    return out

def sheet(text: str) -> tuple[list[str], list[list[str]]]:
    """A table in the answer keeps its columns; every other line is one row."""
    rows = [cells(s) or [_MARK.sub("", re.sub(r"^(?:#{1,4}|[-*•])\s", "", s.strip())).strip()] for s in text.splitlines() if s.strip() and not _rule(s.strip())]
    return (rows[0], rows[1:]) if rows else ([""], [])

class SaveIn(BaseModel):
    text: str = Field(min_length=1, max_length=20_000); title: str = Field(default="", max_length=120); as_: Literal["pdf", "xlsx"] = Field(alias="as")

@router.post("/rji/answer/file")
def save_answer(b: SaveIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need(db, u, "rajiSaveAnswer")
    if not b.text.strip(): raise HTTPException(400, "There is nothing to save")
    title = b.title.strip() or "RAJI answer"; note = "Made by RAJI on LoopVib. An answer can have mistakes."
    if b.as_ == "pdf":
        from .call_summary import draw_pdf
        raw = draw_pdf(title, [("title", title), *parts(b.text), ("small", note)])
    else:
        from .csv_safe import row
        from .lead_billing import _xlsx
        head, rows = sheet(b.text); raw = _xlsx(row(head), [row(r) for r in rows] + [[note]], "RAJI", numbers=True)
    return {"file": base64.b64encode(raw).decode(), "ext": b.as_, "mime": MIME[b.as_]}


# ---------- many papers, one table (raji_paper.papersTable, OFF) ----------
class TableIn(BaseModel):
    columns: list[str] = Field(min_length=1, max_length=40); rows: list[list[str]] = Field(min_length=1, max_length=200); as_: Literal["xlsx", "csv"] = Field(default="xlsx", alias="as"); checked: bool = False

@router.post("/raji/papers/file")
def papers_file(b: TableIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """The table the person looked through, as a file. A cell that a spreadsheet would run as a formula is made plain text (csv_safe), in the names of the columns too. Nothing is kept."""
    from .csv_safe import row, sheet as csv_sheet
    from .lead_billing import _xlsx
    _need(db, u, "papersTable"); _need(db, u, "rajiPaper")
    if not b.checked: raise HTTPException(409, "Look at every row first, then say that they are right")
    if any(len(r) != len(b.columns) for r in b.rows): raise HTTPException(422, "Every row needs the same columns")
    clean = lambda v: " ".join(v.split())[:300]; head = [clean(c) or f"Column {n}" for n, c in enumerate(b.columns, 1)]; rows = [[clean(v) for v in r] for r in b.rows]  # noqa: E731
    if not any(v for r in rows for v in r): raise HTTPException(422, "The table is empty")
    raw = _xlsx(row(head), [row(r) for r in rows], "Papers", numbers=True) if b.as_ == "xlsx" else ("\ufeff" + csv_sheet([head, *rows])).encode()
    return {"file": base64.b64encode(raw).decode(), "ext": b.as_, "mime": MIME.get(b.as_, "text/csv")}


# ---------- questions for a lead form ----------
def _q(i: str, label: str, *options: str, kind: str = "") -> dict:
    return {"id": i, "label": label, "type": kind or ("choice" if options else "text"), "options": list(options), "required": False}

WHEN = _q("when", "When do you need it?", "Today", "This week", "This month", "Not sure yet")
BUDGET = _q("budget", "What is your budget in rupees?", kind="number")
CALL = _q("call_time", "When is a good time to reach you?", "Morning", "Afternoon", "Evening")
MORE = _q("more", "Anything else we should know?")
IDEAS: dict[str, list[dict]] = {
    "local_service": [_q("service", "Which service do you need?"), WHEN, _q("home_visit", "Should we come to you?", kind="yesno"), BUDGET, CALL, MORE],
    "event_rsvp": [_q("coming", "Will you come?", "Yes", "No", "Maybe"), _q("people", "How many people are coming with you?", kind="number"), _q("food", "Which food do you prefer?", "Vegetarian", "Non-vegetarian", "No preference"), MORE],
    "community_interest": [_q("join_why", "What would you like to do with us?"), _q("free_days", "When are you free?", "Weekdays", "Weekends", "Both"), _q("help", "Would you like to help as a volunteer?", kind="yesno"), MORE],
    "feedback": [_q("rating", "How was it?", "Very good", "Good", "All right", "Not good"), _q("liked", "What did you like?"), _q("better", "What should we do better?"), _q("again", "Would you come back?", kind="yesno")],
    "creator_interest": [_q("topic", "What do you make?", "Videos", "Photos", "Music", "Writing", "Something else"), _q("work_link", "Where can we see your work?"), _q("days", "How many days a month can you give?", kind="number"), MORE],
    "group_registration": [_q("people", "How many people are in your group?", kind="number"), _q("group_name", "What is your group's name?"), _q("day", "Which day suits you?", "Weekday", "Saturday", "Sunday"), MORE],
    "hiring": [_q("role", "Which job do you want?"), _q("years", "How many years have you done this work?", kind="number"), _q("start", "When can you start?", "Now", "In 15 days", "In a month", "Later"), _q("shift", "Which hours suit you?", "Full day", "Half day", "Either")],
    "it_project": [_q("build", "What do you want to build?"), _q("have", "Do you already have something running?", kind="yesno"), WHEN, BUDGET, CALL],
    "freelance": [_q("work", "What work do you need done?"), WHEN, BUDGET, _q("where", "Where should the work be done?", "Online", "At your place", "Either")],
    "client_vendor": [_q("supply", "What do you want to buy or supply?"), _q("quantity", "How many do you need each month?", kind="number"), WHEN, CALL],
    "business_meeting": [_q("about", "What is the meeting about?"), _q("how", "How would you like to meet?", "Phone", "Video call", "In person"), CALL, _q("people", "How many people will join?", kind="number")],
    "app_promotion": [_q("phone_kind", "Which phone do you use?", "Android", "iPhone"), _q("tried", "Have you used our app before?", kind="yesno"), _q("want", "What would you use it for?")],
    "custom": [_q("need", "How can we help you?"), WHEN, BUDGET, CALL, MORE],
}
GUESS = {  # words in the purpose -> the kind it is, asked only when the form is "custom"
    "hiring": r"jobs?|hir\w+|staff|vacanc\w+", "event_rsvp": r"events?|party|wedding|workshop|webinar|rsvp", "feedback": r"feedback|reviews?|survey", "it_project": r"websites?|software|app development",
    "business_meeting": r"meetings?|demo|consultation", "client_vendor": r"wholesale|bulk|suppl\w+|vendors?", "local_service": r"repairs?|services?|cleaning|salon|clinic|tuition|class(?:es)?|plumb\w+|electric\w+",
}

def ideas(template: str, purpose: str) -> tuple[str, list[dict]]:
    if template == "custom": template = next((k for k, w in GUESS.items() if re.search(rf"\b(?:{w})\b", purpose, re.I)), "custom")
    return template, IDEAS[template]

class IdeasIn(BaseModel):
    template: str = Field(default="custom", max_length=40); purpose: str = Field(default="", max_length=300)

@router.post("/rji/lead-forms/ideas")
def form_ideas(b: IdeasIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need(db, u, "rajiFormIdeas")
    from .realtime import feature
    if feature(db, u, "leadForms") is not True or b.template not in IDEAS: raise HTTPException(404, "Not available")
    kind, qs = ideas(b.template, b.purpose)
    return {"kind": kind, "questions": qs}
