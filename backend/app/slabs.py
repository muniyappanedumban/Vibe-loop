"""§5 slab engine — the single quote engine for the price book (per-SKU stored slabs + the admin simulator).

All amounts integer paise. Types (dict with "type"):
  flat        {"amount"}                                    total = amount, whatever the quantity
  per_unit    {"unit"}                                      qty × unit
  time        {"unit", "per": "hour"|"day"|"week"|"month"}  qty periods × unit (same maths, labelled per period)
  graduated   {"tiers": [{"from","to"?,"unit"}]}            each tier priced at its own unit (1–10 @5, 11–50 @4 …)
  volume      {"tiers": [...]}                              the WHOLE quantity at the unit of the tier it falls in
  pct_cap     {"bps", "min"?, "cap"}                        qty = base amount in paise; bps of it, clamped to [min, cap]
  package     {"packs": [{"qty", "amount"}]}                only listed pack sizes are sold
  free        {"free": n, "then": <slab>}                   first n units free, the rest priced by "then"
Tiers: inclusive bounds starting at 1, contiguous; only the last may be open. Gaps/overlaps are rejected.
No automatic discounts; every line is itemised."""

TYPES = ("flat", "per_unit", "time", "graduated", "volume", "pct_cap", "package", "free")
PERIODS = ("hour", "day", "week", "month")

class SlabError(ValueError): pass

def _amt(x, what="amount") -> int:
    if not isinstance(x, int) or isinstance(x, bool) or x < 0 or x > 100_000_000: raise SlabError(f"{what} must be whole paise 0–₹10,00,000")
    return x

def _tiers(tiers) -> list[dict]:
    if not isinstance(tiers, list) or not 1 <= len(tiers) <= 20: raise SlabError("1–20 tiers")
    exp = 1
    for n, t in enumerate(tiers):
        if not isinstance(t, dict) or t.get("from") != exp: raise SlabError(f"tier {n + 1}: gap or overlap at {exp}")
        hi = t.get("to"); _amt(t.get("unit"), f"tier {n + 1} unit")
        if hi is None:
            if n != len(tiers) - 1: raise SlabError("only the last tier may be open-ended")
        elif not isinstance(hi, int) or hi < t["from"]: raise SlabError(f"tier {n + 1}: to < from")
        exp = (hi or 0) + 1
    return tiers

def validate(s: dict, depth: int = 0) -> dict:
    if not isinstance(s, dict) or s.get("type") not in TYPES: raise SlabError(f"type must be one of {', '.join(TYPES)}")
    t = s["type"]
    if t == "flat": _amt(s.get("amount"))
    elif t == "per_unit": _amt(s.get("unit"), "unit")
    elif t == "time":
        _amt(s.get("unit"), "unit")
        if s.get("per") not in PERIODS: raise SlabError(f"per must be one of {', '.join(PERIODS)}")
    elif t in ("graduated", "volume"): _tiers(s.get("tiers"))
    elif t == "pct_cap":
        b = s.get("bps")
        if not isinstance(b, int) or not 0 <= b <= 10_000: raise SlabError("bps 0–10000")
        _amt(s.get("cap"), "cap"); lo = _amt(s.get("min", 0), "min")
        if lo > s["cap"]: raise SlabError("min must be ≤ cap")
    elif t == "package":
        ps = s.get("packs")
        if not isinstance(ps, list) or not 1 <= len(ps) <= 20: raise SlabError("1–20 packs")
        qs = [p.get("qty") for p in ps]
        if any(not isinstance(q, int) or q < 1 for q in qs) or len(set(qs)) != len(qs): raise SlabError("pack sizes must be distinct whole numbers ≥ 1")
        for p in ps: _amt(p.get("amount"))
    elif t == "free":
        if depth: raise SlabError("free allowance can't be nested")
        if not isinstance(s.get("free"), int) or s["free"] < 0: raise SlabError("free must be a whole number ≥ 0")
        validate(s.get("then"), depth + 1)
        if s["then"]["type"] in ("flat", "package", "pct_cap"): raise SlabError("free allowance applies to per-unit, time, graduated or volume slabs")
    return s

def compute(s: dict, qty: int) -> dict:
    validate(s)
    if not isinstance(qty, int) or qty < 1: raise SlabError("qty must be ≥ 1")
    t = s["type"]; lines: list[dict] = []
    if t == "flat": lines = [{"label": "flat", "qty": qty, "amount": s["amount"]}]
    elif t in ("per_unit", "time"): lines = [{"label": f"per {s.get('per', 'unit')}", "qty": qty, "unit": s["unit"], "amount": qty * s["unit"]}]
    elif t == "graduated":
        left = qty
        for tr in s["tiers"]:
            hi = tr.get("to"); take = left if hi is None else min(left, hi - tr["from"] + 1)
            if take > 0: lines.append({"from": tr["from"], "to": hi, "qty": take, "unit": tr["unit"], "amount": take * tr["unit"]}); left -= take
        if left: raise SlabError("quantity exceeds the last tier")
    elif t == "volume":
        tr = next((x for x in s["tiers"] if x["from"] <= qty and (x.get("to") is None or qty <= x["to"])), None)
        if not tr: raise SlabError("quantity exceeds the last tier")
        lines = [{"from": tr["from"], "to": tr.get("to"), "qty": qty, "unit": tr["unit"], "amount": qty * tr["unit"]}]
    elif t == "pct_cap":
        raw = qty * s["bps"] // 10_000; amt = max(s.get("min", 0), min(raw, s["cap"]))
        lines = [{"label": f"{s['bps'] / 100:g}% of ₹{qty / 100:,.2f}", "base": qty, "raw": raw, "amount": amt, "capped": raw > s["cap"]}]
    elif t == "package":
        p = next((p for p in s["packs"] if p["qty"] == qty), None)
        if not p: raise SlabError(f"sold in packs of {', '.join(str(x['qty']) for x in s['packs'])} only")
        lines = [{"label": f"pack of {qty}", "qty": qty, "amount": p["amount"]}]
    elif t == "free":
        f = min(qty, s["free"])
        if f: lines.append({"label": "free allowance", "qty": f, "amount": 0})
        if qty > f:
            rest = compute(s["then"], qty - f)
            lines += rest["lines"]
    return {"type": t, "qty": qty, "lines": lines, "total": sum(x["amount"] for x in lines)}

def unit_amounts(s: dict) -> list[int]:
    """Every unit-level price a slab can charge (for approved-range checks)."""
    t = s["type"]
    if t in ("per_unit", "time"): return [s["unit"]]
    if t in ("graduated", "volume"): return [x["unit"] for x in s["tiers"]]
    if t == "free": return unit_amounts(s["then"])
    if t == "flat": return [s["amount"]]
    if t == "package": return [p["amount"] for p in s["packs"]]
    return [s["cap"]]
