"""Effects baked into a video Drop by the render worker after the trim/speed pass (green screen, slow magic).
They share one base: edit.fxBase = the video before the FIRST effect, so every re-render starts from it and no effect is applied twice."""
from . import models as M

EFFECTS = ("greenScreen", "slowMagic")


def set_effect(db, p: M.Post, u: M.User, key: str, value: dict) -> bool:
    """Store one effect and queue a render from the shared base. False when the render worker is OFF (nothing changes then)."""
    from . import render
    base = (p.edit or {}).get("fxBase") or p.media_url
    before = dict(p.edit or {})
    p.edit = {**before, "fxBase": base, key: value}
    if render.enqueue(db, p, u, src=base): return True
    p.edit = before; return False


def drop_effect(db, p: M.Post, u: M.User, key: str):
    """Take one effect off. If others stay, re-render them from the base; if none stay, go back to the base video."""
    from . import render
    base = (p.edit or {}).get("fxBase")
    rest = {k: v for k, v in (p.edit or {}).items() if k != key}
    if not any(k in rest for k in EFFECTS): rest.pop("fxBase", None)
    p.edit = rest
    if base and base != p.media_url and not render.enqueue(db, p, u, src=base) and "fxBase" not in rest:   # worker OFF: show the base as it is
        p.media_url = base; p.media = [{**m, "url": base} if i == 0 else m for i, m in enumerate(p.media or [{"url": base, "kind": "video"}])]
