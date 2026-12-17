"""RAJI reads a store's paper and a courier's slip (owner 16 Dec 2026; .coord/SHOP_PLAN.md, 17:00 and 12:45). features.shopRaji under `shop`, OFF.

  POST /shop/stores/{id}/papers/read {what, file}  the paper's number, its last day, and what doesn't fit. Nothing is saved: the person looks, corrects and sends it
  POST /shop/stores/{id}/slip/read {url | text}    which number on the slip is which, and which one follows the parcel. The store says yes
Rules only (read_text.py gives the words). It never says a paper is real: "readable, fits the store, has the right form, hasn't ended" is all that is known here.
check(what, text, store name, pin) is the same for the admin's desk."""
import re
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, shop_base as B
from .db import get_db
from .gst import valid_gstin
from .ratelimit import write_limit

router = APIRouter(tags=["shop-reading"]); IST = timezone(timedelta(hours=5, minutes=30))
KEYS = {"fssai": "FSSAI", "gst": "GST", "gstin": "GST", "pan": "PAN", "drug_licence": "Drug licence"}      # the vault's and the rules' names -> the names here
FORM = {"FSSAI": r"(?<!\d)[12]\d{13}(?!\d)", "GST": r"(?<![A-Z0-9])\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z](?![A-Z0-9])", "PAN": r"(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])"}
MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
END = r"valid\s*(?:up\s*to|upto|till|until|to)|expir\w*|date of expiry|validity"

def good(what: str, n: str) -> bool:
    """Has the number the form that kind of paper has? Says nothing about whether it is real."""
    what = KEYS.get(what.lower(), what); n = n.strip().upper().replace(" ", "")
    if what == "GST": return valid_gstin(n)
    return bool(re.fullmatch(FORM[what], n)) if what in FORM else 3 <= len(n) <= 40

def _numbers(what: str, text: str) -> list[str]:
    if what not in FORM: return []
    t = text.upper(); t = re.sub(r"(?<=\d) (?=\d)", "", t) if what == "FSSAI" else t
    return [n for n in dict.fromkeys(re.findall(FORM[what], t)) if good(what, n)]

def _days(text: str) -> list[date]:
    out = []
    for m in re.finditer(r"(?<!\d)(\d{1,2})[-/. ](\d{1,2}|[A-Za-z]{3,9})[-/., ]+(\d{4})(?!\d)", text):
        mo = int(m[2]) if m[2].isdigit() else MONTHS.get(m[2][:3].lower(), 0)
        try: out.append(date(int(m[3]), mo, int(m[1])))
        except ValueError: pass
    return out

def ends(text: str) -> date | None:
    """The day after "valid up to"; only then is a date the last day."""
    for m in re.finditer(END, text, re.I):
        if d := _days(text[m.end():m.end() + 60]): return max(d)
    return None

def _plain(t: str) -> set[str]: return {w for w in re.findall(r"\w{3,}", t.lower()) if w not in ("the", "and", "shop", "store", "stores", "foods", "food", "pvt", "ltd")}

def check(what: str, text: str, names: list[str], pin: str, today: date | None = None) -> dict:
    """{readable, number, ends, fits: {name, pin, form, time}}; None = not found on the paper. names: the store's and its owner's: one of them has to be there."""
    what = KEYS.get(what.lower(), what); today = today or datetime.now(IST).date(); ns = _numbers(what, text); e = ends(text); have = _plain(text); pins = set(re.findall(r"(?<!\d)[1-9]\d{5}(?!\d)", re.sub(r"(?<=\d{3}) (?=\d{3}(?!\d))", "", text)))
    fit = [len(w & have) / len(w) for n in names if (w := _plain(n))]
    return {"readable": len(re.findall(r"\w", text)) >= 30, "number": ns[0] if len(ns) == 1 else None, "numbers": ns[:5], "ends": e.isoformat() if e else None,
            "fits": {"name": max(fit) >= 0.6 if fit else None, "pin": pin in pins if pins and pin else None, "form": True if len(ns) == 1 else None, "time": e >= today if e else None}}

def says(what: str, r: dict) -> list[str]:
    """What the person should look at, in plain words."""
    what = KEYS.get(what.lower(), what)
    if not r["readable"]: return ["The photo isn't clear enough. Lay the paper flat, in good light, and take it again."]
    f, out = r["fits"], []
    if what in FORM and not r["number"]: out.append(f"More than one {what} number is on it. Choose yours." if r["numbers"] else f"I can't find the {what} number. Please type it.")
    if f["name"] is False: out.append("I don't see your name or your store's name on it.")
    if f["pin"] is False: out.append("It has another PIN code than your store.")
    if f["time"] is False: out.append("This paper has ended. Send the new one.")
    elif not r["ends"] and what in ("FSSAI", "Drug licence"): out.append("I can't find its last day. Please type it.")
    return out

def _text(db: Session, u: M.User, url: str) -> str:
    from . import magic_edit as ME, read_text, render
    if ME._own(db, u, url).kind != "image": raise HTTPException(400, "Choose a photo")
    path = render.path_of(url)
    if not path: raise HTTPException(404, "This photo isn't here any more")
    try: t = read_text.words(path)
    finally: render.release(path)
    if t is None: raise HTTPException(503, "I can't read photos just now. Please type it yourself")
    return t

def _locked(db: Session, u: M.User, name: str) -> str:
    """A picture in the locked papers folder (trust.py): opened in memory for this reading only, and only by the one who added it."""
    from . import read_text, trust as TR
    r = db.get(M.KV, ("trust_blob", name))
    if not r or r.value.get("uid") != u.id: raise HTTPException(404, "File not found")
    if not str(r.value.get("mime", "")).startswith("image/"): raise HTTPException(503, "I can only read photos. Please type it yourself")
    try:
        with open(TR._blob_path(r.key), "rb") as f: data = TR.C.fernet().decrypt(f.read())
    except FileNotFoundError: raise HTTPException(404, "File not found") from None
    t = read_text.words(data)
    if t is None: raise HTTPException(503, "I can't read photos just now. Please type it yourself")
    return t

def text_of(doc) -> str | None:
    """The words on a paper that is in the vault (trust_models.TrustDoc), read by this server from its own locked file: never words a phone sent. None = can't be read here, so a person looks."""
    from . import read_text, trust as TR
    out = []
    for f in doc.files_enc or []:
        if not str(f.get("mime", "")).startswith("image/"): continue
        try:
            with open(TR._blob_path(f["blob"]), "rb") as fh: data = TR.C.fernet().decrypt(fh.read())
        except FileNotFoundError: continue
        if t := read_text.words(data): out.append(t)
    return "\n".join(out) or None

class PaperIn(BaseModel): what: str = Field(min_length=2, max_length=40); file: str = Field(pattern=r"^[a-f0-9]{32}$")
@router.post("/shop/stores/{sid}/papers/read")
def read_paper(sid: str, b: PaperIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "owner"); B.need(db, u, "shopRaji", s); r = check(b.what, _locked(db, u, b.file), [s.name, u.name], s.pin); return {**r, "says": says(b.what, r)}

# One list of number forms. `follows`: with this number the parcel can be found; the others are only proof that it was paid. Admin's own forms come first (KV shop/slipForms {items}).
FORMS = [{"name": "India Post article number", "form": r"[A-Z]{2}\d{9}IN", "follows": True}]
NEAR = (("receipt", r"RECEIPT|RCPT|BILL|INVOICE|INV"), ("transaction", r"TRANSACTION|TXN|TRN|UTR|URN|UPI|REF"), ("courier number", r"AWB|WAYBILL|CONSIGNMENT|TRACKING|DOCKET|C/?N(?:OTE)?|POD|SHIPMENT|ARTICLE"), ("", r"PH|PHONE|MOB|MOBILE|TEL|CELL|GSTIN|GST|CUSTOMER\s*ID|PIN|₹|RS"))

def forms(db: Session) -> list[dict]:
    r = db.get(M.KV, ("shop", "slipForms")); own = []
    for f in (r.value or {}).get("items", []) if r else []:
        try: re.compile(f["form"]); own.append({"name": str(f["name"])[:60], "form": f["form"], "follows": f.get("follows") is not False})
        except (re.error, KeyError, TypeError): pass
    return own + FORMS

def slips(text: str, own: list[dict] = FORMS) -> list[dict]:
    """[{number, kind, follows}] from a slip, a barcode or a pasted message. The word before a number says what it is; a phone number, a sum or a GST number is left out. follows None = nobody can say from the paper."""
    t = re.sub(r"(?<=[A-Z]{2}) (?=\d{9} ?IN\b)|(?<=\d{9}) (?=IN\b)", "", text.upper())[:20_000]; out: dict[str, dict] = {}
    for f in own:
        for m in re.finditer(rf"(?<![A-Z0-9])(?:{f['form']})(?![A-Z0-9])", t): out.setdefault(m[0], {"number": m[0], "kind": f["name"], "follows": f["follows"]})
    for m in re.finditer(r"(?<![A-Z0-9.,])[A-Z]{0,4}\d[A-Z0-9]{6,21}(?![A-Z0-9])", t):
        n = m[0]; near = t[max(0, m.start() - 30):m.start()].rsplit("\n", 2)[-2 if t[:m.start()].endswith("\n") else -1][-30:]
        if n in out or sum(c.isdigit() for c in n) < 7 or valid_gstin(n): continue
        hits = [(x.end(), k) for k, w in NEAR for x in re.finditer(rf"(?<![A-Z])(?:{w})(?![A-Z])", near)]; kind = max(hits)[1] if hits else None
        if kind == "": continue
        out[n] = {"number": n, "kind": kind or "number", "follows": True if kind == "courier number" else False if kind else None}
    return sorted(out.values(), key=lambda x: {True: 0, None: 1, False: 2}[x["follows"]])[:8]

def slip_says(ns: list[dict]) -> str:
    yes = [x for x in ns if x["follows"]]; may = [x for x in ns if x["follows"] is None]; proof = [x for x in ns if x["follows"] is False]
    if len(yes) == 1: return f"{yes[0]['number']} follows the parcel ({yes[0]['kind']}). Is that right?"
    if yes or may: return "Which number follows the parcel? It stands next to the barcode." if len(yes or may) > 1 else f"Is {may[0]['number']} the parcel's number?"
    return f"I only see a {proof[0]['kind']} number. It is kept as proof, but it can't follow the parcel. Please type the number next to the barcode." if proof else "I can't find a number on it. Please type it."

class SlipIn(BaseModel): url: str | None = Field(None, max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$"); text: str | None = Field(None, max_length=4000)
@router.post("/shop/stores/{sid}/slip/read")
def read_slip(sid: str, b: SlipIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """A photo of the slip, or words: a barcode or QR the phone read, or a pasted message."""
    s = B.store_of(db, u, sid, "orders"); B.need(db, u, "shopRaji", s)
    if not (b.url or (b.text or "").strip()): raise HTTPException(422, "Add a photo or a number")
    ns = slips(b.text if (b.text or "").strip() else _text(db, u, b.url), forms(db)); return {"numbers": ns, "say": slip_says(ns)}
