"""R114 port of e30bf3acc + 7739831b9 (vibeloop2). Groups of people that are too small to be shown. One rule for every place that counts people by place: a row is shown only if every column in it is FLOOR or more, a hidden row can't be
worked out from its siblings and their total, values are rounded, and a total is the sum of what is shown."""
FLOOR, STEP = 50, 10

def folded(counts: dict, floor: int | None = None) -> dict:
    """{key: people} → the groups that may be shown, rounded, and the rest together as "other" (only when that is big enough itself, so that it can't be one person)."""
    f = FLOOR if floor is None else floor; big = {k: n for k, n in counts.items() if k and k != "unknown" and n >= f}; rest = sum(counts.values()) - sum(big.values())
    if 0 < rest < f and big: rest += big.pop(min(big, key=lambda k: (big[k], str(k))))
    return {**{k: rounded(n) for k, n in big.items()}, **({"other": rounded(rest)} if rest >= f else {})}

def rounded(n: int) -> int: return (n + STEP // 2) // STEP * STEP

def hide(rows: dict, floor: int | None = None) -> dict:
    """{key: {column: n}} → the same with rounded numbers, or None for a hidden row. One hidden row alone is one subtraction away: the smallest shown one goes with it."""
    floor = FLOOR if floor is None else floor
    bad = {k for k, v in rows.items() if any(0 < n < floor for n in v.values()) or 0 < sum(v.values()) < floor}
    if len(bad) == 1 and (rest := sorted((sum(v.values()), k) for k, v in rows.items() if k not in bad and sum(v.values()))): bad.add(rest[0][1])
    return {k: None if k in bad else {c: rounded(n) for c, n in v.items()} for k, v in rows.items()}

def total(shown: dict) -> dict:
    out: dict = {}
    for v in shown.values():
        for c, n in (v or {}).items(): out[c] = out.get(c, 0) + n
    return out
