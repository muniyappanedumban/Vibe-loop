"""A spreadsheet runs a cell that starts like a formula. Names, towns and notes are typed by people, so such a cell gets a ' in front; numbers stay numbers, but not one with a plus: that is a phone number."""
def _num(v: str) -> bool:
    """A plain number like -12, 3.5 or -4%: a straight scan, no regex (CodeQL polynomial-redos)."""
    t = v[1:] if v[:1] == "-" else v
    if t.endswith("%"): t = t[:-1]
    whole, dot, frac = t.partition(".")
    return whole.isdigit() and whole.isascii() and (not dot or (frac.isdigit() and frac.isascii()))

def cell(v): return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") and not _num(v) else v
def row(r) -> list: return [cell(v) for v in r]
