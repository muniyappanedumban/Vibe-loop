"""R123 Trust & Seals: server (design .coord/R123_DESIGN_vibeloop8.md, readers vibeloop5 + vibeloop2). Everything OFF (features.trust).

The person (known adults only, DPDP: no child's data without guardian consent):
  POST /me/trust/files                      one file (jpeg/png/pdf, ≤10 MB): EXIF/metadata stripped, encrypted BEFORE the first write
                                            to disk, kept as an unattached blob (deleted after a day if never used) → {fileId}
  GET  /me/trust/docs · POST /me/trust/docs {kind, number?|last4?, fields, files} · DELETE /me/trust/docs/{id}
                                            Aadhaar: last4 only (no number field is read for it, ever)
  GET  /trust/needs?purpose=&side=          needed / optional / off per item, and whether the vault already has it
  POST /me/trust/checks {kind, slab?, scope, docs, consent: true, noticeVersion, orderId?}
  POST /me/trust/checks/{id}/withdraw · GET /me/trust/checks
  GET  /me/trust/seals · PUT /me/trust/seals/{type} {showGlow, showHush}
  GET  /trust/seals/catalogue               (public, ip_limit "trust_catalogue")
Staff (perm "trust_docs": NOT in any default role; the owner grants it per named person; nobody acts on their own):
  GET  /admin/trust/queue?kind=&after=&limit  · GET /admin/trust/docs?user=&status=   (masked rows; "alsoOn" for PAN/GSTIN)
  POST /admin/trust/docs/{id}/file/{n} {reason}   step-up; audited; nosniff + attachment + no-store; alarm past viewAlarmPerDay
  POST /admin/trust/docs/{id}/decide {action: accept|refuse|reupload, reason, due?, seen}
  POST /admin/trust/checks/{id}/decide {action: approve|refuse|unable, reason, seen}  · POST /admin/trust/checks/{id}/reverify
  POST /admin/trust/seals/{uid}/{type}/revoke {reason}
  GET/PUT /admin/trust/rules                (validated; retention changes need a second person via makerchecker "policy")
Rules: require(db, u, purpose, item) is the ONLY reader of BASE["trust"]["rules"]. just_me can never need anything; a priced item
can never be needed. Display: seals_for(db, ids, side) once per page; user_json never queries."""
import hashlib, hmac, os, re, secrets, struct, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, update
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, paper_log as PL
from . import crypto_store as C
from .security import current_user, audit
from .perms import perm
from .ratelimit import write_limit, ip_limit
from .trust_models import TrustDoc, TrustConsent, TrustCheck, TrustSeal, TrustSealOrder, DOC_KINDS, CHECK_KINDS, SEAL_TYPES, NEVER_NEEDED

router = APIRouter()
DAY = 86_400_000
STAFF = perm("trust_docs")
PURPOSES = ("just_me", "content_maker", "business", "professional", "ads_manager")
LEVELS = ("needed", "optional", "off")
MIMES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png", b"%PDF-": "application/pdf"}
MAX_FILE = 10 * 1024 * 1024
BADGE_OF = {"maker": "creator", "trusted_business": "business", "pro": "professional", "seva": "organisation"}   # badges.py fallback (vibeloop2 Q1)
BLOB_DIR = os.environ.get("TRUST_BLOB_DIR",   # PROD: set outside the code tree (deploy env, vibeloop1)
                          os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trust_blobs"))

# R132 screen 16 (owner-approved prototype): a check only when someone STARTS an activity. {id: (name, what counts)}: every group is needed, any one
# item of a group will do. GST and Udyam are never in here (optional everywhere). None = not allowed at all, whatever an admin sets (R127).
_BIZ, _ID = ("business_reg", "trusted_business"), ("passport", "driving_licence", "voter_id", "aadhaar", "pan")
ACTIVITIES: dict[str, tuple[str, tuple | None]] = {
    "creator_payouts": ("Creator payouts", (("pan",), ("bank",))), "seller": ("Seller / marketplace", (("pan",),)),
    "job_poster": ("Job poster / employer", (("pan", *_BIZ),)), "profession": ("Doctor / lawyer / CA", (("professional_licence", "pro"),)),
    "public_figure": ("Public figure", (("public_proof",),)), "event_organiser": ("Event organiser", ((*_BIZ, *_ID),)),
    "charity": ("Charity", (("charity_reg", "seva"),)), "political_ads": ("Political advertiser", (("mcmc_certificate",),)),
    "regulated_ads": ("Regulated ads (finance, health)", (("regulator_licence", "regulated_ad"),)), "adult_content": ("18+ content", None),
    "commercial_hoods": ("Commercial Hoods", (("pan", *_BIZ),)), "paid_communities": ("Paid communities", (("pan",), ("bank",)))}

DEFAULT = {
    "consentKeepDays": 1095, "docFileKeepDays": 30, "sealGraceDays": 0, "viewAlarmPerDay": 50, "notice": "v1",
    "notices": {"v1": "LoopVib uses the documents you choose only for this check. Staff open them only with a recorded reason. "
                      "Pictures are deleted 30 days after the decision; you can withdraw before the decision."},
    "rules": {p: {} for p in PURPOSES}, "checkPapers": {},      # checkPapers: {check: {paper: needed | optional}}; a paper given for a check is needed unless it says optional
    "seals": {t: {"enabled": t == "teacher", "glow": True, "hush": True, "ads": False} for t in SEAL_TYPES},      # teacher: its own switch teacherCheck decides
    "lengths": {"1": True, "3": True, "6": True, "12": True},
    # R129: certificates per profession — {id: {label, enabled, items: {doc or check kind: needed|optional|off}}}; shown only to that profession
    "professions": {},
    "activities": {a: {"glow": "off", "hush": "off"} for a in ACTIVITIES},
}
RANGES = {"consentKeepDays": (365, 2555), "docFileKeepDays": (1, 90), "sealGraceDays": (0, 30), "viewAlarmPerDay": (1, 1000)}
RETENTION = ("consentKeepDays", "docFileKeepDays")


# ---------------------------------------------------------------- settings, switches, the one gate
def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("trust", "cfg")); v = r.value if r and isinstance(r.value, dict) else {}
    return {**DEFAULT, **v, "rules": {**DEFAULT["rules"], **(v.get("rules") or {})}, "seals": {**DEFAULT["seals"], **(v.get("seals") or {})},
            "activities": {**DEFAULT["activities"], **(v.get("activities") or {})}}

def _has(db: Session, u: M.User) -> set[str]:
    """Documents accepted and still valid, checks approved; the payout identity check (finance verified it) counts as PAN and bank."""
    from .payouts import CreatorKyc
    now = M.now_ms()
    out = set(db.scalars(select(TrustDoc.kind).where(TrustDoc.user_id == u.id, TrustDoc.status == "accepted", (TrustDoc.valid_until.is_(None)) | (TrustDoc.valid_until > now))))
    out |= set(db.scalars(select(TrustCheck.kind).where(TrustCheck.user_id == u.id, TrustCheck.status == "approved")))
    k = db.get(CreatorKyc, u.id)
    return out | ({"pan", "bank"} if k and k.status == "verified" else set())

def start_activity(db: Session, u: M.User, activity: str) -> None:
    """A route calls this where an activity starts. Nothing happens unless Trust & Seals is ON and the admin set this activity to Needed, for Glow or
    for Hush: both apps start it through the same route, so one side's rule can't be avoided by asking from the other (and neither setting does nothing)."""
    from .realtime import feature
    name, groups = ACTIVITIES[activity]
    if groups is None: raise HTTPException(403, f"{name} isn't allowed on LoopVib")
    if not feature(db, u, "trust") or "needed" not in (cfg(db)["activities"].get(activity) or {}).values(): return
    have = _has(db, u); missing = [list(g) for g in groups if not have & set(g)]
    if missing: raise HTTPException(403, {"code": "trust_needed", "activity": activity, "missing": missing, "message": f"{name}: a check is needed first (Trust & Seals)"})

def validate_activities(v) -> dict:
    if not isinstance(v, dict) or set(v) - set(ACTIVITIES): raise HTTPException(400, f"Activities: {', '.join(ACTIVITIES)}")
    for a, sides in v.items():
        if not isinstance(sides, dict) or set(sides) - {"glow", "hush"} or any(x not in LEVELS for x in sides.values()): raise HTTPException(400, "Use needed / optional / off for glow and hush")
        if ACTIVITIES[a][1] is None and any(x != "off" for x in sides.values()): raise HTTPException(400, "18+ content isn't allowed anywhere: it can't be switched on")
    return v

def _on(db: Session, u: M.User | None, key: str = "trust") -> None:
    from .realtime import feature
    part = {"trust": lambda: True, "trustVault": lambda: feature(db, u, "trustVault"), "realmark": lambda: feature(db, u, "realmark")}[key]   # literal names (test_switches_closed)
    if not feature(db, u, "trust") or not part(): raise HTTPException(404, "Trust & Seals is turned off")

def _adult(u: M.User) -> None:
    from .adult import need_adult
    need_adult(u, "Trust & Seals is for people aged 18 or more")      # without a date of birth it says where to add one

def priced(db: Session, item: str) -> bool:
    """Has a live price-book row: such an item may never be Needed (a paid plan is never mandatory)."""
    from .price_book import PriceItem, ensure
    ensure(db)
    return bool(db.scalar(select(PriceItem.code).where(PriceItem.code.like(f"trust.%{item}%"), PriceItem.active == True).limit(1)))  # noqa: E712

def validate_rules(db: Session, rules: dict) -> dict:
    if not isinstance(rules, dict) or set(rules) - set(PURPOSES): raise HTTPException(400, f"Purposes: {', '.join(PURPOSES)}")
    known = set(DOC_KINDS) | set(CHECK_KINDS) | {f"plan.{p}" for p in ("spark", "flame", "blaze", "nova")}
    for p, items in rules.items():
        if not isinstance(items, dict): raise HTTPException(400, "Each purpose holds {item: {glow, hush}}")
        for item, sides in items.items():
            if item not in known: raise HTTPException(400, f"Unknown item: {item}")
            if not isinstance(sides, dict) or set(sides) - {"glow", "hush"} or any(v not in LEVELS for v in sides.values()): raise HTTPException(400, "Use needed / optional / off for glow and hush")
            if "needed" in sides.values():
                if p == "just_me": raise HTTPException(400, "Just me never needs anything")
                if item in NEVER_NEEDED: raise HTTPException(400, "GST and Udyam are optional only (never Needed)")
                if item.startswith("plan.") or priced(db, item): raise HTTPException(400, "A paid plan or paid check can never be Needed")
    return rules

def level(db: Session, u: M.User | None, purpose: str, item: str, side: str = "glow") -> str:
    """The ONLY reader of the rules (guard test)."""
    if purpose == "just_me": return "off" if (cfg(db)["rules"].get("just_me", {}).get(item, {}).get(side, "off")) == "off" else "optional"
    return (cfg(db)["rules"].get(purpose, {}).get(item, {}) or {}).get(side, "off")

def require(db: Session, u: M.User, purpose: str, item: str, side: str = "glow") -> None:
    """Routes call this before something that may need a check. Nothing happens unless trust is ON and the rule says needed."""
    from .realtime import feature
    if not feature(db, u, "trust") or level(db, u, purpose, item, side) != "needed": return
    if item in DOC_KINDS:
        ok = db.scalar(select(TrustDoc.id).where(TrustDoc.user_id == u.id, TrustDoc.kind == item, TrustDoc.status == "accepted").limit(1))
    else:
        ok = db.scalar(select(TrustCheck.id).where(TrustCheck.user_id == u.id, TrustCheck.kind == item, TrustCheck.status == "approved").limit(1))
    if not ok: raise HTTPException(403, {"code": "trust_needed", "purpose": purpose, "item": item, "message": "This needs a check first (Trust & Seals)"})


# ---------------------------------------------------------------- files: strip, encrypt, store
ACTIVE = re.compile(rb"/JavaScript|/Launch\b|/EmbeddedFile|/RichMedia")      # what a paper never needs. Not a virus scanner: LoopVib has none
def _sniff(head: bytes) -> str | None:
    return next((m for sig, m in MIMES.items() if head.startswith(sig)), None)

def strip_meta(data: bytes, mime: str) -> bytes:
    """JPEG: drop APP1..APP15 (EXIF/XMP, GPS) and COM segments. PNG: keep only the chunks needed to draw (no eXIf/tEXt/iTXt/zTXt/tIME)."""
    if mime == "image/jpeg":
        out, i = bytearray(data[:2]), 2
        while i + 4 <= len(data) and data[i] == 0xFF:
            m = data[i + 1]
            if m == 0xDA: out += data[i:]; return bytes(out)               # start of scan: the rest is image data
            n = struct.unpack(">H", data[i + 2:i + 4])[0]
            if not (0xE1 <= m <= 0xEF or m == 0xFE): out += data[i:i + 2 + n]
            i += 2 + n
        raise HTTPException(400, "That picture couldn't be read")
    if mime == "image/png":
        keep = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT", b"pHYs"}
        out, i = bytearray(data[:8]), 8
        while i + 8 <= len(data):
            n, t = struct.unpack(">I", data[i:i + 4])[0], data[i + 4:i + 8]
            if t in keep: out += data[i:i + 12 + n]
            i += 12 + n
        return bytes(out)
    return data   # PDF: kept as sent (no picture metadata reader); staff see it as an attachment only

def _blob_path(name: str) -> str:
    if not re.fullmatch(r"[a-f0-9]{32}", name): raise HTTPException(404, "Not found")
    root = os.path.normpath(BLOB_DIR); path = os.path.normpath(os.path.join(root, name))
    if not path.startswith(root + os.sep): raise HTTPException(404, "Not found")      # the name is checked above; the path never leaves the folder either
    return path

def _rm(name: str) -> None:
    """Deletes one stored picture, here and in the bucket (trust_store). A missing FOLDER is an error (this process can't see the volume): never reported as deleted."""
    from . import trust_store
    if not os.path.isdir(BLOB_DIR): raise RuntimeError("The ID picture folder isn't there: nothing was deleted")
    trust_store.delete(name)      # first: a bucket that refuses leaves the disk copy too, and the sweep comes again
    try: os.remove(_blob_path(name))
    except FileNotFoundError: pass

def _read_blob(name: str) -> bytes:
    """The sealed bytes: this disk, else the bucket (another server took the upload). FileNotFoundError when nowhere."""
    from . import trust_store
    try:
        with open(_blob_path(name), "rb") as fh: return fh.read()
    except FileNotFoundError:
        if (b := trust_store.get(name)) is not None: return b
        raise

@router.post("/me/trust/files")
def upload(file: UploadFile = File(...), u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    _on(db, u, "trustVault"); _adult(u)
    data = file.file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE: raise HTTPException(413, "At most 10 MB per file")
    mime = _sniff(data[:8])
    if not mime: raise HTTPException(400, "Only JPEG, PNG or PDF")
    if mime == "application/pdf" and ACTIVE.search(data): raise HTTPException(400, "This PDF has a program or another file inside. Save it again as a plain PDF, or send a photo")
    from .config import PII_INDEX_KEY
    clean = strip_meta(data, mime); fp = hmac.new(PII_INDEX_KEY.encode(), b"vl-file:" + clean, hashlib.sha256).hexdigest()[:32]      # the same file on two accounts (paper_log); the file can't be read out of it
    sealed = C.fernet().encrypt(clean); del data, clean       # encrypted in memory: the clear bytes never touch the disk
    os.makedirs(BLOB_DIR, mode=0o700, exist_ok=True)
    name = secrets.token_hex(16)
    fd = os.open(_blob_path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f: f.write(sealed)
    from . import trust_store
    try: trust_store.put(name, sealed)      # every server can open it; the disk copy stays while MEDIA_KEEP_LOCAL=1
    except Exception as e:
        os.remove(_blob_path(name)); raise HTTPException(503, "The file couldn't be stored right now. Try again in a moment.") from e      # never half: a file only one server can see is no file
    db.merge(M.KV(ns="trust_blob", key=name, value={"uid": u.id, "mime": mime, "fp": fp, "at": M.now_ms()})); db.commit()
    return {"fileId": name}


# ---------------------------------------------------------------- the vault
def _bidx(kind: str, number: str) -> str | None:
    if kind not in ("pan", "gstin"): return None   # never for Aadhaar (vibeloop5 LOW-3)
    from .config import PII_INDEX_KEY      # the same key as pii.bidx, with a prefix of its own: the two can't be matched. Never changed once rows exist
    return hmac.new(PII_INDEX_KEY.encode(), f"vl-trust:{kind}:{number.upper()}".encode(), hashlib.sha256).hexdigest()

def doc_json(d: TrustDoc) -> dict:
    return {"id": d.id, "kind": d.kind, "last4": d.last4, "status": d.status, "reason": d.reason or None, "reuploadDue": d.reupload_due,
            "validUntil": d.valid_until, "files": len(d.files_enc or []), "at": d.at, "tries": d.tries, "second": bool(d.second_why)}

class DocIn(BaseModel):
    kind: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,23}$")      # DOC_KINDS, or a paper the admin made (shop_paper_rules.known)
    payFee: bool = False      # "yes, take the amount for checking again from my shop wallet"
    number: str | None = Field(default=None, max_length=40)
    last4: str | None = Field(default=None, pattern=r"^\d{4}$")
    fields: dict[str, str] = Field(default_factory=dict)
    files: list[str] = Field(default_factory=list, max_length=4)      # more than two: the four sides of a vehicle only
    validUntil: int | None = Field(default=None, ge=0)
    replaces: str | None = Field(default=None, max_length=40)      # my older paper of this kind: it goes only when the new one is taken

FIELDS = {"pan": {"name"}, "gstin": {"legalName"}, "udyam": {"legalName"}, "bank": {"name", "ifsc"}, "passport": {"name", "dob"}, "driving_licence": {"name", "dob"},
          "voter_id": {"name"}, "aadhaar": {"name", "yob"}, "business_reg": {"legalName"}, "professional_licence": {"name", "council"},
          "charity_reg": {"legalName"}, "selfie": set(),
          "public_proof": {"name"}, "shop_proof": {"legalName"}, "mcmc_certificate": {"legalName"}, "regulator_licence": {"legalName", "council"},
          "fssai": {"legalName", "address"},
          "vehicle_papers": {"name"}, "vehicle_insurance": {"name"}, "vehicle_photos": set(), "teaching_paper": {"name", "school"}}      # the shop: who sells food
NUMBER = {"pan": r"[A-Z]{5}\d{4}[A-Z]", "udyam": r"UDYAM-[A-Z]{2}-\d{2}-\d{7}", "gstin": r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", "bank": r"\d{9,18}", "passport": r"[A-Z][0-9]{7}",
          "driving_licence": r"[A-Z0-9-]{8,20}", "voter_id": r"[A-Z]{3}\d{7}", "business_reg": r"[A-Z0-9-]{5,30}", "professional_licence": r"[A-Z0-9/-]{3,30}",
          "charity_reg": r"[A-Z0-9/-]{3,30}",
          "mcmc_certificate": r"[A-Z0-9/-]{3,40}", "regulator_licence": r"[A-Z0-9/-]{3,40}", "fssai": r"[12]\d{13}",
          "vehicle_papers": r"[A-Z0-9-]{6,15}", "vehicle_insurance": r"[A-Z0-9/-]{5,40}"}

def _purge_at(db: Session, frm: int) -> int: return frm + int(cfg(db)["docFileKeepDays"]) * DAY

@router.get("/me/trust/docs")
def my_docs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "trustVault"); _adult(u)
    return [doc_json(d) for d in db.scalars(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.status != "withdrawn").order_by(TrustDoc.at.desc()).limit(50))]

@router.post("/me/trust/docs")
def add_doc(b: DocIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    _on(db, u, "trustVault"); _adult(u)
    if len(b.files) > 2 and b.kind != "vehicle_photos": raise HTTPException(422, "Two files at most")
    if b.kind == "vehicle_photos" and len(set(b.files)) != 4: raise HTTPException(400, "Add four photos: front, back, left and right")
    if b.kind == "vehicle_insurance" and (b.validUntil or 0) <= M.now_ms(): raise HTTPException(400, "Add the day the insurance ends; it must still run")
    own = b.kind.startswith("own-")
    if b.kind not in DOC_KINDS:
        from .shop_paper_rules import known
        if not own or not known(db, b.kind): raise HTTPException(422, "Unknown kind of paper")
    db.get(M.User, u.id, with_for_update=True, populate_existing=True)   # one live document per kind (SQLite has no partial unique)
    last = db.scalar(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.kind == b.kind, TrustDoc.status.not_in(("withdrawn", "refused", "old"))).with_for_update())
    renew = last is not None and last.status == "accepted" and (own or b.kind in RENEWED)
    if last is not None and not renew and last.id != b.replaces and last.status not in ("reupload", "expired"):
        raise HTTPException(409, "You already have this document; withdraw it first to add a new one")
    gone = db.scalar(select(TrustDoc).where(TrustDoc.user_id == u.id, TrustDoc.kind == b.kind, TrustDoc.status == "refused").order_by(TrustDoc.at.desc()).limit(1)) if last is None else None
    tries = last.tries if last is not None and last.status == "reupload" else gone.tries if gone else 0
    if b.kind == "aadhaar":
        if b.number: raise HTTPException(422, "For Aadhaar only the last 4 digits are kept: send last4, never the number")
        if not b.last4: raise HTTPException(400, "The last 4 digits of the Aadhaar number")
        number, last4 = None, b.last4
    elif b.kind in ("selfie", "public_proof", "shop_proof", "vehicle_photos", "teaching_paper"):
        if b.kind == "shop_proof" and len(set(b.files)) != 2: raise HTTPException(400, "Add two pictures: the shop, and a bill or bank statement")
        if b.kind == "teaching_paper" and not b.files: raise HTTPException(400, "Add a photo or PDF of the paper")
        number, last4 = None, None
    else:
        number = re.sub(r"\s", "", (b.number or "")).upper()
        if own and not number and not b.files: raise HTTPException(400, "Add a photo or the number")
        if number and not re.fullmatch(NUMBER.get(b.kind, r"[A-Z0-9/.-]{3,40}"), number) or not number and not own: raise HTTPException(400, "That number doesn't look right")
        if b.kind != "bank" and re.fullmatch(r"\d{12}", number): raise HTTPException(422, "A 12-digit number looks like Aadhaar: it is never kept")   # many bank account numbers do have 12 digits (vibeloop4)
        last4 = number[-4:] or None
    bad = set(b.fields) - FIELDS.get(b.kind, {"legalName"})
    if bad: raise HTTPException(400, f"Not asked for: {', '.join(sorted(bad))}")
    if any(re.search(r"\d{12}", v or "") for v in b.fields.values()): raise HTTPException(422, "No 12-digit numbers in these fields")
    from .paper_log import add as log_add, seen_file
    files = []
    for f in b.files:
        r = db.get(M.KV, ("trust_blob", f)) if re.fullmatch(r"[a-f0-9]{32}", f) else None
        if not r or r.value.get("uid") != u.id: raise HTTPException(404, "File not found")
        files.append({"blob": f, "mime": r.value["mime"], "fp": r.value.get("fp")}); seen_file(db, u.id, r.value.get("fp")); db.delete(r)
    import json
    now = M.now_ms()
    d = TrustDoc(user_id=u.id, kind=b.kind, number_enc=C.encrypt(number) if number else None, number_bidx=_bidx(b.kind, number) if number else None,
                 last4=last4, fields_enc=C.encrypt(json.dumps({k: v.strip()[:120] for k, v in b.fields.items()})) if b.fields else None,
                 files_enc=files, files_purge_at=_purge_at(db, now) if files else None, valid_until=b.validUntil, tries=tries, at=now)
    if last is not None:
        if renew and not (last.valid_until and last.valid_until <= now): last.status, last.version = "old", last.version + 1      # it counts until the new one is right
        else: _withdraw(db, u, last, False)
        db.flush()
    db.add(d); db.flush(); _again_fee(db, u, d, b.payFee); audit(db, u.handle, "trust.doc.add", f"{d.id} {d.kind}")
    from . import trust_auto; trust_auto.decide(db, u, d, number, b.fields)   # owner 12 Dec: genuine proof opens by itself (trustAutoDecide, OFF)
    if d.status in ("accepted", "reupload"): log_add(db, None, "trust", "paper", d.user_id, "yes" if d.status == "accepted" else "again", ref=d.id, kind=d.kind, reason=d.reason or "")
    if d.status != "added": audit(db, "system", f"trust.doc.auto.{d.status}", f"{d.id} {d.reason or ''}"[:200])
    db.commit(); return doc_json(d)

RENEWED = ("fssai", "regulator_licence")      # a store's papers with a last day: the new one is added before the old one ends (shop_needs.paper counts both)
def _again_fee(db: Session, u: M.User, d: TrustDoc, yes: bool) -> None:
    """The first tries are free. After them only an amount the admin set is asked, after a clear yes, from the shop wallet."""
    if d.tries < 1: return
    from .shop_base import rule
    fee = rule(db, "paperAgainFee")
    if not fee or d.tries < rule(db, "paperTries"): return
    if not yes: raise HTTPException(409, {"code": "fee", "amount": fee, "message": "This paper was sent back several times. Checking it again costs an amount now"})
    from . import shop_pay as SP
    from .shop_money import half_up
    g = SP.our_gst(db); SP.take(db, u.id, "store", "paper_fee", fee, half_up(fee * g, 10_000 + g), f"paper:{d.id}", "Checking a paper again", ref=d.id)

class SecondIn(BaseModel): why: str = Field(min_length=5, max_length=300)
@router.post("/me/trust/docs/{did}/second")
def second_look(did: str, b: SecondIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    """"I think it is right": another person of the staff looks at the same paper, once."""
    _on(db, u, "trustVault"); d = db.scalar(select(TrustDoc).where(TrustDoc.id == did, TrustDoc.user_id == u.id).with_for_update())
    if not d or d.status == "withdrawn": raise HTTPException(404, "Not found")
    if d.status != "reupload" or d.second_why: raise HTTPException(409, "A second person has looked already" if d.second_why else "Only for a paper that was sent back")
    d.status, d.second_why, d.files_purge_at, d.version = "added", b.why.strip(), None, d.version + 1
    audit(db, u.handle, "trust.doc.second", did); db.commit(); return doc_json(d)

@router.delete("/me/trust/docs/{did}")
def withdraw_doc(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "trustVault")
    d = db.scalar(select(TrustDoc).where(TrustDoc.id == did, TrustDoc.user_id == u.id).with_for_update())
    if not d or d.status == "withdrawn": raise HTTPException(404, "Not found")
    _withdraw(db, u, d); db.commit(); return {"ok": True}

def _withdraw(db: Session, u: M.User, d: TrustDoc, back: bool = True) -> None:
    did = d.id; now = M.now_ms(); d.status, d.version, d.files_purge_at = "withdrawn", d.version + 1, now   # pictures go at the next sweep
    d.number_enc = d.fields_enc = None
    db.flush()
    if back: db.execute(TrustDoc.__table__.update().where(TrustDoc.user_id == u.id, TrustDoc.kind == d.kind, TrustDoc.status == "old").values(status="accepted"))      # the one before counts alone again
    for c in db.scalars(select(TrustConsent).where(TrustConsent.doc_id == did, TrustConsent.withdrawn_at.is_(None))): c.withdrawn_at = now
    for k in db.scalars(select(TrustCheck).where(TrustCheck.user_id == u.id, TrustCheck.status == "in_review").with_for_update()):
        if did in (k.docs or []): _close(db, k, "withdrawn", "You withdrew a document it used")
    audit(db, u.handle, "trust.doc.withdraw", did); db.flush()


# ---------------------------------------------------------------- needs, checks, consent
@router.get("/trust/activities")
def activities(side: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What each activity asks for, and whether this person already has it. Off ones are left out."""
    _on(db, u); have = _has(db, u); lv = cfg(db)["activities"]
    return [{"id": a, "name": n, "level": lv[a][side], "needs": [list(g) for g in gs], "have": all(have & set(g) for g in gs)}
            for a, (n, gs) in ACTIVITIES.items() if gs and lv[a].get(side, "off") != "off"]

@router.get("/trust/needs")
def needs(purpose: Literal[PURPOSES], side: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):  # type: ignore[valid-type]
    _on(db, u)
    have = set(db.scalars(select(TrustDoc.kind).where(TrustDoc.user_id == u.id, TrustDoc.status == "accepted")))
    have |= set(db.scalars(select(TrustCheck.kind).where(TrustCheck.user_id == u.id, TrustCheck.status == "approved")))
    items = set(cfg(db)["rules"].get(purpose, {}))
    return {"purpose": purpose, "items": [{"item": i, "level": level(db, u, purpose, i, side), "have": i in have} for i in sorted(items)]}

def _subject(db: Session, uid: str) -> str:
    r = db.get(M.KV, ("trust_subject", uid))
    if r: return r.value["ref"]
    ref = secrets.token_hex(8); db.add(M.KV(ns="trust_subject", key=uid, value={"ref": ref})); return ref

def check_json(k: TrustCheck) -> dict:
    return {"id": k.id, "kind": k.kind, "slab": k.slab, "scope": k.scope, "docs": k.docs, "status": k.status, "reason": k.reason or None, "at": k.at, "decidedAt": k.decided_at}

class CheckIn(BaseModel):
    kind: Literal[CHECK_KINDS]  # type: ignore[valid-type]
    slab: Literal["local", "regional", "national", "seva"] | None = None
    scope: Literal["glow", "hush", "both"] = "both"
    docs: list[str] = Field(min_length=1, max_length=6)
    consent: bool
    noticeVersion: str = Field(max_length=20)
    orderId: str | None = Field(default=None, max_length=40)

def _sku(b: "CheckIn | TrustCheck") -> str: return f"trust.trustcheck.{b.slab}" if b.kind == "trusted_business" else f"trust.seal_check.{b.kind}"

def _paid_order(db: Session, u: M.User, code: str, oid: str | None) -> str | None:
    from .price_book import PriceItem, OrderLine, ensure
    ensure(db); i = db.get(PriceItem, code)
    if not (i and i.active): return None
    if not oid: raise HTTPException(402, {"message": "Pay for the review first", "sku": code})
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id or o.status != "paid": raise HTTPException(402, "That payment isn't confirmed yet")
    if not db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.code == code, OrderLine.status == "paid")): raise HTTPException(400, "That order isn't for this check")
    if db.scalar(select(TrustCheck.id).where(TrustCheck.order_id == o.id)): raise HTTPException(409, "That payment was already used for a check")
    return o.id

@router.post("/me/trust/checks")
def ask_check(b: CheckIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    _on(db, u); _adult(u)
    c = cfg(db)
    if not b.consent: raise HTTPException(400, "Your OK is needed to use these documents for this check")
    if b.noticeVersion not in c["notices"]: raise HTTPException(409, "The notice changed: read it again")
    if (b.kind == "trusted_business") != bool(b.slab): raise HTTPException(400, "A slab is for Trustcheck only (and Trustcheck needs one)")
    from .realtime import feature
    if b.kind == "trusted_business" and not feature(db, u, "trustcheck"): raise HTTPException(404, "Trustcheck is turned off")
    if db.scalar(select(TrustCheck.id).where(TrustCheck.user_id == u.id, TrustCheck.kind == b.kind, TrustCheck.status == "in_review").limit(1)): raise HTTPException(409, "You already have this check in review")
    docs = db.scalars(select(TrustDoc).where(TrustDoc.id.in_(b.docs), TrustDoc.user_id == u.id, TrustDoc.status.in_(("added", "in_review", "accepted", "reupload"))).with_for_update()).all()
    if len(docs) != len(set(b.docs)): raise HTTPException(404, "Document not found")
    if b.kind == "teacher":
        from .teacher_check import may_ask
        may_ask(db, u, docs)
    oid = None if b.kind == "teacher" else _paid_order(db, u, _sku(b), b.orderId)      # the teacher check never costs anything
    now = M.now_ms(); k = TrustCheck(user_id=u.id, kind=b.kind, slab=b.slab, scope=b.scope, docs=[d.id for d in docs], order_id=oid, at=now)
    db.add(k); db.flush(); ref = _subject(db, u.id)
    for d in docs:
        db.add(TrustConsent(user_id=u.id, subject_ref=ref, doc_id=d.id, check_id=k.id, purpose=b.kind, notice_version=b.noticeVersion, granted_at=now))
        if d.status == "added": d.status, d.version = "in_review", d.version + 1
        if d.files_enc: d.files_purge_at = None   # held while a check that uses it is open (MED-1); set again at the decision
    from .trust_providers import check as provider_check
    k.provider_ref = (provider_check(k.kind, [d.kind for d in docs]) or {}).get("ref")
    audit(db, u.handle, "trust.check.ask", f"{k.id} {k.kind} order={oid}"); db.commit(); return check_json(k)

@router.get("/me/trust/checks")
def my_checks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _adult(u)
    return [check_json(k) for k in db.scalars(select(TrustCheck).where(TrustCheck.user_id == u.id).order_by(TrustCheck.at.desc()).limit(50))]

def _close(db: Session, k: TrustCheck, status: str, reason: str) -> None:
    """Ends a check without approval. Its payment is given back (withdrawn, unable or refused: the owner-approved design); consents of an open check are withdrawn."""
    now = M.now_ms(); k.status, k.reason, k.decided_at, k.version = status, reason[:300], now, k.version + 1
    keep = int(cfg(db)["consentKeepDays"]) * DAY
    for c in db.scalars(select(TrustConsent).where(TrustConsent.check_id == k.id)):
        if status == "withdrawn" and c.withdrawn_at is None: c.withdrawn_at = now
        c.keep_until = now + keep
    for d in db.scalars(select(TrustDoc).where(TrustDoc.id.in_(k.docs or []))):
        if d.files_enc and d.files_purge_at is None: d.files_purge_at = _purge_at(db, now)
    if k.order_id: _refund_check(db, k, status)

def _refund_check(db: Session, k: TrustCheck, why: str) -> None:
    """Asks finance to return what was paid for this check, once (models_recon.Refund, as every refund). Not price_book.refund_unreviewed:
    that one is the company review's, which is never refunded after a decision."""
    from .price_book import OrderLine
    from .models_recon import Refund
    from .routes_recon import refunded_sum, LIVE
    from .pay_orders import locked
    o = locked(db, k.order_id)
    if not o or o.status != "paid" or db.scalar(select(Refund.id).where(Refund.order_id == o.id, Refund.reason.like("Trust check%"))): return
    amount = db.scalar(select(func.coalesce(func.sum(OrderLine.amount), 0)).where(OrderLine.order_id == o.id, OrderLine.status == "paid", OrderLine.code == _sku(k))) or 0      # this check's own line: a plan bought with it stays
    amount = min(int(amount), o.amount - refunded_sum(db, o.id, LIVE))      # never more than is left after refunds already asked for or paid
    if amount > 0:
        r = Refund(order_id=o.id, amount=amount, reason=f"Trust check {k.kind}: {why}", requested_by="system:trust"); db.add(r); db.flush()
        from .service_credits import paid_back; paid_back(db, o, r); audit(db, "system:trust", "refund.request", f"{k.id} order {o.id} amount {amount}"); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked")

@router.post("/me/trust/checks/{cid}/withdraw")
def withdraw_check(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    k = db.scalar(select(TrustCheck).where(TrustCheck.id == cid, TrustCheck.user_id == u.id).with_for_update())
    if not k: raise HTTPException(404, "Not found")
    if k.status != "in_review": raise HTTPException(409, "Only a check still in review can be withdrawn")
    _close(db, k, "withdrawn", "Withdrawn by you"); audit(db, u.handle, "trust.check.withdraw", cid); db.commit(); return check_json(k)


# ---------------------------------------------------------------- seals
def seal_json(s: TrustSeal) -> dict:
    return {"type": s.type, "plan": s.plan, "months": s.months, "scope": s.scope, "until": s.until, "showGlow": s.show_glow, "showHush": s.show_hush, "status": s.status}

def _live(s: TrustSeal, now: int, grace: int) -> bool:
    return s.status == "active" and (s.until is None or s.until + grace > now)

def seals_for(db: Session, user_ids, side: Literal["glow", "hush"]) -> dict[str, list[dict]]:
    """Once per page: one query on trust_seals and one on users (badges.py fallback). Lapsed, revoked, hidden or wrong-side never show."""
    ids = list({i for i in user_ids if i})
    from .realtime import feature
    if not ids or not feature(db, None, "trust") or not (feature(db, None, "sealsGlow") if side == "glow" else feature(db, None, "sealsHush")): return {}
    c = cfg(db); now, grace = M.now_ms(), int(c["sealGraceDays"]) * DAY; types = c["seals"]
    out: dict[str, list[dict]] = {}; row = set()      # row: there IS a seal of this type, also a hidden, removed or ended one: an old badge never brings it back
    for s in db.scalars(select(TrustSeal).where(TrustSeal.user_id.in_(ids))):
        if s.type == "teacher": continue      # shown only where somebody teaches (teacher_check.mark)
        row.add((s.user_id, s.type)); t = types.get(s.type) or {}
        if not (t.get("enabled") and t.get(side) and _live(s, now, grace) and s.scope in (side, "both") and (s.show_glow if side == "glow" else s.show_hush)): continue
        out.setdefault(s.user_id, []).append({"type": s.type})
    for uid, prof in db.execute(select(M.User.id, M.User.profile).where(M.User.id.in_(ids))):
        badges = set((prof or {}).get("badges") or [])
        for seal, badge in BADGE_OF.items():
            if badge in badges and (types.get(seal) or {}).get("enabled") and (types.get(seal) or {}).get(side) and (uid, seal) not in row:
                out.setdefault(uid, []).append({"type": seal, "from": "badge"})
    return out

def add_seals(db: Session, people: list[dict], side: Literal["glow", "hush"]) -> list[dict]:
    """Puts "seals" on these people (dicts with an id): ONE lookup for the whole page. No seal to show = no key, so nothing changes while it is OFF."""
    got = seals_for(db, [p.get("id") for p in people], side)
    for p in people:
        if got.get(p.get("id")): p["seals"] = got[p["id"]]
    return people

def ad_seals(db: Session, owner_id: str, side: Literal["glow", "hush"]) -> list[dict]:
    """An advertiser's seals that the admin lets ads show (seal type setting "ads")."""
    types = cfg(db)["seals"]
    return [x for x in seals_for(db, [owner_id], side).get(owner_id, []) if (types.get(x["type"]) or {}).get("ads")]

@router.get("/me/trust/seals")
def my_seals(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "realmark"); _adult(u)
    return [seal_json(s) for s in db.scalars(select(TrustSeal).where(TrustSeal.user_id == u.id))]

class ShowIn(BaseModel): showGlow: bool | None = None; showHush: bool | None = None

@router.put("/me/trust/seals/{t}")
def show_seal(t: str, b: ShowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "realmark")
    s = db.get(TrustSeal, (u.id, t), with_for_update=True)
    if not s: raise HTTPException(404, "Not found")
    if b.showGlow is not None: s.show_glow = b.showGlow
    if b.showHush is not None: s.show_hush = b.showHush
    db.commit(); return seal_json(s)

@router.get("/trust/seals/catalogue")
def catalogue(_ip=Depends(ip_limit("trust_catalogue")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, None, "trust") or not feature(db, None, "realmark"): raise HTTPException(404, "Trust & Seals is turned off")
    from .price_book import PriceItem, ensure
    ensure(db); c = cfg(db)
    prices = {p.code: p.price for p in db.scalars(select(PriceItem).where(PriceItem.code.like("trust.%"), PriceItem.active == True))}  # noqa: E712
    return {"seals": [{"type": t, "glow": v["glow"], "hush": v["hush"]} for t, v in c["seals"].items() if v.get("enabled") and t != "teacher"],      # the tutor's check has its own switch, also per person: the app asks that
            "lengths": [int(k) for k, v in c["lengths"].items() if v], "prices": prices, "notice": c["notice"], "noticeText": c["notices"].get(c["notice"]),
            "aadhaarNote": "Aadhaar: upload the MASKED e-Aadhaar only (UIDAI download with only the last 4 digits showing). A picture with the full number is refused and deleted at once."}

def extend_seal(db: Session, uid: str, t: str, months: int, order_id: str, plan: str, scope: str = "both") -> TrustSeal:
    """A paid renewal (called when the order is paid; payments are OFF until the owner says): idempotent per order, under the row lock."""
    if db.get(TrustSealOrder, order_id): return db.get(TrustSeal, (uid, t))
    s = db.get(TrustSeal, (uid, t), with_for_update=True)
    if not s: raise HTTPException(409, "The check for this seal isn't approved")
    now = M.now_ms(); s.until = max(s.until or now, now) + months * 30 * DAY; s.months, s.plan, s.status = months, plan, "active"
    db.add(TrustSealOrder(order_id=order_id, user_id=uid, type=t, months=months)); return s

def refund_seal(db: Session, order_id: str) -> None:
    o = db.get(TrustSealOrder, order_id, with_for_update=True)
    if not o or o.refunded: return
    s = db.get(TrustSeal, (o.user_id, o.type), with_for_update=True); o.refunded = True
    if s and s.until:
        now = M.now_ms(); s.until = max(s.until - o.months * 30 * DAY, now)
        if s.until <= now: s.status = "lapsed"


# ---------------------------------------------------------------- staff
def _not_own(a: M.User, uid: str) -> None:
    if a.id == uid: raise HTTPException(403, "Not your own: another person decides it")

def _staff_doc(d: TrustDoc, also: int = 0, same: int = 0) -> dict:
    return {**doc_json(d), "userId": d.user_id, "seen": d.version, **({"alsoOn": also} if d.number_bidx else {}), "sameFile": same}

@router.get("/admin/trust/queue")
def queue(kind: str | None = None, after: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=200), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(TrustCheck).where(TrustCheck.status == "in_review", TrustCheck.user_id != a.id)
    if kind: q = q.where(TrustCheck.kind == kind)
    from .paging import oldest
    rows, nxt = oldest(db, q, TrustCheck.at, TrustCheck.id, limit, after)
    return {"items": [{**check_json(k), "userId": k.user_id, "seen": k.version, **({"first": "you" if f == a.id else "other"} if (f := first_yes(k)) else {})} for k in rows], "next": nxt}

@router.get("/admin/trust/docs")
def staff_docs(user: str, status: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _not_own(a, user)
    q = select(TrustDoc).where(TrustDoc.user_id == user)
    if status: q = q.where(TrustDoc.status == status)
    rows = db.scalars(q.order_by(TrustDoc.at.desc()).limit(50)).all()
    bidx = [d.number_bidx for d in rows if d.number_bidx]
    counts = dict(db.execute(select(TrustDoc.number_bidx, func.count(func.distinct(TrustDoc.user_id))).where(TrustDoc.number_bidx.in_(bidx), TrustDoc.status != "withdrawn").group_by(TrustDoc.number_bidx),
                             execution_options={"everywhere": True}).all()) if bidx else {}      # a count only: the same document used in another state is a sign of fraud
    return [_staff_doc(d, max(0, counts.get(d.number_bidx, 1) - 1), PL.also_file(db, d)) for d in rows]

class ReasonIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

def _count_view(db: Session, a: M.User) -> None:
    from .activity import today
    from .kvutil import kv_lock
    r = kv_lock(db, "trust_views", f"{a.id}:{today()}", {"n": 0}); r.value = {"n": int((r.value or {}).get("n", 0)) + 1}

def over_view_limit(db: Session) -> list[str]:
    """Staff (ids) who opened more ID pictures today than viewAlarmPerDay."""
    from .activity import today
    cap = int(cfg(db)["viewAlarmPerDay"])
    return sorted(r.key.split(":")[0] for r in db.scalars(select(M.KV).where(M.KV.ns == "trust_views", M.KV.key.like(f"%:{today()}"))) if int((r.value or {}).get("n", 0)) > cap)

@router.post("/admin/trust/docs/{did}/file/{n}")
def view_file(did: str, n: int, b: ReasonIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db),
              _s=Depends(__import__("app.stepup", fromlist=["require_step_up"]).require_step_up("trust_docs"))):
    d = db.get(TrustDoc, did)
    if not d or not (0 <= n < len(d.files_enc or [])): raise HTTPException(404, "Not found")
    _not_own(a, d.user_id)
    f = d.files_enc[n]
    try:
        data = C.fernet().decrypt(_read_blob(f["blob"]))
    except FileNotFoundError: raise HTTPException(410, "This picture was deleted (retention)")
    audit(db, a.handle, "trust.doc.view", f"{did} file={n} reason={b.reason.strip()[:200]}")
    PL.add(db, a, "trust", "opened", d.user_id, "opened", ref=did, kind=d.kind, remark=b.reason)
    _count_view(db, a)      # alert_sink.current_alerts asks over_view_limit()
    db.commit()
    return Response(content=data, media_type=f["mime"], headers={"X-Content-Type-Options": "nosniff", "Content-Disposition": f'attachment; filename="{did}-{n}"', "Cache-Control": "no-store"})

class DocDecideIn(BaseModel):
    action: Literal["accept", "refuse", "reupload"]; reason: str = Field(default="", max_length=300); due: int | None = Field(default=None, ge=0); seen: int = Field(ge=1)
    remark: str = Field(default="", max_length=500)      # for our team only, kept with the decision
    ours: bool = False      # the mistake was ours: doesn't count as a try
    code: Literal["unmasked_aadhaar"] | None = None   # vibeloop1: a full Aadhaar number on the picture → refused and the file deleted NOW

UNMASKED = "Unmasked Aadhaar: the picture showed the full number. Upload the masked e-Aadhaar (only the last 4 digits visible)."

def _purge_now(d: TrustDoc) -> None:
    for f in d.files_enc or []:
        _rm(f["blob"])
    d.files_enc, d.files_purge_at = [], None

def _fee_back(db: Session, d: TrustDoc, a: M.User) -> None:
    """What they paid for checking it again comes back when the mistake was ours."""
    from . import shop_pay as SP
    key = f"paper:{d.id}"; x = next((x for x in SP.wallet(db, d.user_id, "store") if x["key"] == key), None)
    if x: SP.give_back(db, d.user_id, "store", key, abs(x["amount"]), f"back:{key}", "The paper was right", a.id)

@router.post("/admin/trust/docs/{did}/decide")
def decide_doc(did: str, b: DocDecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    d = db.scalar(select(TrustDoc).where(TrustDoc.id == did).with_for_update())
    if not d or d.status == "withdrawn": raise HTTPException(404, "Not found")
    _not_own(a, d.user_id)
    if b.seen != d.version: raise HTTPException(409, "The document changed, reload")
    if d.status == "old": raise HTTPException(409, "A newer one is being looked at. Decide about that one")
    if d.second_why and d.status == "added" and d.decided_by == a.id: raise HTTPException(403, "This is a second look: somebody else must decide")
    if b.code == "unmasked_aadhaar":
        if d.kind != "aadhaar" or b.action != "refuse": raise HTTPException(400, "unmasked_aadhaar is a refusal of an Aadhaar document")
        b.reason = UNMASKED
    if b.action != "accept" and not b.reason.strip(): raise HTTPException(400, "Tell the person why")
    must = PL.needed(db, cfg(db), d)
    now = M.now_ms(); d.status = {"accept": "accepted", "refuse": "refused", "reupload": "reupload"}[b.action]
    d.reason, d.reupload_due, d.decided_at, d.version = b.reason.strip(), b.due if b.action == "reupload" else None, now, d.version + 1
    was = d.decided_by; d.decided_by = a.id
    if b.action != "accept" and not b.ours and not d.second_why: d.tries += 1
    if b.action == "accept" and d.second_why and was: d.tries = max(0, d.tries - 1)      # the first answer was our mistake
    if b.ours or (b.action == "accept" and d.second_why): _fee_back(db, d, a)
    old = db.scalar(select(TrustDoc).where(TrustDoc.user_id == d.user_id, TrustDoc.kind == d.kind, TrustDoc.status == "old").with_for_update()) if b.action == "accept" else None
    if old: old.status, old.files_purge_at, old.number_enc, old.fields_enc, old.version = "withdrawn", now, None, None, old.version + 1
    open_ = db.scalar(select(func.count()).select_from(TrustCheck).where(TrustCheck.user_id == d.user_id, TrustCheck.status == "in_review"))
    if d.files_enc and not open_: d.files_purge_at = _purge_at(db, now)
    if b.action == "refuse": d.number_enc = d.fields_enc = None
    if b.code == "unmasked_aadhaar": _purge_now(d)
    db.add(M.Notice(user_id=d.user_id, kind="account", title={"accept": "Document accepted", "refuse": "Document not accepted", "reupload": "Please upload the document again"}[b.action],
                    body=b.reason.strip()[:300], route="Badges"))
    PL.add(db, a, "trust", "paper", d.user_id, {"accept": "yes", "refuse": "no", "reupload": "again"}[b.action], ref=did, kind=d.kind, needed=must, reason=b.reason, remark=b.remark)
    audit(db, a.handle, f"trust.doc.{b.action}", f"{did} {b.reason.strip()[:120]}"); db.commit(); return _staff_doc(d)

def first_yes(k: TrustCheck) -> str | None:
    """R132 screen 36: the staff member who approved first, while a second one is needed. It counts for the version they saw: a changed check starts again."""
    p = (k.decided_by or "").split(":"); return p[1] if k.status == "in_review" and len(p) == 3 and p[0] == "first" and p[2] == str(k.version) else None

class CheckDecideIn(BaseModel):
    action: Literal["approve", "refuse", "unable"]; reason: str = Field(default="", max_length=300); remark: str = Field(default="", max_length=500); seen: int = Field(ge=1)

@router.post("/admin/trust/checks/{cid}/decide")
def decide_check(cid: str, b: CheckDecideIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    k = db.scalar(select(TrustCheck).where(TrustCheck.id == cid).with_for_update())
    if not k: raise HTTPException(404, "Not found")
    _not_own(a, k.user_id)
    if k.status != "in_review": raise HTTPException(409, f"Only a check in review can be decided (this one is {k.status})")
    if b.seen != k.version: raise HTTPException(409, "The check changed, reload")
    if b.action != "approve" and not b.reason.strip(): raise HTTPException(400, "Tell the person why")
    if b.action == "approve":
        PL.may_finish(db, a)
        if (miss := PL.missing(db, cfg(db), k)): raise HTTPException(409, "Not yet. These papers are needed and not accepted: " + ", ".join(x.replace("_", " ") for x in miss))
    if b.action == "approve" and (cfg(db)["seals"].get(k.kind) or {}).get("two"):
        f = first_yes(k)
        if f == a.id: raise HTTPException(409, "You approved this. Somebody else has to approve it too.")
        if not f:
            k.version += 1; k.decided_by = f"first:{a.id}:{k.version}"
            PL.add(db, a, "trust", "final", k.user_id, "first yes", ref=cid, kind=k.kind, reason=b.reason, remark=b.remark)
            audit(db, a.handle, "trust.check.first_yes", f"{cid} {k.kind}"); db.commit(); return {**check_json(k), "userId": k.user_id, "seen": k.version, "first": "you"}
    if b.action == "approve":
        now = M.now_ms(); k.status, k.reason, k.decided_at, k.version, k.decided_by = "approved", "", now, k.version + 1, a.handle
        keep = int(cfg(db)["consentKeepDays"]) * DAY
        for c in db.scalars(select(TrustConsent).where(TrustConsent.check_id == k.id)): c.keep_until = now + keep
        for d in db.scalars(select(TrustDoc).where(TrustDoc.id.in_(k.docs or []))):
            if d.files_enc and d.files_purge_at is None: d.files_purge_at = _purge_at(db, now)
        if k.kind in SEAL_TYPES:
            s = db.get(TrustSeal, (k.user_id, k.kind), with_for_update=True)
            if not s: db.add(TrustSeal(user_id=k.user_id, type=k.kind, check_id=k.id, scope=k.scope, from_at=now))
            else: s.check_id, s.scope, s.status, s.revoked_reason = k.id, k.scope, "active", ""
    else:
        k.decided_by = a.handle; _close(db, k, {"refuse": "refused", "unable": "unable"}[b.action], b.reason.strip())
    db.add(M.Notice(user_id=k.user_id, kind="account", title={"approve": "Check approved", "refuse": "Check not approved", "unable": "We couldn't do this check (refunded)"}[b.action],
                    body=b.reason.strip()[:300], route="Badges"))   # never a staff name
    PL.add(db, a, "trust", "final", k.user_id, {"approve": "yes", "refuse": "no", "unable": "unable"}[b.action], ref=cid, kind=k.kind, reason=b.reason, remark=b.remark)
    audit(db, a.handle, f"trust.check.{b.action}", f"{cid} {k.kind} {b.reason.strip()[:120]}"); db.commit()
    return {**check_json(k), "userId": k.user_id, "seen": k.version}

@router.post("/admin/trust/checks/{cid}/reverify")
def reverify(cid: str, b: ReasonIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    k = db.scalar(select(TrustCheck).where(TrustCheck.id == cid).with_for_update())
    if not k or k.status != "approved": raise HTTPException(404, "Only an approved check can be checked again")
    _not_own(a, k.user_id); k.status, k.version = "in_review", k.version + 1   # the seal stays until the new decision
    audit(db, a.handle, "trust.check.reverify", f"{cid} {b.reason.strip()[:120]}"); db.commit(); return {**check_json(k), "seen": k.version}

SEAL_SOON = 30      # days before the end that count as "ends soon"

@router.get("/admin/trust/seals")
def staff_seals(show: Literal["all", "on", "soon", "ended", "taken"] = "all", after: str | None = Query(None, max_length=80), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Every mark in one list: on, ends soon, ended, taken away, and whether its time was paid. Paying adds time to a mark; it never makes one."""
    now, grace = M.now_ms(), int(cfg(db)["sealGraceDays"]) * DAY; end, soon = now - grace, now + SEAL_SOON * DAY; S = TrustSeal
    live = (S.status == "active") & (S.until.is_(None) | (S.until > end))
    q = select(S, M.User.handle).join(M.User, M.User.id == S.user_id)
    if show == "on": q = q.where(live)
    if show == "soon": q = q.where(live, S.until < soon)
    if show == "ended": q = q.where(or_(S.status == "lapsed", (S.status == "active") & (S.until <= end)))
    if show == "taken": q = q.where(S.status == "revoked")
    if after: u, _, t = after.rpartition(":"); q = q.where(or_(S.user_id > u, (S.user_id == u) & (S.type > t)))
    xs = db.execute(q.order_by(S.user_id, S.type).limit(51)).all(); more, xs = len(xs) > 50, xs[:50]
    paid = {(o.user_id, o.type) for o in db.scalars(select(TrustSealOrder).where(TrustSealOrder.user_id.in_([s.user_id for s, _ in xs]), TrustSealOrder.refunded == False))} if xs else set()  # noqa: E712
    state = lambda s: "taken" if s.status == "revoked" else "ended" if not _live(s, now, grace) else "soon" if s.until and s.until < soon else "on"
    return {"items": [{"userId": s.user_id, "handle": h, "type": s.type, "state": state(s), "from": s.from_at, "until": s.until, "paid": (s.user_id, s.type) in paid, "reason": s.revoked_reason or None, "checkId": s.check_id or None} for s, h in xs],
            "next": f"{xs[-1][0].user_id}:{xs[-1][0].type}" if more else None}

@router.post("/admin/trust/seals/{uid}/{t}/revoke")
def revoke(uid: str, t: str, b: ReasonIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _not_own(a, uid)
    s = db.get(TrustSeal, (uid, t), with_for_update=True)
    if not s or s.status == "revoked": raise HTTPException(404, "Not found")
    s.status, s.revoked_reason = "revoked", b.reason.strip()
    db.add(M.Notice(user_id=uid, kind="account", title="Your seal was removed", body=b.reason.strip(), route="Badges"))
    audit(db, a.handle, "trust.seal.revoke", f"{uid} {t} {b.reason.strip()[:120]}"); db.commit(); return seal_json(s)

@router.get("/admin/trust/rules")
def get_rules(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {**cfg(db), "activityList": [{"id": a, "name": n, "needs": [list(g) for g in gs] if gs else None, "blocked": gs is None} for a, (n, gs) in ACTIVITIES.items()]}

@router.put("/admin/trust/rules")
def put_rules(b: dict, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Rules, seal types, lengths, notices and the numbers. A retention change needs a second person (makerchecker "policy")."""
    from .kvutil import kv_lock
    row = kv_lock(db, "trust", "cfg"); cur = cfg(db); new = {**cur}      # two admins at once: the second reads what the first saved
    bad = set(b) - (set(DEFAULT) - {"notices"}) - {"notices"}
    if bad: raise HTTPException(400, f"Unknown settings: {', '.join(sorted(bad))}")
    _put_checks(db, b, cur, new)
    if _needed(cur) - _needed(new) or any(w == "optional" and PL.level(cur, k, d) == "needed" for k, v in new["checkPapers"].items() for d, w in v.items()):
        from .settings_guard import need; need(db, a, "users.write", "Asking people for fewer checks")
    newly = _put_papers(db, b, cur, new)
    if (pending := _retention_gate(db, a, b, cur, new)) is not None: return pending
    if newly and (pending := _needed_gate(db, a, b, cur, new, row, newly)) is not None: return pending
    start_needed(new["professions"], newly)
    row.value = new; audit(db, a.handle, "trust.rules", ",".join(sorted(b))); db.commit(); return cfg(db)


def _needed(c: dict) -> set:
    """Every (rules or activities, area, part, seal) that is asked as "needed"; fewer of them = fewer checks."""
    return {(k, a, x, s) for k in ("rules", "activities") for a, v in c[k].items() for x, w in (v.items() if k == "rules" else [("", v)]) for s, lv in w.items() if lv == "needed"}


def _put_checks(db: Session, b: dict, cur: dict, new: dict) -> None:
    """Rules, the numbers (RANGES), seal types and activities, in that order (the first wrong one answers 400)."""
    if "rules" in b: new["rules"] = validate_rules(db, b["rules"])
    for k, (lo, hi) in RANGES.items():
        if k in b:
            if not isinstance(b[k], int) or isinstance(b[k], bool) or not lo <= b[k] <= hi: raise HTTPException(400, f"{k}: {lo}–{hi}")
            new[k] = b[k]
    if "seals" in b:
        if not isinstance(b["seals"], dict) or set(b["seals"]) - set(SEAL_TYPES): raise HTTPException(400, f"Seal types: {', '.join(SEAL_TYPES)}")
        new["seals"] = {**cur["seals"], **{t: {**cur["seals"][t], **{x: bool(v) for x, v in (w or {}).items() if x in ("enabled", "glow", "hush", "ads", "two")}} for t, w in b["seals"].items()}}
    if "checkPapers" in b:
        v = b["checkPapers"]; ok = isinstance(v, dict) and not set(v) - set(CHECK_KINDS) and all(isinstance(w, dict) and not set(w) - set(DOC_KINDS) and set(w.values()) <= {"needed", "optional"} for w in v.values())
        if not ok: raise HTTPException(400, "For each check: papers that are needed or optional")
        new["checkPapers"] = {**cur["checkPapers"], **v}
    if "activities" in b: new["activities"] = {**cur["activities"], **{a: {**cur["activities"][a], **s} for a, s in validate_activities(b["activities"]).items()}}


def _put_papers(db: Session, b: dict, cur: dict, new: dict) -> dict:
    """Professions, plan lengths and notices. Returns the certificates that become "Needed" now."""
    newly: dict = {}
    if "professions" in b:
        new["professions"] = validate_professions(db, b["professions"]); newly = now_needed(cur["professions"] or {}, new["professions"])
    if "lengths" in b: new["lengths"] = {k: bool(b["lengths"].get(k, cur["lengths"].get(k))) for k in ("1", "3", "6", "12")}
    if "notices" in b or "notice" in b:
        notices = {**cur["notices"], **{str(k)[:20]: str(v)[:2000] for k, v in (b.get("notices") or {}).items() if k not in cur["notices"]}}   # versions are never rewritten
        if b.get("notice", cur["notice"]) not in notices: raise HTTPException(400, "Unknown notice version")
        new["notices"], new["notice"] = notices, b.get("notice", cur["notice"])
    return newly


def _retention_gate(db: Session, a: M.User, b: dict, cur: dict, new: dict):
    """How long things are kept: on its own, and always a second person. Returns the 202 answer, or None."""
    changed = [k for k in RETENTION if new[k] != cur[k]]
    if not changed: return None
    if set(b) - set(RETENTION): raise HTTPException(400, "Change how long things are kept on its own: it waits for a second person")
    from . import makerchecker as MC
    return MC.gate(db, a, "policy", "trust.retention", {"keep": {k: new[k] for k in changed}}, summary=f"Trust retention: {', '.join(f'{k}={new[k]}' for k in changed)}", always=True)


def _needed_gate(db: Session, a: M.User, b: dict, cur: dict, new: dict, row, newly: dict):
    """R132 screen 65: "Needed" waits for a second person when approvals are on, everything else in the list is saved now."""
    from . import makerchecker as MC
    if MC.needed(db, "policy"):
        for pid, items in newly.items():
            was = ((cur["professions"] or {}).get(pid) or {}).get("items") or {}
            for i in items: new["professions"][pid]["items"][i] = was.get(i) if was.get(i) in ("optional", "off") else "optional"
        row.value = new; audit(db, a.handle, "trust.rules", ",".join(sorted(b)))
    return MC.gate(db, a, "policy", "trust.needed", {"needed": newly}, summary="Certificates needed: " + "; ".join(f"{new['professions'][p]['label']}: {', '.join(i)}" for p, i in newly.items()))


# ---------------------------------------------------------------- R129 professions (certificates per profession)
def validate_professions(db: Session, v) -> dict:
    if not isinstance(v, dict) or len(v) > 100: raise HTTPException(400, "professions: {id: {label, enabled, items}} (at most 100)")
    known = set(DOC_KINDS) | set(CHECK_KINDS)
    out = {}
    for pid, p in v.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", str(pid)) or not isinstance(p, dict): raise HTTPException(400, f"Bad profession id: {pid}")
        items = p.get("items") or {}
        if not isinstance(items, dict) or set(items) - known or any(x not in LEVELS for x in items.values()): raise HTTPException(400, f"{pid}: items are document/check kinds → needed|optional|off")
        if any(items.get(k) == "needed" for k in NEVER_NEEDED): raise HTTPException(400, "GST and Udyam are optional only (never Needed)")
        if any(items.get(k) == "needed" and priced(db, k) for k in items): raise HTTPException(400, "A paid check can never be Needed")
        out[pid] = {"label": str(p.get("label") or pid)[:60], "enabled": bool(p.get("enabled")), "items": items}
    return out

NEEDED_AFTER = 7 * DAY
def now_needed(old: dict, new: dict) -> dict[str, list[str]]:
    """Certificates that become Needed for a profession people may have chosen already. Keeps in `new` from when the others are. A brand-new profession has nobody to tell."""
    out = {}
    for pid, p in new.items():
        was = old.get(pid)
        if not was or not p["enabled"]: continue
        want = [i for i, v in p["items"].items() if v == "needed"]
        have = [i for i in want if was.get("enabled") and (was.get("items") or {}).get(i) == "needed"]
        if (f := {i: t for i, t in (was.get("from") or {}).items() if i in have}): p["from"] = f
        if (n := [i for i in want if i not in have]): out[pid] = n
    return out

def start_needed(profs: dict, newly: dict) -> None:
    for pid, items in newly.items():
        if pid in profs: profs[pid]["items"] = {**profs[pid]["items"], **dict.fromkeys(items, "needed")}; profs[pid]["from"] = {**(profs[pid].get("from") or {}), **dict.fromkeys(items, M.now_ms() + NEEDED_AFTER)}

def _apply_needed(db: Session, p: dict, approver: M.User) -> dict:
    from .kvutil import kv_lock
    row = kv_lock(db, "trust", "cfg"); new = {**cfg(db)}; new["professions"] = {k: {**v} for k, v in (new["professions"] or {}).items()}
    start_needed(new["professions"], p["needed"]); ok = validate_professions(db, new["professions"])      # a certificate may have got a price while this waited
    for pid, x in new["professions"].items(): ok[pid].update({"from": x["from"]} if x.get("from") else {})
    row.value = {**new, "professions": ok}; audit(db, approver.handle, "trust.rules.approved", str(p["needed"])[:300]); db.commit(); return {"ok": True}

def tell_needed(db: Session, now: int) -> int:
    """Each person of the profession once, 7 days before a certificate is needed. What they were told stands in their own row. 500 at a time."""
    from sqlalchemy import or_
    n = 0
    for pid, p in (cfg(db)["professions"] or {}).items():
        for item, t in (p.get("from") or {}).items():
            if not p.get("enabled") or t <= now: continue
            mark = M.KV.value[f"told_{item}"].as_string()
            for r in db.scalars(select(M.KV).where(M.KV.ns == "trust_profession", M.KV.value["id"].as_string() == pid, or_(mark.is_(None), mark != str(t))).limit(500 - n).with_for_update(skip_locked=True)):
                day = time.strftime("%d %B %Y", time.gmtime(t / 1000 + 19800)).lstrip("0"); r.value = {**r.value, f"told_{item}": str(t)}; n += 1
                db.add(M.Notice(user_id=r.key, kind="account", title="Your profession will need a certificate", body=f"{p['label']}: {item.replace('_', ' ')}, from {day}.", route="Badges"))
            if n >= 500: return n
    return n

def my_profession(db: Session, uid: str) -> str | None:
    r = db.get(M.KV, ("trust_profession", uid)); return (r.value or {}).get("id") if r else None

def require_profession(db: Session, u: M.User, item: str) -> None:
    """For routes of a profession (e.g. a doctor's consult): needed only when this person's chosen profession says so."""
    from .realtime import feature
    pid = my_profession(db, u.id); p = (cfg(db)["professions"] or {}).get(pid or "") or {}
    if not feature(db, u, "trust") or not feature(db, u, "professionPlans") or not p.get("enabled") or (p.get("items") or {}).get(item) != "needed" or (p.get("from") or {}).get(item, 0) > M.now_ms(): return
    ok = db.scalar(select(TrustDoc.id).where(TrustDoc.user_id == u.id, TrustDoc.kind == item, TrustDoc.status == "accepted").limit(1)) if item in DOC_KINDS else \
         db.scalar(select(TrustCheck.id).where(TrustCheck.user_id == u.id, TrustCheck.kind == item, TrustCheck.status == "approved").limit(1))
    if not ok: raise HTTPException(403, {"code": "trust_needed", "profession": pid, "item": item, "message": "Your profession needs this certificate first"})

def _prof_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    _on(db, u)
    if not feature(db, u, "professionPlans"): raise HTTPException(404, "Professions are turned off")

@router.get("/trust/professions")
def professions(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _prof_on(db, u); return [{"id": k, "label": v["label"]} for k, v in (cfg(db)["professions"] or {}).items() if v.get("enabled")]

class ProfIn(BaseModel): id: str | None = Field(default=None, max_length=32)

@router.put("/me/trust/profession")
def set_profession(b: ProfIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _prof_on(db, u); _adult(u)
    if b.id is None:
        if (r := db.get(M.KV, ("trust_profession", u.id))): db.delete(r)
    else:
        if not (cfg(db)["professions"].get(b.id) or {}).get("enabled"): raise HTTPException(404, "Unknown profession")
        db.merge(M.KV(ns="trust_profession", key=u.id, value={"id": b.id}))
    db.commit(); return {"profession": b.id}

@router.get("/me/trust/profession")
def get_profession(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My profession and ONLY its certificates (R128/R129: profession documents are shown only to that profession)."""
    _prof_on(db, u); _adult(u)
    pid = my_profession(db, u.id); p = (cfg(db)["professions"] or {}).get(pid or "") or {}
    if not p.get("enabled"): return {"profession": None, "items": []}
    have = set(db.scalars(select(TrustDoc.kind).where(TrustDoc.user_id == u.id, TrustDoc.status == "accepted"))) | set(db.scalars(select(TrustCheck.kind).where(TrustCheck.user_id == u.id, TrustCheck.status == "approved")))
    return {"profession": {"id": pid, "label": p["label"]}, "items": [{"item": k, "level": v, "have": k in have, **({"from": p["from"][k]} if v == "needed" and k in (p.get("from") or {}) else {})} for k, v in sorted(p["items"].items()) if v != "off"]}


# ---------------------------------------------------------------- hourly sweep (batched 500)
def sweep(db: Session, now: int | None = None) -> dict:
    now = now or M.now_ms(); out = {"files": 0, "blobs": 0, "consents": 0, "seals": 0}
    for d in db.scalars(select(TrustDoc).where(TrustDoc.files_purge_at.is_not(None), TrustDoc.files_purge_at <= now).limit(500).with_for_update(skip_locked=True)):
        for f in d.files_enc or []:
            _rm(f["blob"])
        d.files_enc, d.files_purge_at = [], None; out["files"] += 1
    for r in db.scalars(select(M.KV).where(M.KV.ns == "trust_blob", M.KV.value["at"].as_float() < now - DAY).limit(500)):      # the old ones only: new uploads can't crowd them out
        _rm(r.key); db.delete(r); out["blobs"] += 1
    ids = list(db.scalars(select(TrustConsent.id).where(TrustConsent.keep_until.is_not(None), TrustConsent.keep_until <= now).limit(500)))
    if ids: db.execute(TrustConsent.__table__.delete().where(TrustConsent.id.in_(ids))); out["consents"] = len(ids)
    grace = int(cfg(db)["sealGraceDays"]) * DAY
    ids = list(db.scalars(select(TrustSeal.user_id + ":" + TrustSeal.type).where(TrustSeal.status == "active", TrustSeal.until.is_not(None), TrustSeal.until + grace <= now).limit(500)))
    for x in ids:
        uid, t = x.split(":", 1); s = db.get(TrustSeal, (uid, t)); s.status = "lapsed"; out["seals"] += 1
    from .activity import today
    db.execute(M.KV.__table__.delete().where(M.KV.ns == "trust_views", M.KV.key.not_like(f"%:{today()}")))      # yesterday's counters; the audit log keeps every view
    db.commit(); return out

def sweep_all(db: Session) -> None:
    """The hourly run (routes_trust.purge_loop): batches of 500 until nothing is left, at most 20."""
    while tell_needed(db, M.now_ms()): db.commit()      # until everybody knows: a rule must not start for somebody who wasn't told
    db.commit()
    for _ in range(20):
        if max(sweep(db).values()) < 500: return


def erase(db: Session, uid: str) -> None:
    """Account erasure: docs, checks, seals, orders and blobs go; consent rows are pseudonymised (user_id/doc_id NULL) and kept until keep_until."""
    keep = int(cfg(db)["consentKeepDays"]) * DAY; now = M.now_ms()
    for d in db.scalars(select(TrustDoc).where(TrustDoc.user_id == uid)):
        for f in d.files_enc or []:
            _rm(f["blob"])
        db.delete(d)
    for r in db.scalars(select(M.KV).where(M.KV.ns == "trust_blob", M.KV.value["uid"].as_string() == uid)):
        _rm(r.key)
        db.delete(r)
    if (r := db.get(M.KV, ("trust_profession", uid))): db.delete(r)
    db.execute(update(TrustConsent).where(TrustConsent.user_id == uid).values(user_id=None, doc_id=None, keep_until=func.coalesce(TrustConsent.keep_until, now + keep)))
    for T in (TrustCheck, TrustSeal, TrustSealOrder): db.execute(T.__table__.delete().where(T.user_id == uid))
    if (r := db.get(M.KV, ("trust_subject", uid))): db.delete(r)


def _apply_retention(db: Session, p: dict, ap: M.User):
    """Only the approved numbers, onto the settings as they are NOW: a rule changed while this waited stays (vibeloop5)."""
    from .kvutil import kv_lock
    keep = {k: v for k, v in (p.get("keep") or {}).items() if k in RETENTION and RANGES[k][0] <= v <= RANGES[k][1]}
    if not keep: raise HTTPException(400, "Nothing to change")
    row = kv_lock(db, "trust", "cfg"); row.value = {**(row.value or {}), **keep}
    audit(db, ap.handle, "trust.rules.approved", ", ".join(f"{k}={v}" for k, v in keep.items())); db.commit()

from . import makerchecker as _MC  # noqa: E402
_MC.register("trust.retention")(_apply_retention); _MC.register("trust.needed")(_apply_needed)

from .config_resolver import BASE as _BASE_UX  # noqa: E402
from .feature_registry import META as _META_UX  # noqa: E402
_BASE_UX["features"].setdefault("trustHistory", False); _META_UX["trustHistory"] = ("core", "vibeloop8", "normal", ["trust"])   # UX gap 29: decisions on my checks with day and reason, "Send again" (app only; GET /me/trust/checks already has them), OFF
