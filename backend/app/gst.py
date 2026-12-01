"""LS-3 GST snapshots (India).

When GST is on (KV money/gst with the platform GSTIN + state), every taxable platform supply stores a snapshot at
transaction time — never recomputed later, so rate changes don't rewrite history:
  subscription  B2C, price is GST-inclusive
  commission    platform service fee on creator sales (supply to the creator), commission is GST-inclusive
  ad_spend      advertising service to the advertiser (B2B when the advertiser has a GSTIN), spend is GST-inclusive
Place of supply = buyer's state (GSTIN's first two digits for registered buyers, else the profile state, else the
platform's state). Same state as the platform → CGST + SGST (half each); different state → IGST.
The journal splits the tax out of revenue into `tax_payable`. Off by default (no GSTIN yet) — nothing changes then."""
import datetime as dt
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base
from . import models as M

DEFAULTS = {"enabled": False, "gstin": "", "stateCode": "33", "rateBps": 1800, "legalName": "VibeLoop", "address": ""}  # 33 = Tamil Nadu
def _states() -> dict[str, str]:
    """GST state codes for all 28 states and 8 UTs, from the ONE list in geo_india.STATES (ONE LIST 1481; was 12 states here,
    a second partial copy). Keys: the app's two-letter code and the name in capitals; plus older short forms still in use."""
    from .geo_india import STATES
    out = {k: c for a, n, _, c in STATES for k in (a, n.upper())}
    out.update({"TS": "36", "OR": "21", "CT": "22"})        # older two-letter forms (Telangana, Odisha, Chhattisgarh)
    return out
STATE_BY_NAME = _states()


class TaxSnapshot(Base):
    __tablename__ = "tax_snapshots"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("tx"))
    source: Mapped[str] = mapped_column(String(14), index=True)       # subscription | commission | ad_spend | refund
    ref: Mapped[str] = mapped_column(String(80), unique=True)          # idempotency: order / event / refund id
    party_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # buyer (user / creator / advertiser)
    buyer_gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    place_of_supply: Mapped[str] = mapped_column(String(2))
    gross: Mapped[int] = mapped_column(Integer)                         # GST-inclusive, paise (negative for credit notes)
    taxable: Mapped[int] = mapped_column(Integer)
    rate_bps: Mapped[int] = mapped_column(Integer)
    cgst: Mapped[int] = mapped_column(Integer, default=0); sgst: Mapped[int] = mapped_column(Integer, default=0); igst: Mapped[int] = mapped_column(Integer, default=0)
    test_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "gst")); return {**DEFAULTS, **((r.value if r else None) or {})}

def on(db: Session) -> bool:
    s = settings(db); return bool(s["enabled"] and s["gstin"])

def split_inclusive(gross: int, rate_bps: int) -> tuple[int, int]:
    """(taxable, tax) from a GST-inclusive amount; integer paise, tax rounded half-up, taxable = gross − tax."""
    tax = (gross * rate_bps * 2 + (10000 + rate_bps)) // (2 * (10000 + rate_bps)) if gross >= 0 else -split_inclusive(-gross, rate_bps)[1]
    return gross - tax, tax

def state_of_user(u: M.User | None, fallback: str) -> str:
    if not u: return fallback
    st = ((u.profile or {}).get("state") or getattr(u, "state", "") or "").strip().upper()
    return STATE_BY_NAME.get(st, st if st.isdigit() and len(st) == 2 else fallback)

def snapshot(db: Session, source: str, ref: str, gross: int, party_id: str | None, *, buyer_gstin: str | None = None,
             buyer_state: str | None = None, test_mode: bool = False) -> TaxSnapshot | None:
    """Idempotent per ref. Returns None when GST is off or the snapshot exists."""
    if not on(db) or db.scalar(select(TaxSnapshot.id).where(TaxSnapshot.ref == ref)): return None
    s = settings(db)
    pos = (buyer_gstin[:2] if buyer_gstin and len(buyer_gstin) == 15 else None) or buyer_state or s["stateCode"]
    taxable, tax = split_inclusive(gross, s["rateBps"])
    if pos == s["stateCode"]: cgst = tax // 2; sgst = tax - cgst; igst = 0
    else: cgst = sgst = 0; igst = tax
    t = TaxSnapshot(source=source, ref=ref[:80], party_id=party_id, buyer_gstin=buyer_gstin or None, place_of_supply=pos, gross=gross, taxable=taxable,
                    rate_bps=s["rateBps"], cgst=cgst, sgst=sgst, igst=igst, test_mode=test_mode)
    db.add(t); db.flush()
    from .gst_series import assign; assign(db, t.ref, "inv", t.at or M.now_ms(), test_mode)   # R82: OFF until the owner turns numbering on
    return t

def credit_note(db: Session, orig_ref: str, ref: str, gross_back: int) -> TaxSnapshot | None:
    """Refund of part of a taxed supply: reverses the tax proportionally at the ORIGINAL rate and place of supply
    (negative amounts). None when the original wasn't taxed or this credit note already exists."""
    o = db.scalar(select(TaxSnapshot).where(TaxSnapshot.ref == orig_ref))
    if not o or not o.gross or gross_back <= 0 or db.scalar(select(TaxSnapshot.id).where(TaxSnapshot.ref == ref)): return None
    part = lambda v: v * gross_back // o.gross  # noqa: E731
    cgst, sgst, igst = part(o.cgst), part(o.sgst), part(o.igst)
    t = TaxSnapshot(source="refund", ref=ref[:80], party_id=o.party_id, buyer_gstin=o.buyer_gstin, place_of_supply=o.place_of_supply, gross=-gross_back,
                    taxable=-(gross_back - cgst - sgst - igst), rate_bps=o.rate_bps, cgst=-cgst, sgst=-sgst, igst=-igst, test_mode=o.test_mode)
    db.add(t); db.flush()
    from .gst_series import assign; assign(db, t.ref, "cn", t.at or M.now_ms(), o.test_mode)
    return t

def total_tax(t: TaxSnapshot | None) -> int: return (t.cgst + t.sgst + t.igst) if t else 0

GSTIN_RE = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"

def valid_gstin(g: str | None) -> bool:
    import re
    return bool(g) and re.match(GSTIN_RE, g or "") is not None

def report(db: Session, start: int, end: int, include_test: bool = False) -> dict:
    """GSTR-style summary for a period: by source and by place of supply (B2B rows list the buyer GSTIN)."""
    q = select(TaxSnapshot).where(TaxSnapshot.at >= start, TaxSnapshot.at < end)
    if not include_test: q = q.where(TaxSnapshot.test_mode == False)  # noqa: E712
    rows = db.scalars(q.order_by(TaxSnapshot.at)).all()
    agg = lambda xs: {"gross": sum(x.gross for x in xs), "taxable": sum(x.taxable for x in xs), "cgst": sum(x.cgst for x in xs),  # noqa: E731
                      "sgst": sum(x.sgst for x in xs), "igst": sum(x.igst for x in xs), "count": len(xs)}
    by = lambda key: {k: agg([x for x in rows if key(x) == k]) for k in sorted({key(x) for x in rows})}  # noqa: E731
    return {"totals": agg(rows), "bySource": by(lambda x: x.source), "byPlaceOfSupply": by(lambda x: x.place_of_supply),
            "b2b": [{"ref": x.ref, "gstin": x.buyer_gstin, "taxable": x.taxable, "cgst": x.cgst, "sgst": x.sgst, "igst": x.igst, "at": x.at} for x in rows if x.buyer_gstin],
            "rows": rows}

def tax_of(db: Session, ref: str) -> int:
    t = db.scalar(select(TaxSnapshot).where(TaxSnapshot.ref == ref))
    return (t.cgst + t.sgst + t.igst) if t else 0

def fy_of(ms: int) -> str:
    d = dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"
