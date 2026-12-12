"""R82 (owner, 2 Dec): ad prices by place and ad platform fees, set by the owner in Admin → Ads pricing; the quote and the charge
use the same function, so what an advertiser is quoted is what they pay.
Policy keys (PUT /admin/ads/policy, finance, audited):
  placeRates: [{id, name, states:[2-letter codes], districts:["TN:coimbatore"], pins:["600001"], cpmRate (paise per 1,000)}]   at least one place; empty = one rate for all India (cpmRate)
  fees:       [{id, name, bps (1 = 0.01%)}]                                      empty = no platform fee
  allIndiaUsesHighest: bool (default false) — all-India campaigns pay the highest place rate instead of the base rate (owner's choice)
Each place a campaign targets has the price of the most exact rate that names it: its PIN, else its district, else its state. The campaign pays the HIGHEST
of them (all-India campaigns: the base cpmRate, or the top place rate), plus each fee
as a share of that rate. It is locked when staff approve the campaign (routes_advertisers.review).
  adjust (owner 12 Dec, all optional; empty = today's price):
    {surface: {hush|glow|both: {on, bps}}, spots: {<placement>: {on, bps}}, targeting: {<targeting key>: {on, bps}},
     accountType: {general|professional|organisation|verified: {on, bps}}}
  bps 10000 = no change, 12000 = +20 %, 8000 = a 20 % discount. on: false closes that choice (the quote says so; create refuses it).
  Each choice that applies multiplies the place rate before the fees, so the quote and the charge stay the same."""
import re
from fastapi import HTTPException

ID = re.compile(r"^[a-z0-9-]{2,30}$")
PLACES = {"pins": (r"[1-9]\d{5}", "6-digit PIN codes"), "districts": (r"[A-Z]{2}:[a-z0-9-]{1,80}", 'like "TN:coimbatore"'), "states": (r"[A-Z]{2}", "2-letter codes")}


def check(key: str, v, db=None) -> list:
    if not isinstance(v, list) or len(v) > 50: raise HTTPException(400, f"{key}: a list of at most 50")
    seen = set()
    for x in v:
        if not isinstance(x, dict) or not ID.match(str(x.get("id", ""))) or x["id"] in seen: raise HTTPException(400, f"{key}: each needs a unique id (a-z, 0-9, -)")
        seen.add(x["id"])
        if not isinstance(x.get("name"), str) or not 2 <= len(x["name"]) <= 60: raise HTTPException(400, f"{key}: name 2–60 characters")
        if key == "placeRates":
            if set(x) - {"id", "name", "states", "districts", "pins", "cpmRate"}: raise HTTPException(400, "placeRates: {id, name, states, districts, pins, cpmRate}")
            for k, (form, say) in PLACES.items():
                l = x.get(k, [])
                if not isinstance(l, list) or len(l) > 2000 or any(not isinstance(s, str) or not re.fullmatch(form, s) for s in l): raise HTTPException(400, f"placeRates: {k} are {say}")
            if not any(x.get(k) for k in PLACES): raise HTTPException(400, "placeRates: name at least one state, district or PIN")
            r = x.get("cpmRate")
            if not isinstance(r, int) or isinstance(r, bool) or not 100 <= r <= 10_000_000: raise HTTPException(400, "placeRates: cpmRate ₹1–₹1,00,000 per 1,000")
        else:
            if set(x) - {"id", "name", "bps", "places"}: raise HTTPException(400, "fees: {id, name, bps, places}")
            if x.get("places") is not None:      # C41: a fee for named places only (same forms as a place price); no places key = all India, as before
                pl = x["places"]
                if not isinstance(pl, dict) or set(pl) - set(PLACES) or any(not isinstance(l, list) for l in pl.values()):
                    raise HTTPException(400, "fees: places are {states: [TN], districts: [TN:coimbatore], pins: [641001]}")
                # vibeloop8: case is normalised (tn -> TN, tn:coimbatore -> TN:coimbatore), never refused for it
                pl = {"states": [z.upper() for z in pl.get("states") or [] if isinstance(z, str)],
                      "districts": [(z[:2].upper() + ":" + z[3:].lower()) if isinstance(z, str) and z[2:3] == ":" else z for z in pl.get("districts") or []],
                      "pins": list(pl.get("pins") or [])}
                if any(not isinstance(l, list) or len(l) > 2000 or any(not isinstance(z, str) or not re.fullmatch(PLACES[k][0], z) for z in l) for k, l in pl.items()):
                    raise HTTPException(400, "fees: places are {states: [TN], districts: [TN:coimbatore], pins: [641001]}")
                x["places"] = {k: l for k, l in pl.items() if l} or None
                if x["places"] is None:      # vibeloop8: a places box with nothing readable is refused, never saved as all India
                    raise HTTPException(400, "fees: name at least one place (state TN, district TN:coimbatore or PIN 641001), or leave places out for all India")
            if db is not None and x.get("places"):      # geo's own check (geo_india.set_region): state, district and PIN must exist
                _geo_places(db, x["places"])
            b = x.get("bps")
            if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b <= 5000: raise HTTPException(400, "fees: bps 0–5000 (0–50%)")
    if key == "fees" and sum(x["bps"] for x in v) > 5000: raise HTTPException(400, "fees: together at most 50%")
    return v


def _geo_places(db, pl: dict) -> None:
    """A fee's places must be geo ids: each state a geo state, each district a geo district under that state, each PIN a geo PIN. A name is not enough (Aurangabad is in two states)."""
    from .geo_india import GeoDistrict, GeoPin, GeoState, ensure_seed
    ensure_seed(db)      # as set_region does: valid ids are never refused on an unseeded database
    for s in pl.get("states") or []:
        if db.get(GeoState, s) is None: raise HTTPException(400, f"fees: unknown state {s}")
    for d in pl.get("districts") or []:
        row = db.get(GeoDistrict, d)
        if row is None or row.state_code != d[:2]: raise HTTPException(400, f"fees: unknown district {d} (use the STATE:district id from the location list)")
    for p in pl.get("pins") or []:
        if db.get(GeoPin, p) is None: raise HTTPException(400, f"fees: unknown PIN {p}")


def unknown_places(db, fees: list) -> list[dict]:
    """Read-only (vibeloop1, vibeloop3): saved fees whose places are not geo ids, with the reason. Nothing is rewritten; the owner or an admin fixes them."""
    out = []
    for f in fees or []:
        if not isinstance(f, dict) or not f.get("places"): continue
        try: _geo_places(db, f["places"])
        except HTTPException as e: out.append({"id": f.get("id"), "name": f.get("name"), "why": e.detail})
    return out


def chains(targeting: dict | None, db=None) -> list[list[tuple[str, str]]]:
    """Every place the campaign targets, each from the most exact level up. db: to find a PIN's district and state (one that isn't in the PIN list has neither)."""
    z = (targeting or {}).get("zone") or {}; l = lambda k: [s for s in (z.get(k) or []) if isinstance(s, str)]  # noqa: E731
    up = lambda d: [("districts", d), ("states", d[:2].upper())]  # noqa: E731
    out = [[("states", s.upper())] for s in l("states")] + [up(d) for d in l("districts")]
    if pins := l("pins"):
        from sqlalchemy import select
        from .geo_india import GeoPin
        of = {p.pin: p for p in db.scalars(select(GeoPin).where(GeoPin.pin.in_(pins)))} if db is not None else {}
        out += [[("pins", p), *([("districts", of[p].district_id), ("states", of[p].state_code)] if p in of else [])] for p in pins]
    return out


HUSH_SPOTS = ("hush_inbox", "hush_moods", "hush_channels", "hush_directory")
ADJ_GROUPS = ("surface", "spots", "targeting", "accountType")

def surface_of(placements) -> str | None:
    """Hush only, Glow only, or both, read from the campaign's placements."""
    pl = set(placements or [])
    if not pl: return None
    h = bool(pl & set(HUSH_SPOTS)); g = bool(pl - set(HUSH_SPOTS))
    return "both" if h and g else "hush" if h else "glow"

def account_types(db, u) -> list[str]:
    """The account types a price can depend on: the person's account mode, and verified when they are."""
    if db is None or u is None: return []
    from .routes_account_mode import account_mode
    out = [account_mode(db, u)]
    if getattr(u, "verified", False): out.append("verified")
    return out

def check_adjust(v) -> dict:
    if not isinstance(v, dict) or set(v) - set(ADJ_GROUPS): raise HTTPException(400, f"adjust: groups are {', '.join(ADJ_GROUPS)}")
    for g, m in v.items():
        if not isinstance(m, dict) or len(m) > 60: raise HTTPException(400, f"adjust.{g}: a map of at most 60")
        for k, x in m.items():
            if not re.fullmatch(r"[a-zA-Z_]{2,30}", str(k)) or not isinstance(x, dict) or set(x) - {"on", "bps"}: raise HTTPException(400, f"adjust.{g}.{k}: {{on, bps}}")
            if not isinstance(x.get("on", True), bool): raise HTTPException(400, f"adjust.{g}.{k}.on: true or false")
            b = x.get("bps", 10000)
            if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b <= 100000: raise HTTPException(400, f"adjust.{g}.{k}.bps: 0 to 100000 (10000 = no change)")
    return v

def adjustments(pol: dict, targeting: dict | None, placements=None, acct: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """The adjustments that apply ([{group, key, bps}]) and the choices the admin closed (words for the advertiser)."""
    adj = pol.get("adjust") or {}; t = targeting or {}; got: list[dict] = []; closed: list[str] = []
    picks = {"surface": [surface_of(placements)] if placements else [], "spots": list(dict.fromkeys(placements or [])),
             "targeting": [k for k, v in t.items() if v not in (None, [], {}, "")], "accountType": list(acct or [])}
    for g in ADJ_GROUPS:
        for k in picks[g]:
            x = (adj.get(g) or {}).get(k)
            if not x: continue
            if x.get("on") is False: closed.append({"surface": "Ads in ", "spots": "The ad spot ", "targeting": "Targeting by ", "accountType": "Ads from a "}[g] + k + (" account" if g == "accountType" else "") + " is switched off right now")
            elif int(x.get("bps", 10000)) != 10000: got.append({"group": g, "key": k, "bps": int(x.get("bps", 10000))})
    return got, closed

def price(pol: dict, targeting: dict | None, db=None, placements=None, acct: list[str] | None = None) -> dict:
    """{base, slab, fees:[{id,name,bps,amount}], cpm} — cpm is what is charged per 1,000."""
    base, slab = int(pol.get("cpmRate") or 0), None
    top: dict = {}                                                               # (level, place): its highest rate
    for r in pol.get("placeRates") or []:
        for k in PLACES:
            for s in r.get(k) or []:
                if (k, s) not in top or r["cpmRate"] > top[k, s]["cpmRate"]: top[k, s] = r
    at = chains(targeting, db) if top else []
    for c in at:
        r = next((top[p] for p in c if p in top), None)
        if r and (slab is None or r["cpmRate"] > slab["cpmRate"]): slab = r
    if not at and pol.get("allIndiaUsesHighest") and pol.get("placeRates"):   # owner's choice: all-India pays the top place rate
        slab = max(pol["placeRates"], key=lambda r: r["cpmRate"]); slab = {**slab, "name": f"All India ({slab['name']} rate)"}
    if slab: base = int(slab["cpmRate"])
    adj, closed = adjustments(pol, targeting, placements, acct)
    for a in adj: base = base * a["bps"] // 10000
    located = {(k, z) for c in chains(targeting, db) for k, z in c} if any((f.get("places") or None) for f in (pol.get("fees") or [])) else set()
    def applies(f) -> bool:      # C41: a fee with places needs the campaign to target one of them (or an area inside it); all-India campaigns don't pay it
        if not f.get("places"): return True
        return any((k, z) in located for k in PLACES for z in (f["places"].get(k) or []))
    fees = [{"id": f["id"], "name": f["name"], "bps": f["bps"], "amount": base * f["bps"] // 10000} for f in (pol.get("fees") or []) if applies(f)]
    return {"base": base, "slab": {"id": slab["id"], "name": slab["name"]} if slab else None, "fees": fees, "cpm": base + sum(f["amount"] for f in fees),
            "adjust": adj, "closed": closed, "surface": surface_of(placements)}
