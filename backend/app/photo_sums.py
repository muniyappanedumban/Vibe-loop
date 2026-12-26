"""Maths steps from a photo (features.mathSteps, OFF; owner yes 26 Dec 2026). The working out happens on the phone (mobile/src/engines/mathsRules.ts). Here is only the reading of a problem from a page of a school book,
with the free reader on our own server (read_text.py): no model service, the photo is never stored, and what it says is not logged.
  POST /me/maths/photo (a photo) -> {lines: up to six problems as the phone's page writes them}"""
import re, unicodedata
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .ratelimit import write_limit

KEY, DAY = "mathSteps", "mathsphoto"
MOST_BYTES, LINES, LONG = 12 * 1024 * 1024, 6, 120
router = APIRouter(tags=["maths"])
# What the reader makes of printed signs: some look like letters, some have a second form
SIGNS = str.maketrans({"×": "*", "✕": "*", "✖": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "—": "-", "’": "'", "‘": "'", "{": "(", "[": "(", "}": ")", "]": ")", "²": "^2", "³": "^3", "½": " 1/2", "¼": " 1/4", "¾": " 3/4"})
NUMBERED = re.compile(r"^\s*(?:Q(?:uestion)?\s*)?\(?\s*(?:\d{1,3}|[a-hA-H]|[ivxIVX]{1,4})\s*[.):]\s+(?=\S)")      # "3) ", "(b) ", "iv. " in front of a problem
SUM = re.compile(r"(?:(?<![0-9a-z)\s])-\s?|(?<!\S)-\s?)?[0-9a-z(][0-9a-z\s.+\-*/^=()%]*[0-9a-z)%]", re.I)
WORDS = re.compile(r"[A-Za-z]{2,}"); YEARS = re.compile(r"(?:19|20)\d\d\s*-\s*\d{2,4}"); PART = re.compile(r"\s+(?=\(?[a-h]\)\s+[0-9a-z(\-])", re.I); PERCENT = re.compile(r"\d+(?:\.\d+)?\s*%\s*of\s*\d+(?:\.\d+)?", re.I)

def _parts(line: str) -> list[str]:
    """ "a) ...  b) ..." on one line are two problems. A letter inside a bracket that is still open is no such mark."""
    out, at = [], 0
    for m in PART.finditer(line):
        if (now := line[at:m.start()]).strip() and now.count("(") - now.count(")") in ((0, -1) if NUMBERED.match(now) else (0,)): out.append(now); at = m.end()
    return [*out, line[at:]]


def problems(text: str) -> list[str]:
    """The lines that are a problem in signs. A line of a story ("Ravi has 12 mangoes") is left out: the page would not know what to do with it."""
    out: list[str] = []
    for raw in (x for row in unicodedata.normalize("NFC", text or "").splitlines() for x in _parts(row)):
        line = "".join(str(unicodedata.decimal(c, c)) if not c.isascii() and c.isdecimal() else c for c in raw.translate(SIGNS))      # our own digits, as the reader finds them in a Tamil or Hindi book
        line = NUMBERED.sub("", line, count=1); line = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", " * ", line); line = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", line)
        line = re.sub(r"^\s*(?:solve|find|simplify|evaluate|calculate|factorise|factorize|expand)\b[^0-9a-z(\-]*(?:the\s+value\s+of\b|for\s+[a-z]\s*[:,]?)?\s*", "", line, flags=re.I)
        for m in (PERCENT.finditer(line) if PERCENT.search(line) else SUM.finditer(line)):
            s = " ".join(m.group(0).split()); signs = re.findall(r"[+\-*/^=%]", s)
            if len(s) > LONG or YEARS.fullmatch(s) or not re.search(r"\d", s) or not signs or WORDS.search(s.replace("of", "")) or not re.search(r"[0-9a-z)]\s*[+\-*/^=]\s*[-(]*\s*[0-9a-z]|%", s, re.I): continue
            if s not in out: out.append(s)
            if len(out) >= LINES: return out
    return out


@router.post("/me/maths/photo")
def photo(file: UploadFile, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    N.need(db, u, KEY); most = N.count(db, u, "limits.mathsPhotos", 10, 0, 200)
    if not most: raise HTTPException(404, "Not available")
    data = file.file.read(MOST_BYTES + 1)
    if len(data) > MOST_BYTES: raise HTTPException(413, "This photo is too big")
    if not data: raise HTTPException(400, "This photo is empty")
    N.once_more(db, DAY, u.id, most, "That was enough photos for today. Type the problem instead"); db.commit()      # counted first, and nothing stays locked while the picture is read
    from .read_text import words
    text = words(data)
    if text is None: raise HTTPException(503, "I can't read photos now. Type the problem instead")
    return {"lines": problems(text)}
