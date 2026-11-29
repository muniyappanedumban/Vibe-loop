"""One state, two codes. The location list says TG / OD; the app and older data say TS / OR. Both stay valid in storage (district and
PIN rows are keyed on the stored code), so anything that MATCHES states compares through here."""
PAIRS = {"TG": "TS", "TS": "TG", "OR": "OD", "OD": "OR"}


def codes(state: str | None) -> set[str]:
    s = (state or "").strip().upper()
    return {s, PAIRS[s]} if s in PAIRS else ({s} if s else set())


def hit(state: str | None, allowed) -> bool:
    """Is this state in the list (include or exclude), under either of its codes?"""
    return bool(codes(state) & {str(x).upper() for x in allowed or []})


def district_hit(state: str | None, district: str | None, allowed) -> bool:
    """Is this district in the list, as a plain name or as "STATE:name" under either of the state's codes?"""
    d = str(district or "").strip().lower()
    return bool(d) and bool(({d} | {f"{c.lower()}:{d}" for c in codes(state)}) & {str(x).strip().lower() for x in allowed or []})
