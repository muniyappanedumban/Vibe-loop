"""One watermark service (owner spec 28 Nov §5). Paid files (#174) and Glow media downloads use the same label.

The label is a visible overlay text the app draws (and the render worker burns in once §4 variants land). It
discourages re-sharing; it cannot stop a determined copier, and the app says so. Never contains private data:
public handles + a short reference only."""

KEYS = ("burnedWatermark", "mediaDownloads")


def _plain_for_everyone(db) -> bool:
    """No layer but the base, no person, hold, mode, rollout or per-person toggle mentions either key: then every downloader gets the
    burned copy (wm_copy.py asks per downloader). Anything narrower, even an ON, keeps the watermark-free SKU closed."""
    from sqlalchemy import select, or_
    from . import models as M, feature_registry as F
    from .config_resolver import layers, USER_NS
    for name, layer in layers(db).items():
        if name != "base" and any(k in ((layer or {}).get("features") or {}) for k in KEYS): return False
    for d in (F.holds(db), F.rollouts(db), F.modes(db), F.user_toggles(db)):
        if any(k in (d or {}) for k in KEYS): return False
    has = or_(*[M.KV.value[("features", k)].as_string().is_not(None) for k in KEYS])
    return db.scalar(select(M.KV.key).where(M.KV.ns == USER_NS, has).limit(1)) is None


def burned_in(db=None) -> bool:
    """True only while burnedWatermark (and its parent mediaDownloads) is plainly ON for everyone: wm_copy.py then burns the mark into
    every free download. Otherwise the "watermark" is, for someone, only a label the app draws, so a watermark-free unlock would sell
    them the same file: its SKU cannot go live. Going live still needs payments on, which only the owner can switch."""
    from .realtime import feature
    def ask(s): return feature(s, None, "burnedWatermark") is True and _plain_for_everyone(s)
    if db is not None: return ask(db)
    from .db import SessionLocal
    with SessionLocal() as s: return ask(s)

NOTE = "Shown on the file to discourage re-sharing; it can't stop a determined copier."

def label(author_handle: str, viewer_handle: str, ref: str) -> str:
    return f"{author_handle} · VibeLoop · saved by {viewer_handle} · {ref}"[:120]
