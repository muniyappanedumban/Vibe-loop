"""One watermark service (owner spec 28 Nov §5). Paid files (#174) and Glow media downloads use the same label.

The label is a visible overlay text the app draws (and the render worker burns in once §4 variants land). It
discourages re-sharing; it cannot stop a determined copier, and the app says so. Never contains private data:
public handles + a short reference only."""

def burned_in(db=None) -> bool:
    """True only while the global switch burnedWatermark is on (wm_copy.py burns the mark into the free download). While it is off,
    the "watermark" is only a label the app draws, so a watermark-free unlock would sell the same file: its SKU cannot go live.
    Going live still needs payments on, which only the owner can switch."""
    from .realtime import feature
    if db is not None: return bool(feature(db, None, "burnedWatermark"))
    from .db import SessionLocal
    with SessionLocal() as s: return bool(feature(s, None, "burnedWatermark"))

NOTE = "Shown on the file to discourage re-sharing; it can't stop a determined copier."

def label(author_handle: str, viewer_handle: str, ref: str) -> str:
    return f"{author_handle} · VibeLoop · saved by {viewer_handle} · {ref}"[:120]
