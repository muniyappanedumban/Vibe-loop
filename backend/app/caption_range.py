"""Captions belong to the part of a video that is kept. Pure, so every edge is tested without a database.
A caption without `until` stays on screen until the next one, so the last typed one before the start is still showing when the kept part
begins and stays (moved to the start). An automatic one is a transcript: it stays only when all of its words are inside."""
SLACK = 0.3   # whisper's segment edges are not exact


def _num(x, d=0.0) -> float:
    try: v = float(x)
    except (TypeError, ValueError): return d
    return v if v == v and abs(v) != float("inf") else d


def keep(caps, start=0, end=0, speed=1, shift: bool = False) -> list:
    """The captions of [start, end] (end 0 = to the end), in order. shift: times of the rendered clip instead of the source."""
    start, end, speed = max(0.0, _num(start)), _num(end), _num(speed, 1.0) or 1.0
    end = end if end > start else 0.0
    caps = sorted((c for c in caps or [] if isinstance(c, dict)), key=lambda c: _num(c.get("at")))
    typed = [c for c in caps if not c.get("auto")]
    showing = None   # the typed caption on screen when the kept part begins
    for c in typed:
        if _num(c.get("at")) <= start and not (c.get("until") is not None and _num(c["until"]) <= start): showing = c
    out = []
    for c in caps:
        at, until = _num(c.get("at")), c.get("until")
        if c.get("auto"):
            fin = _num(until, at) if until is not None else None
            if at < start - SLACK or (end and (at >= end or fin is None or fin > end + SLACK)): continue
        elif at <= start and c is not showing: continue
        elif end and at >= end: continue
        n = dict(c); n["at"] = max(at, start)
        if until is not None: n["until"] = min(_num(until), end) if end else _num(until)
        if shift:
            n["at"] = round((n["at"] - start) / speed, 2)
            if until is not None: n["until"] = round(max(0.0, n["until"] - start) / speed, 2)
        out.append(n)
    return out


def served(edit, trust_auto: bool = True) -> list:
    """What viewers get: stored captions limited to the kept part. Nothing stored is changed.
    trust_auto False: the automatic captions were made from another file than the one shown, so they are left out."""
    caps = [c for c in (edit.get("captions") or []) if isinstance(c, dict)]
    if not trust_auto: caps = [c for c in caps if not c.get("auto")]
    return keep(caps, edit.get("trimStart"), edit.get("trimEnd"))


def auto_from_shown(job, shown_url, src_sec, shown_sec) -> bool:
    """Were a rendered post's automatic captions made for what is shown? Yes if made by the code that limits them, from the shown file
    itself, or from a source of the same length (nothing cut, same speed). Unknown lengths count as no: the author can make them again."""
    job = job or {}
    if job.get("kept") or (job.get("src") and job["src"] == shown_url): return True
    return bool(src_sec and shown_sec) and abs(_num(src_sec) - _num(shown_sec)) <= 0.5
