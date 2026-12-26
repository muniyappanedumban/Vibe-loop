"""What apps are given of Post.edit and of a render job: the fields a player or editor reads, and nothing else (test_post_edit_fields)."""
from typing import Any

# A new field is not sent until it is listed here. Every VideoEdit field must be.
EDIT_FIELDS = ("trimStart", "trimEnd", "speed", "captions", "coverAt", "denoise", "loudness", "voice", "rendered", "render", "poster", "duetOf", "duetLayout", "duetSync", "recipe", "next", "bright", "contrast", "saturation", "rotate", "quality", "noise", "eq", "picture", "volume")


def edit_json(edit: Any, duet_src: str | None = None, trust_auto: bool = True, lens: str | None = None, looks: bool = False) -> dict | None:
    """duet_src: the other clip as its post shows it now; sent only until the duet has its own file (apps play the two side by side)."""
    if not isinstance(edit, dict): return None
    out = {k: edit[k] for k in EDIT_FIELDS if k in edit}
    if "next" in out: out["next"] = True   # what_next.py: the choices themselves are asked for, with who may see them
    if "recipe" in out:   # looks: features.lookRecipes for the viewer
        from .look_recipe import clean
        rec = clean(out.pop("recipe"), lens) if looks else out.pop("recipe") and None
        if rec: out["recipe"] = rec
        if not out: return None   # a photo's edit holds nothing else
    if out.get("captions"):
        from .caption_range import served
        out["captions"] = served(edit, trust_auto)
    if duet_src and edit.get("duetOf") and not edit.get("rendered"): out["duetMediaUrl"] = duet_src
    return out


def job_json(job: Any) -> dict:
    """A render job for its author and for ops: state and result, without the input files."""
    v = dict(job or {}); [v.pop(k, None) for k in ("src", "timeline", "was")]
    if isinstance(v.get("duet"), dict): v["duet"] = {k: x for k, x in v["duet"].items() if k != "other"}
    return v


def media_json(items: Any) -> list:
    """Post.media items: everything except a pointer to the input file (other fields are open-ended: variants, sizes, alt)."""
    return [{k: v for k, v in m.items() if k not in ("source", "src", "original")} if isinstance(m, dict) else m for m in items or []]
