"""R82 (owner, 2 Dec): ad prices by place and ad platform fees, set by the owner in Admin → Ads pricing; the quote and the charge
use the same function, so what an advertiser is quoted is what they pay.
Policy keys (PUT /admin/ads/policy, finance, audited):
  placeRates: [{id, name, states:[2-letter codes], cpmRate (paise per 1,000)}]   empty = one rate for all India (cpmRate)
  fees:       [{id, name, bps (1 = 0.01%)}]                                      empty = no platform fee
  allIndiaUsesHighest: bool (default false) — all-India campaigns pay the highest place rate instead of the base rate (owner's choice)
A campaign's rate is the HIGHEST place rate among the states it targets (all-India campaigns: the base cpmRate, or the top place rate), plus each fee
as a share of that rate. It is locked when staff approve the campaign (routes_advertisers.review)."""
import re
from fastapi import HTTPException

ID = re.compile(r"^[a-z0-9-]{2,30}$")


def check(key: str, v) -> list:
    if not isinstance(v, list) or len(v) > 50: raise HTTPException(400, f"{key}: a list of at most 50")
    seen = set()
    for x in v:
        if not isinstance(x, dict) or not ID.match(str(x.get("id", ""))) or x["id"] in seen: raise HTTPException(400, f"{key}: each needs a unique id (a-z, 0-9, -)")
        seen.add(x["id"])
        if not isinstance(x.get("name"), str) or not 2 <= len(x["name"]) <= 60: raise HTTPException(400, f"{key}: name 2–60 characters")
        if key == "placeRates":
            if set(x) - {"id", "name", "states", "cpmRate"}: raise HTTPException(400, "placeRates: {id, name, states, cpmRate}")
            st = x.get("states")
            if not isinstance(st, list) or not st or any(not isinstance(s, str) or not re.fullmatch(r"[A-Z]{2}", s) for s in st): raise HTTPException(400, "placeRates: states are 2-letter codes")
            r = x.get("cpmRate")
            if not isinstance(r, int) or isinstance(r, bool) or not 100 <= r <= 10_000_000: raise HTTPException(400, "placeRates: cpmRate ₹1–₹1,00,000 per 1,000")
        else:
            if set(x) - {"id", "name", "bps"}: raise HTTPException(400, "fees: {id, name, bps}")
            b = x.get("bps")
            if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b <= 5000: raise HTTPException(400, "fees: bps 0–5000 (0–50%)")
    if key == "fees" and sum(x["bps"] for x in v) > 5000: raise HTTPException(400, "fees: together at most 50%")
    return v


def states_of(targeting: dict | None) -> list[str]:
    z = (targeting or {}).get("zone") or {}
    return [s.upper() for s in (z.get("states") or []) if isinstance(s, str)]


def price(pol: dict, targeting: dict | None) -> dict:
    """{base, slab, fees:[{id,name,bps,amount}], cpm} — cpm is what is charged per 1,000."""
    base, slab = int(pol.get("cpmRate") or 0), None
    st = set(states_of(targeting))
    for r in pol.get("placeRates") or []:
        if st & set(r["states"]) and (slab is None or r["cpmRate"] > slab["cpmRate"]): slab = r
    if not st and pol.get("allIndiaUsesHighest") and pol.get("placeRates"):   # owner's choice: all-India pays the top place rate
        slab = max(pol["placeRates"], key=lambda r: r["cpmRate"]); slab = {**slab, "name": f"All India ({slab['name']} rate)"}
    if slab: base = int(slab["cpmRate"])
    fees = [{"id": f["id"], "name": f["name"], "bps": f["bps"], "amount": base * f["bps"] // 10000} for f in (pol.get("fees") or [])]
    return {"base": base, "slab": {"id": slab["id"], "name": slab["name"]} if slab else None, "fees": fees, "cpm": base + sum(f["amount"] for f in fees)}
