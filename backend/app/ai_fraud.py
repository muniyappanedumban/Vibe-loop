"""R71 fraud model (vibeloop5): how likely an open fraud flag (routes_risk) is a real one, learned from what finance staff decided before.
It only sorts the list: it never holds money, closes a flag or touches an account.
- Inputs: the flag's kind, severity and the NUMBERS in its evidence, in rough steps. No names, ids, devices, messages or amounts to the rupee.
- Training: flags staff confirmed (positive) vs flags staff dismissed (negative). Rows carry source="decision" (ai.no_hush).
- Model: one weight per sign (naive Bayes), JSON, a few KB, < 1 ms. OFF / missing / broken → the severity answers.
- Switch: features.ai_fraud (OFF)."""
from __future__ import annotations
import json, math, zlib
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import ai
from .ai_signup import _model   # the shared parse-once cache

NAME, BAR = "fraud", 0.5
BY_SEVERITY = {"high": 0.8, "medium": 0.5, "low": 0.2}
WORDS = {"ordersLastHour": "orders in an hour", "spend24h": "spending in a day", "refunds30d": "refunds in 30 days", "sales30d": "sales in 30 days",
         "refunded30d": "refunded sales", "ratio": "the refunded share", "devices": "shared devices", "earned24h": "earnings in a day",
         "avgDaily30d": "usual daily earnings", "accountAgeDays": "the account's age", "reactions": "reactions", "fromNewAccounts": "reactions or clicks from new accounts",
         "clicks": "ad clicks", "campaigns": "campaigns clicked", "accountsOnDevice": "accounts on one device"}


def signs(x: dict) -> list[str]:
    """Rough steps (powers of two; tenths for a share), so a model can't carry one person's exact figures."""
    out = [f"kind={x.get('kind')}", f"severity={x.get('severity')}"]
    for k, v in sorted((x.get("evidence") or {}).items()):
        if k not in WORDS or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0: continue
        out.append(f"{k}~{int(v * 10)}t" if k == "ratio" else f"{k}~{int(math.log2(v + 1))}")
    return out


def rule(x: dict) -> dict: return {"score": BY_SEVERITY.get(str(x.get("severity")), 0.5), "why": [], "by": "rules"}


def row(f) -> dict: return {"kind": f.kind, "severity": f.severity, "evidence": f.evidence or {}}


def build(db: Session) -> tuple[list, list]:
    from .routes_risk import RiskFlag as F
    fs = db.execute(select(F.id, F.kind, F.severity, F.evidence, F.status).where(F.status.in_(("confirmed", "dismissed")), F.reviewed_by.is_not(None))
                    .order_by(F.at.desc()).limit(20000)).all()
    rows = ai.no_hush([{"source": "decision", "x": row(f), "y": int(f.status == "confirmed"), "k": zlib.crc32(f.id.encode())} for f in fs])
    return [r for r in rows if r["k"] % 5], [r for r in rows if r["k"] % 5 == 0]   # a flag is always on the same side


def train(rows: list) -> bytes:
    n = [sum(1 for r in rows if r["y"] == k) for k in (0, 1)]
    if min(n) < 20: raise ValueError("Not enough decided flags to learn from yet: 20 confirmed and 20 dismissed are needed")
    c: dict[str, list[int]] = {}
    for r in rows:
        for s in signs(r["x"]): c.setdefault(s, [0, 0])[r["y"]] += 1
    w = {s: round(math.log((b + 1) / (n[1] + 2)) - math.log((a + 1) / (n[0] + 2)), 4) for s, (a, b) in c.items() if a + b >= 3}   # a sign seen once or twice teaches nothing
    return json.dumps({"v": 1, "w": w}, separators=(",", ":")).encode()


def predict(blob: bytes, x: dict) -> dict:
    """Both outcomes start as equally likely: how often staff confirmed in the past must not colour a new flag."""
    w = _model(blob)["w"]; hit = {s: w[s] for s in signs(x) if s in w}; z = sum(hit.values())
    why = [WORDS[s.split("~")[0]] for s, v in sorted(hit.items(), key=lambda i: -abs(i[1])) if "~" in s and v * z > 0.3 * abs(z)][:2]
    return {"score": round(1 / (1 + math.exp(-max(-30, min(30, z)))), 2), "why": why, "by": "model"}


def score(blob: bytes, held: list) -> float:
    """Balanced accuracy: a model that confirms everything can't pass the gate."""
    hit = [[0, 0], [0, 0]]
    for r in held: hit[r["y"]][int(predict(blob, r["x"])["score"] >= BAR) == r["y"]] += 1
    return round(sum(h[1] / sum(h) for h in hit) / 2, 3) if all(sum(h) for h in hit) else 0.0


ai.register(ai.Spec(NAME, ("glow",), 0.7, rule, build, train, predict, score))
