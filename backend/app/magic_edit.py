"""Magic Edit (owner approved the preview, 13 Dec): clean up and resize your own photos and videos. features.magicEdit and one switch per tool, all OFF.

  GET  /media/magic-edit/tools?use=post|blink|chat|ads     what this person may use here, and how many are left today
  POST /media/magic-edit/find-text {url, use}          where words are in a photo (boxes 0..1); nothing is kept
  POST /media/magic-edit/clean {url, tool, boxes, strokes, own, use}
       tool erase | textRemove | ownMark. A photo: the new photo at once. A video: fixed boxes, done by the Studio queue (a job id comes back).
  POST /media/magic-edit/sizes {url, sizes, fill, colour, use}    one new file per size; "blur" and "colour" never cut the picture
  POST /media/magic-edit/fix-text {text, lang, use}    spelling of the person's own words, by our own language model; without one it says so
  POST /media/magic-edit/bake {url, layers, sizes, fill, colour, title, use}   the words, drawings and icons put into the photo itself (Hush photos, ads),
       in one or several shapes; with use=ads the results are in the advertiser's creative library
  GET  /media/magic-edit/price?tool=&n=&use=           what n more cost now (nothing while the day's count isn't used up)
  GET/PUT /admin/magic-edit {tools: {tool: {posts, blinks, chat, videos, ads, perDay}}, sell: {plan: a|b|c}}   limits and which plans may buy more; the
       on/off, per-person, per-plan and per-plan-count rules are the Feature Center's
  GET/PUT /admin/magic-edit/people/{handle} {free, perDay}                one person: free of limits and prices, or another daily count

Money: staff and people the admin made free are never limited or charged. Over the day's count, a person whose plan is in `sell` may pay for more from
their prepaid service credits, at the price book's line (magic.extra_edit_<a|b|c>, or _ads for businesses; fixed or slab, by the month's extra edits).
Those lines start OFF, so nobody pays until two people publish a price. The amount is held first, taken when the edit is done and given back when it fails.

Rules: only the person's own upload, never a view-once one; the original file is never changed. Taking out words or a mark needs the person to say the
media is theirs (audited), and a picture another person already has in a public post of theirs is refused: their name stays on their work.
The filling is classical (OpenCV Telea), not AI: good on water, sky and walls, smudged on busy backgrounds; nothing leaves the server.
picture and change (pictures from words) have no engine: the owner has not approved a paid server, so they answer "waiting" and make nothing."""
import logging, math, os, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, render
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .layers import Sticker

router = APIRouter(tags=["media"])
log = logging.getLogger("vibeloop.magic")
NS, USED, PERSON = "magicedit", "magicedit_day", "magicedit_person"
TOOLS = {"erase": "magicErase", "textRemove": "magicTextRemove", "textFix": "magicTextFix", "sizes": "magicSizes", "ownMark": "magicOwnMark", "filters": "magicFilters",
         "fonts": "magicFonts", "icons": "magicIcons", "ownFonts": "magicOwnFonts", "picture": "magicPicture", "change": "magicChange"}
WAITING = {"picture", "change"}      # no engine on this server
VIDEO_OK = {"erase", "textRemove", "ownMark", "sizes", "fonts", "icons", "ownFonts"}
COUNTED = {"erase", "textRemove", "textFix", "sizes", "ownMark", "filters", "fonts", "picture", "change"}      # fonts: only when words are put into a file
for _k in ("magicEdit", "magicErase", "magicTextRemove", "magicTextFix", "magicSizes", "magicOwnMark", "magicPicture", "magicChange"):
    BASE["features"].setdefault(_k, False)
    META[_k] = ("glow", "vibeloop3", "normal", [] if _k == "magicEdit" else ["magicEdit"])
PLACES = ("posts", "blinks", "chat", "videos", "ads")
DEFAULT = {t: {"posts": True, "blinks": True, "chat": t not in ("ownMark", "picture", "change"), "videos": t in VIDEO_OK, "ads": True,
               "perDay": {"textFix": 50, "fonts": 50, "ownMark": 10, "picture": 5, "change": 5}.get(t, 20)} for t in TOOLS}
USES = {"post": "posts", "blink": "blinks", "chat": "chat", "ads": "ads"}
SIZES = {"1:1": (1080, 1080), "4:5": (1080, 1350), "9:16": (1080, 1920), "16:9": (1920, 1080)}
MAX_SIDE, MAX_VIDEO_SEC = 4096, 180
Use = Literal["post", "blink", "chat", "ads"]
LINES = ("a", "b", "c")


def settings(db: Session) -> dict:
    r = db.get(M.KV, (NS, "tools")); v = (r.value if r else None) or {}
    return {t: {**d, **{k: x for k, x in (v.get(t) or {}).items() if k in d}} for t, d in DEFAULT.items()}


def _day() -> str:
    import datetime
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")


def _person(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (PERSON, uid)); return (r.value if r else None) or {}


def _cap(db: Session, u: M.User, tool: str, cfg: dict) -> int | None:
    """How many a day; None = no limit and no price (staff, and people the admin made free)."""
    from .feature_center import limit
    from .perms import is_staff
    mine = _person(db, u.id)
    if is_staff(u) or mine.get("free") is True: return None
    if mine.get("perDay") is not None: return mine["perDay"]
    n = limit(db, u, TOOLS[tool]); return cfg[tool]["perDay"] if n is None else n


def _month() -> str: return _day()[:7]


def _used(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (USED, uid)); v = (r.value if r else None) or {}
    return dict(v.get("n") or {}) if v.get("day") == _day() else {}


def open_for(db: Session, u: M.User, tool: str, use: str, cfg: dict | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "magicEdit") is True and feature(db, u, TOOLS[tool]) is True and (cfg or settings(db))[tool][USES[use]] is True


def gate(db: Session, u: M.User, tool: str, use: str) -> dict:
    cfg = settings(db)
    if not open_for(db, u, tool, use, cfg): raise HTTPException(404, "Not available")
    from .ai_stop import refuse; refuse(db)
    return cfg


def _line(db: Session, u: M.User, use: str) -> str | None:
    """The price-book line this person would pay by, if it is on sale."""
    from .config_resolver import plan_of
    from .price_book import PriceItem
    r = db.get(M.KV, (NS, "sell")); which = "ads" if use == "ads" else ((r.value if r else None) or {}).get(plan_of(db, u) or "free")
    if not which: return None
    i = db.get(PriceItem, f"magic.extra_edit_{which}"); return i.code if i and i.active and i.price > 0 else None


def _extra(db: Session, uid: str) -> int:
    r = db.get(M.KV, (USED, uid)); v = (r.value if r else None) or {}
    return int(v.get("extra") or 0) if v.get("month") == _month() else 0


def price_of(db: Session, u: M.User, use: str, n: int) -> int | None:
    """Paise for n more edits, after the extra ones already made this month; None = more can't be bought."""
    from .price_book import PriceItem, _where, by_pct, rule_for, slab_of
    from .slabs import SlabError, compute
    code = _line(db, u, use)
    if not code: return None
    r = rule_for(db, code, _where(db, u)); pct = r.get("pct") if r else None
    if r and pct is None and not r.get("slab"): return r["price"] * n
    if sl := (r or {}).get("slab") or slab_of(db, code):
        had = _extra(db, u.id)
        try: due = compute(sl, had + n)["total"] - (compute(sl, had)["total"] if had else 0); return due if pct is None else by_pct(due, pct)
        except SlabError: return None
    return (r["price"] if r else db.get(PriceItem, code).price) * n


def rupees(p: int) -> str: return f"₹{p / 100:,.2f}".removesuffix(".00")


def take(db: Session, u: M.User, tool: str, cfg: dict, use: str, n: int = 1, pay: int = 0) -> dict:
    """Counted (and paid for) under a lock before the work, so two taps at once can't pass the limit. → a receipt for done() or give_back()."""
    row = kv_lock(db, USED, u.id); v = dict(row.value or {}); used = dict(v.get("n") or {}) if v.get("day") == _day() else {}; had = used.get(tool, 0)
    cap = _cap(db, u, tool, cfg); over = 0 if cap is None else min(n, max(0, had + n - cap)); ref = None
    if over:
        cost = price_of(db, u, use, over)
        if cost is None: db.rollback(); raise HTTPException(429, f"Up to {cap} a day for this tool. You get more tomorrow")
        if cost > pay: db.rollback(); raise HTTPException(402, f"You've used today's {cap}. {over} more cost{'s' if over == 1 else ''} {rupees(cost)}")
        if cost:
            from . import service_credits as SC
            ref = "magic:" + secrets.token_hex(8); SC.reserve(db, u.id, cost, ref, f"{over} extra edit{'s' if over > 1 else ''}")
    ex = int(v.get("extra") or 0) if v.get("month") == _month() else 0
    row.value = {"day": _day(), "n": {**used, tool: had + n}, "month": _month(), "extra": ex + over}
    return {"tool": tool, "n": n, "over": over, "ref": ref, "day": _day(), "month": _month()}


def done(db: Session, uid: str, got: dict):
    if got.get("ref"):
        from . import service_credits as SC
        SC.capture(db, uid, got["ref"])


def give_back(db: Session, uid: str, got: dict):
    db.rollback(); row = kv_lock(db, USED, uid); v = dict(row.value or {}); n = dict(v.get("n") or {})
    if v.get("day") == got["day"]: n[got["tool"]] = max(0, n.get(got["tool"], 0) - got["n"])
    if v.get("month") == got["month"]: v["extra"] = max(0, int(v.get("extra") or 0) - got["over"])
    row.value = {**v, "n": n}
    if got.get("ref"):
        from . import service_credits as SC
        SC.release(db, uid, got["ref"])
    db.commit()


def settle_job(db: Session, job: dict):
    """A video edit has ended (studio_jobs): done = what was held is taken; failed = the count and the money come back. Once only."""
    r = db.get(M.KV, ("studiojob", job["id"]), with_for_update=True); got = r and r.value.get("receipt")
    if not got: db.rollback(); return
    owner, ok = r.value["owner"], r.value.get("status") == "done"; r.value = {**r.value, "receipt": None}
    if ok: done(db, owner, got); db.commit()
    else: db.commit(); give_back(db, owner, got)


def _own(db: Session, u: M.User, url: str) -> M.MediaFile:
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(404, "Choose a photo or video of yours")
    if mf.view_once or mf.kind not in ("image", "video"): raise HTTPException(400, "Choose a photo or video of yours")
    if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    return mf


@router.get("/media/magic-edit/tools")
def tools(use: Use = "post", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "magicEdit") is not True: raise HTTPException(404, "Not available")
    cfg, used = settings(db), _used(db, u.id); caps = {t: _cap(db, u, t, cfg) for t in TOOLS}; more = price_of(db, u, use, 1)
    return {"tools": {t: {"ready": t not in WAITING, "videos": cfg[t]["videos"] and t in VIDEO_OK, **({"left": None if caps[t] is None else max(0, caps[t] - used.get(t, 0)), "perDay": caps[t]} if t in COUNTED else {})}
                      for t in TOOLS if open_for(db, u, t, use, cfg)}, "sizes": list(SIZES), "maxVideoSec": MAX_VIDEO_SEC, "morePrice": more}


@router.get("/media/magic-edit/price")
def price(tool: str = Query(max_length=20), n: int = Query(1, ge=1, le=20), use: Use = "post", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if tool not in COUNTED: raise HTTPException(400, "Unknown tool")
    cfg = gate(db, u, tool, use); cap = _cap(db, u, tool, cfg); over = 0 if cap is None else min(n, max(0, _used(db, u.id).get(tool, 0) + n - cap))
    cost = price_of(db, u, use, over) if over else 0
    return {"over": over, "price": cost, "canBuy": cost is not None, "perDay": cap}


# ---------------- pictures ----------------
TURNS = {2: "FLIP_LEFT_RIGHT", 3: "ROTATE_180", 4: "FLIP_TOP_BOTTOM", 5: "TRANSPOSE", 6: "ROTATE_270", 7: "TRANSVERSE", 8: "ROTATE_90"}      # what a phone's turn note means

def size_of(path: str) -> tuple[int, int]:
    """(width, height) of the file itself, upright; only its first lines are read."""
    from PIL import Image
    from . import image_limits  # noqa: F401
    try:
        with Image.open(path) as im: w, h = im.size; return (h, w) if im.getexif().get(274, 1) in (5, 6, 7, 8) else (w, h)
    except Exception: raise HTTPException(422, "This photo can't be opened")

def _turned(a, how: str):
    import cv2
    if how in ("TRANSPOSE", "TRANSVERSE"): a = cv2.transpose(a); return a if how == "TRANSPOSE" else cv2.flip(a, -1)
    if how.startswith("FLIP"): return cv2.flip(a, 1 if how == "FLIP_LEFT_RIGHT" else 0)
    return cv2.rotate(a, {"ROTATE_180": cv2.ROTATE_180, "ROTATE_270": cv2.ROTATE_90_CLOCKWISE, "ROTATE_90": cv2.ROTATE_90_COUNTERCLOCKWISE}[how])      # Pillow counts against the clock

def load(path: str, side: int = MAX_SIDE, alpha: bool = False):
    """The picture upright (a phone's turn applied), at most `side`, as OpenCV's BGR; with alpha: BGRA when it has see-through parts. The file is open once (50 megapixels:
    200 MB) and everything else is done in strips, so no second or third copy of that size is ever there."""
    import cv2, numpy as np
    from PIL import Image
    from . import image_limits
    if image_limits.too_big(path): raise HTTPException(400, "This photo is too large")
    try:
        with Image.open(path) as im:
            turn = TURNS.get(im.getexif().get(274, 1)); want = "RGBA" if alpha and (im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info) else "RGB"; W, H = im.size; k = min(1.0, side / max(W, H))
            w, h = max(1, round(W * k)), max(1, round(H * k)); im.draft(None, (w, h)); W, H = im.size; im.load()      # a JPEG is opened at a half, a quarter or an eighth when that is enough
            out = np.empty((h, w, len(want)), np.uint8); step = H / h; rows = max(8, int(600 / step)); more = int(3 * step) + 2 if (w, h) != (W, H) else 0      # more: what the rows at an edge look at beyond it
            for y in range(0, h, rows):
                z = min(h, y + rows); a, b = max(0, int(y * step) - more), min(H, math.ceil(z * step) + more); piece = im.crop((0, a, W, b)); piece = piece if piece.mode == want else piece.convert(want)
                if (w, h) != (W, H): piece = piece.resize((w, z - y), Image.Resampling.BICUBIC, box=(0, y * step - a, W, min(b - a, z * step - a)))
                out[y:z] = cv2.cvtColor(np.asarray(piece), cv2.COLOR_RGBA2BGRA if want == "RGBA" else cv2.COLOR_RGB2BGR)
        del im; return _turned(out, turn) if turn else out
    except HTTPException: raise
    except Exception: raise HTTPException(422, "This photo can't be opened")

ROWS = 256      # big pictures are worked on in strips of so many rows
def part(small, h: int, w: int, a: int, b: int):
    """The rows a to b of `small` as it would be at h x w, as numbers with a point."""
    import cv2, numpy as np
    sh, sw = small.shape[:2]; kx, ky = sw / w, sh / h
    return cv2.warpAffine(small.astype(np.float32) if small.dtype != np.float32 else small, np.array([[kx, 0, kx / 2 - 0.5], [0, ky, ky * (a + 0.5) - 0.5]], np.float64), (w, b - a), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

def over(img, top, much) -> None:
    """Lays `top` over img, in img itself. much: 0 to 1 for each point; both may be smaller copies, top also one colour (B, G, R)."""
    import numpy as np
    h, w = img.shape[:2]
    for y in range(0, h, ROWS):
        z = min(h, y + ROWS); a = part(much, h, w, y, z)[..., None]; t = np.float32(top) if isinstance(top, tuple) else top[y:z] if top.shape[:2] == (h, w) else part(top, h, w, y, z)
        img[y:z] = np.clip(img[y:z] * (1 - a) + t * a + 0.5, 0, 255).astype(np.uint8)


def find_text(img) -> list[dict]:
    """Rows of letters: strong small edges that sit side by side in a line. No model, so plain captions are found and fancy writing may be missed
    (the person can draw over what is left). Boxes as parts of the picture, largest first."""
    import cv2, numpy as np
    h, w = img.shape[:2]; k = min(1.0, 900 / max(h, w)); s = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img
    H, W = s.shape[:2]; g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)
    letters = []
    for light in (True, False):      # light words on dark, then dark words on light
        hat = cv2.morphologyEx(g, cv2.MORPH_TOPHAT if light else cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25)))
        bw = ((hat > 90) & ((g > 170) if light else (g < 90))).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
        found = [tuple(int(x) for x in st[i]) for i in range(1, min(n, 4000)) if 7 <= st[i][3] <= H * 0.2 and 2 <= st[i][2] <= st[i][3] * 2.2 and 0.2 <= st[i][4] / (st[i][2] * st[i][3]) <= 0.97]
        letters.append(sorted(found))
    out = []
    for ls in letters:
        rows: list[list] = []
        for L in ls:
            x, y, lw, lh, _ = L
            for r in rows:
                px, py, pw, ph, _ = r[-1]
                if abs((y + lh / 2) - (py + ph / 2)) < 0.35 * max(lh, ph) and 0.6 < lh / ph < 1.67 and -0.3 * lh <= x - (px + pw) < 1.1 * max(lh, ph): r.append(L); break
            else: rows.append([L])
        for r in rows:
            if len(r) < 4: continue      # fewer than four marks in a row are more often a pattern than words
            x0, y0 = min(a[0] for a in r), min(a[1] for a in r); x1, y1 = max(a[0] + a[2] for a in r), max(a[1] + a[3] for a in r); p = max(4, int((y1 - y0) * 0.22))
            x0, y0, x1, y1 = max(0, x0 - p), max(0, y0 - p), min(W, x1 + p), min(H, y1 + p)
            out.append({"x": round(x0 / W, 4), "y": round(y0 / H, 4), "w": round((x1 - x0) / W, 4), "h": round((y1 - y0) / H, 4)})
    return _merged(out)[:20]


def _merged(boxes: list[dict]) -> list[dict]:
    """Boxes that lie over each other are one caption seen twice (light letters and their dark edge)."""
    out: list[dict] = []
    for b in sorted(boxes, key=lambda b: -b["w"] * b["h"]):
        for o in out:
            w = min(b["x"] + b["w"], o["x"] + o["w"]) - max(b["x"], o["x"]); h = min(b["y"] + b["h"], o["y"] + o["h"]) - max(b["y"], o["y"])
            if w > 0 and h > 0 and w * h > 0.4 * b["w"] * b["h"]:
                x, y = min(b["x"], o["x"]), min(b["y"], o["y"])
                o.update(w=round(max(b["x"] + b["w"], o["x"] + o["w"]) - x, 4), h=round(max(b["y"] + b["h"], o["y"] + o["h"]) - y, 4), x=x, y=y); break
        else: out.append(dict(b))
    return out


def mask_of(h: int, w: int, boxes: list[dict], strokes: list[dict]):
    import cv2, numpy as np
    m = np.zeros((h, w), np.uint8)
    for b in boxes:
        x0, y0 = int(b["x"] * w), int(b["y"] * h); cv2.rectangle(m, (x0, y0), (min(w - 1, int((b["x"] + b["w"]) * w)), min(h - 1, int((b["y"] + b["h"]) * h))), 255, -1)
    for s in strokes:
        p = np.array([[int(s["points"][i] * w), int(s["points"][i + 1] * h)] for i in range(0, len(s["points"]), 2)], np.int32)
        t = max(2, int(s["size"] * w))
        if len(p) == 1: cv2.circle(m, tuple(int(v) for v in p[0]), t // 2, 255, -1)
        else: cv2.polylines(m, [p], False, 255, t, cv2.LINE_AA)
    return (m > 0).astype(np.uint8) * 255


def fill(img, mask):
    """Each marked place is filled from what is around it, then softened; pixels away from the marks are not touched."""
    import cv2, numpy as np
    h, w = img.shape[:2]; n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8); out = img.copy()
    for i in range(1, n):
        x, y, bw, bh, _ = (int(v) for v in st[i]); p = max(12, min(64, max(bw, bh) // 3))
        a, b, c, d = max(0, x - p), max(0, y - p), min(w, x + bw + p), min(h, y + bh + p)
        roi, m = out[b:d, a:c], mask[b:d, a:c]; k = min(1.0, 500 / max(roi.shape[:2]))      # a large hole is filled small, then enlarged: seconds, not minutes
        if k < 1:
            sm = cv2.dilate(cv2.resize(m, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
            f = cv2.resize(cv2.inpaint(cv2.resize(roi, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_AREA), sm, 4, cv2.INPAINT_TELEA), (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_CUBIC)
        else: f = cv2.inpaint(roi, m, 4, cv2.INPAINT_TELEA)
        soft = cv2.GaussianBlur(f, (0, 0), 3); keep = (m == 0)
        soft[keep] = roi[keep]; out[b:d, a:c] = soft
    return out


def fit(img, size: tuple[int, int], how: str, colour: str = "#000000"):
    import cv2, numpy as np
    W, H = size; h, w = img.shape[:2]
    def to(k): return cv2.resize(img, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    cw, ch = max(1, min(w, round(h * W / H))), max(1, min(h, round(w * H / W))); y, x = (h - ch) // 2, (w - cw) // 2      # cut to the shape first: a thin strip enlarged whole would need gigabytes
    cover = cv2.resize(img[y:y + ch, x:x + cw], (W, H), interpolation=cv2.INTER_AREA if cw > W else cv2.INTER_CUBIC)
    if how == "crop": return cover
    if how == "blur": base = cv2.GaussianBlur(cover, (0, 0), 32)
    else: base = np.zeros((H, W, 3), np.uint8); base[:] = tuple(int(colour[i:i + 2], 16) for i in (5, 3, 1))
    s = to(min(W / w, H / h)); sh, sw = min(H, s.shape[0]), min(W, s.shape[1]); y, x = (H - sh) // 2, (W - sw) // 2
    base[y:y + sh, x:x + sw] = s[:sh, :sw]; return base


ENLARGED = "Twice as wide and high. No detail was made up: a blurred photo stays blurred."

def enlarge(img):
    """Twice as wide and high, edges a little firmer. Every new point stays between the darkest and lightest of the old points around it, so nothing appears
    that was not there. None: the result would be above MAX_SIDE."""
    import cv2, numpy as np
    h, w = img.shape[:2]
    if max(h, w) * 2 > MAX_SIDE: return None
    out, k, more = np.empty((h * 2, w * 2, 3), np.uint8), np.ones((3, 3), np.uint8), 12      # in strips, each with a few rows more on both sides, so no seam shows
    for y in range(0, h, ROWS):
        z = min(h, y + ROWS); a = max(0, y - more); s = img[a:min(h, z + more)]; size = (w * 2, s.shape[0] * 2); big = cv2.resize(s, size, interpolation=cv2.INTER_LANCZOS4)
        lo, hi = (cv2.resize(f(s, k), size, interpolation=cv2.INTER_NEAREST) for f in (cv2.erode, cv2.dilate)); big = np.minimum(np.maximum(cv2.addWeighted(big, 1.35, cv2.GaussianBlur(big, (0, 0), 1.4), -0.35, 0), lo), hi)
        out[y * 2:z * 2] = big[(y - a) * 2:(z - a) * 2]
    return out


def shown(db: Session, made, uid: str) -> dict:
    """The picture just made is private until it is posted: its owner's own short link to look at it (the plain address opens nothing)."""
    from .media_links import view
    return view(db, made, uid)


def _save(db: Session, u: M.User, img, src: M.MediaFile) -> str:
    import cv2
    tmp = os.path.join(render.media_dir(), f"magic-{secrets.token_hex(6)}.jpg")
    if not cv2.imwrite(tmp, img, [cv2.IMWRITE_JPEG_QUALITY, 92]): raise HTTPException(422, "Couldn't save this photo")
    out, url = render._new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", src); out.public = False; db.commit()
    from . import storage
    storage.commit(os.path.join(render.media_dir(), url.split("/")[-1]), url.split("/")[-1], "image/jpeg")
    return url


LOOKS = 20
_LOOKS: dict[str, int] = {}      # a stored file never changes, so neither does how it looks


def _look(path: str, img=None) -> int:
    """img: the picture, when it is open already. What a picture looks like in 64 bits: is each of 9x8 grey squares lighter than the one beside it."""
    import cv2, numpy as np
    s = cv2.resize(cv2.cvtColor(load(path, 512) if img is None else img, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA).astype(np.int16)
    return int("".join("1" if x else "0" for x in (s[:, 1:] > s[:, :-1]).flatten()), 2)


def _theirs(db: Session, u: M.User, path: str, img=None) -> str | None:
    """The @ID of somebody else whose photo post holds this very picture (same look, also after a resize or a re-save); else None. Only posts
    this person can open today are looked at and named: never a private, hidden, planned or narrower one. Of the 60 newest, at most LOOKS
    pictures are opened for one request; what was opened before is remembered."""
    from .leaving import blocked_between
    from .routes_feed import can_see
    mine = _look(path, img); opened = 0
    for p in db.scalars(select(M.Post).where(M.Post.media_kind == "image", M.Post.author_id != u.id, M.Post.media_url.is_not(None), M.Post.audience == "public", M.Post.hidden == False, M.Post.publish_at.is_(None)).order_by(M.Post.at.desc()).limit(60)):
        seen = _LOOKS.get(p.media_url)
        if seen is None:
            if opened >= LOOKS or not (f := render.path_of(p.media_url)): continue
            opened += 1
            try: seen = _look(f)
            except HTTPException: seen = -1
            finally: render.release(f)
            if len(_LOOKS) > 5000: _LOOKS.clear()
            _LOOKS[p.media_url] = seen
        if seen >= 0 and (seen ^ mine).bit_count() <= 4 and can_see(db, p, u) and not blocked_between(db, u.id, p.author_id):
            a = db.get(M.User, p.author_id); return a.handle if a else None
    return None


# ---------------- what people ask for ----------------
Unit = Field(ge=0, le=1)
class Box(BaseModel):
    x: float = Unit; y: float = Unit; w: float = Field(gt=0, le=1); h: float = Field(gt=0, le=1)
class StrokeIn(BaseModel):
    points: list[float] = Field(min_length=2, max_length=1000); size: float = Field(ge=0.005, le=0.4)
    @field_validator("points")
    @classmethod
    def ok(cls, v):
        if len(v) % 2 or any(not 0 <= n <= 1 for n in v): raise ValueError("points are x, y pairs from 0 to 1")
        return v
Pay = Field(default=0, ge=0, le=100_000)      # the most the person agreed to pay for this edit, in paise; 0 = nothing
URL = Field(max_length=120, pattern=r"^/media/[\w.-]+$")
class FindIn(BaseModel):
    url: str = URL; use: Use = "post"
class CleanIn(BaseModel):
    url: str = URL; tool: Literal["erase", "textRemove", "ownMark"]; use: Use = "post"; own: bool = False; pay: int = Pay
    boxes: list[Box] = Field(default_factory=list, max_length=20); strokes: list[StrokeIn] = Field(default_factory=list, max_length=40)
class SizesIn(BaseModel):
    url: str = URL; use: Use = "post"; sizes: list[Literal["1:1", "4:5", "9:16", "16:9"]] = Field(min_length=1, max_length=4)
    fill: Literal["blur", "crop", "colour"] = "blur"; colour: str = Field(default="#000000", pattern=r"^#[0-9A-Fa-f]{6}$"); pay: int = Pay
class FixIn(BaseModel):
    text: str = Field(min_length=2, max_length=300); lang: str | None = Field(default=None, max_length=10); use: Use = "post"; pay: int = Pay


def _file(url: str) -> str:
    p = render.path_of(url)
    if not p: raise HTTPException(404, "File not found")
    return p


@router.post("/media/magic-edit/find-text")
def find(b: FindIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    gate(db, u, "textRemove", b.use); mf = _own(db, u, b.url)
    if mf.kind != "image": raise HTTPException(400, "Words are looked for in photos. In a video, mark the place yourself")
    db.commit(); src = _file(b.url)
    try: return {"boxes": find_text(load(src))}
    finally: render.release(src)


def _video(db: Session, u: M.User, mf: M.MediaFile, cfg: dict, tool: str, kind: str, b, params: list[dict]) -> dict:
    if not cfg[tool]["videos"]: raise HTTPException(400, "This works on photos only")
    if not render.FFMPEG: raise HTTPException(503, "Video tools aren't available right now")
    if not mf.duration_sec or mf.duration_sec > MAX_VIDEO_SEC: raise HTTPException(400, f"Videos up to {MAX_VIDEO_SEC // 60} minutes")
    ids, left = [], b.pay
    for p in params:
        before = _extra(db, u.id); n = price_of(db, u, b.use, 1) or 0; got = take(db, u, tool, cfg, b.use, 1, left); left -= n if _extra(db, u.id) > before else 0
        jid = "sj_" + secrets.token_hex(8); ids.append(jid)
        db.add(M.KV(ns="studiojob", key=jid, value={"id": jid, "owner": u.id, "type": kind, "src": b.url, "receipt": got, "side": "hush" if b.use == "chat" else "glow", "status": "queued", "at": M.now_ms(), "tries": 0, "params": p, "forAds": b.use == "ads", "ai": False, "watermark": None}))
    audit(db, u.handle, "magic.video", f"{','.join(ids)} {tool}"); db.commit()
    return {"jobs": ids}      # followed with GET /studio/jobs/{id}


@router.post("/media/magic-edit/clean")
def clean(b: CleanIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    cfg = gate(db, u, b.tool, b.use); mf = _own(db, u, b.url)
    if not b.boxes and not b.strokes: raise HTTPException(400, "Mark what should go first")
    if b.tool != "erase" and not b.own: raise HTTPException(400, "Say that this photo or video is yours first")
    boxes, strokes = [x.model_dump() for x in b.boxes], [x.model_dump() for x in b.strokes]
    if mf.kind == "video":
        if strokes: raise HTTPException(400, "In a video, mark a box")
        if b.tool != "erase": audit(db, u.handle, "magic.own_media", f"{mf.id} {b.tool}")
        return _video(db, u, mf, cfg, b.tool, "magic_clean", b, [{"boxes": boxes}])
    src = _file(b.url)
    try:
        if b.tool != "erase" and (who := _theirs(db, u, src)): raise HTTPException(403, f"This picture is {who}'s post. Their words and their name stay on it")
        got = take(db, u, b.tool, cfg, b.use, 1, b.pay)
        if b.tool != "erase": audit(db, u.handle, "magic.own_media", f"{mf.id} {b.tool}")
        db.commit()      # nothing is held while the picture is worked on
        try:
            img = load(src); mask = mask_of(*img.shape[:2], boxes, strokes)
            if (mask > 0).mean() > 0.5: raise HTTPException(400, "Mark less than half of the picture")
            url = _save(db, u, fill(img, mask), mf); done(db, u.id, got); db.commit(); return {"url": url, "view": shown(db, url, u.id)}
        except Exception as e:
            give_back(db, u.id, got)
            if isinstance(e, HTTPException): raise
            log.warning("magic clean failed (%s)", type(e).__name__); raise HTTPException(422, "Couldn't change this photo")
    finally: render.release(src)


@router.post("/media/magic-edit/sizes")
def sizes(b: SizesIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    cfg = gate(db, u, "sizes", b.use); mf = _own(db, u, b.url); want = list(dict.fromkeys(b.sizes))
    if mf.kind == "video":
        return _video(db, u, mf, cfg, "sizes", "magic_size", b, [{"size": s, "fill": b.fill, "colour": b.colour} for s in want])
    src = _file(b.url)
    try:
        got = take(db, u, "sizes", cfg, b.use, len(want), b.pay); db.commit()
        try:
            img = load(src); out = [{"size": z, "url": _save(db, u, fit(img, SIZES[z], b.fill, b.colour), mf), "width": SIZES[z][0], "height": SIZES[z][1]} for z in want]
            done(db, u.id, got); db.commit(); return {"items": out, "view": shown(db, out, u.id)}
        except Exception as e:
            give_back(db, u.id, got)
            if isinstance(e, HTTPException): raise
            log.warning("magic sizes failed (%s)", type(e).__name__); raise HTTPException(422, "Couldn't change this photo")
    finally: render.release(src)


class BakeIn(BaseModel):
    url: str = URL; use: Use = "chat"; layers: list[Sticker] = Field(min_length=1, max_length=20); title: str = Field(default="", max_length=80); pay: int = Pay
    sizes: list[Literal["1:1", "4:5", "9:16", "16:9"]] = Field(default_factory=list, max_length=4); fill: Literal["blur", "crop", "colour"] = "blur"
    colour: str = Field(default="#000000", pattern=r"^#[0-9A-Fa-f]{6}$")


@router.post("/media/magic-edit/bake")
def bake(b: BakeIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """Words, drawings, icons and emojis become part of the picture. Each shape counts as one."""
    from PIL import Image
    import numpy as np
    from . import layers as L
    from .layer_export import burn, natural, own_picture
    from .text_styles import allowed
    tool = "sizes" if b.sizes else "fonts"; cfg = gate(db, u, tool, b.use); mf = _own(db, u, b.url)
    if mf.kind != "image" or not own_picture(db, u.id, b.url): raise HTTPException(400, "Choose a photo of yours")
    if any(x.kind not in ("text", "emoji", "art", "icon") for x in b.layers): raise HTTPException(400, "That can't be put into a photo")
    items = [{**x, "photo": 0} for x in L.check(b.layers, True, styled=allowed(db, u, b.use))]; want = list(dict.fromkeys(b.sizes)) or [None]; src = _file(b.url)
    own = {i["font"]: _own_font(db, i["font"]) for i in items if str(i.get("font") or "").startswith("own:")}
    try:
        got = take(db, u, tool, cfg, b.use, len(want), b.pay); db.commit()
        try:
            img = load(src); out = []; left: set[int] = set()
            for z in want:
                p = Image.fromarray((fit(img, SIZES[z], b.fill, b.colour) if z else img)[:, :, ::-1]); p, no = burn(p, [natural({**i, "_font": own.get(i.get("font"))}) for i in items]); left |= set(no)
                done_img = np.asarray(p.convert("RGB"))[:, :, ::-1]; url = _save(db, u, done_img, mf); out.append({"size": z, "url": url, "width": p.width, "height": p.height})
                if b.use == "ads": _creative(db, u, url, b.title.strip() or "Ad picture", z)
            done(db, u.id, got); db.commit(); return {"items": out, "skipped": sorted(left), "view": shown(db, out, u.id)}
        except Exception as e:
            give_back(db, u.id, got)
            if isinstance(e, HTTPException): raise
            log.warning("magic bake failed (%s)", type(e).__name__); raise HTTPException(422, "Couldn't change this photo")
    finally: render.release(src)


def _own_font(db: Session, key: str) -> bytes | None:
    from .text_styles import own_bytes
    b = own_bytes(db, key[4:]); return b[0] if b else None


def _creative(db: Session, u: M.User, url: str, title: str, size: str | None):
    """In the advertiser's creative library (studio_jobs.creatives) next to what Studio made; the ad itself is still reviewed."""
    from .avatar_use import marks
    jid = "sj_" + secrets.token_hex(8); now = M.now_ms(); mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    db.add(M.KV(ns="studiojob", key=jid, value={"id": jid, "owner": u.id, "type": "photos", "src": url, "side": "glow", "status": "done", "at": now, "doneAt": now, "tries": 0, "out": url, "size": mf.size if mf else None,
                                                "params": {"title": f"{title} {size}" if size else title}, "forAds": True, "ai": bool(mf and marks(db, [mf.id])), "watermark": None}))


def close_enough(was: str, now: str) -> bool:
    """A spelling fix changes letters, never the numbers, the @names, the links or the length: anything else the model wrote is thrown away."""
    import difflib, re
    facts = lambda s: sorted(re.findall(r"\d+|[@#]\w+|https?://\S+", s))  # noqa: E731
    return bool(now) and facts(was) == facts(now) and abs(len(was.split()) - len(now.split())) <= 2 and difflib.SequenceMatcher(None, was.lower(), now.lower()).ratio() >= 0.6


@router.post("/media/magic-edit/fix-text")
def fix_text(b: FixIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    cfg = gate(db, u, "textFix", b.use)
    from . import rji_models
    from .assistant import mask
    from .rji_plans import tier_of
    from .ai_stop import refuse_own; refuse_own(u)
    was = b.text.strip(); hidden, _ = mask(was)
    if hidden != was: return {"available": True, "text": was, "changed": False}      # a card number or a code never reaches a model
    got = take(db, u, "textFix", cfg, b.use, 1, b.pay); tier = tier_of(db, u); db.commit()
    out = rji_models.generate(db, u, tier, [{"from": "system", "text": "Correct only the spelling mistakes in the text. Keep the same language, script, words, order, numbers, names, emoji and line breaks. Answer with the corrected text only."},
                                            {"from": "user", "text": was}], prefer="server")
    if not out: give_back(db, u.id, got); return {"available": False, "text": was, "changed": False}
    done(db, u.id, got); db.commit(); now = out["text"].strip().strip('"“”').strip()[:400]
    if not close_enough(was, now): now = was
    return {"available": True, "text": now, "changed": now != was}


# ---------------- admin ----------------
class ToolIn(BaseModel):
    model_config = {"extra": "forbid"}
    posts: bool | None = None; blinks: bool | None = None; chat: bool | None = None; videos: bool | None = None; ads: bool | None = None; perDay: int | None = Field(default=None, ge=0, le=1000)
class AdminIn(BaseModel):
    model_config = {"extra": "forbid"}
    tools: dict[str, ToolIn] = Field(default_factory=dict, max_length=len(TOOLS)); sell: dict[str, Literal["a", "b", "c", ""]] | None = Field(default=None, max_length=40)
class PersonIn(BaseModel):
    model_config = {"extra": "forbid"}
    free: bool = False; perDay: int | None = Field(default=None, ge=0, le=1000); reason: str = Field(min_length=3, max_length=200)


def _admin(db: Session) -> dict:
    from .config_resolver import resolve
    from .price_book import PriceItem, slab_of
    f = resolve(db)["features"]; cfg = settings(db); r = db.get(M.KV, (NS, "sell")); lines = []
    for k in (*LINES, "ads"):
        i = db.get(PriceItem, f"magic.extra_edit_{k}"); lines.append({"id": k, "code": f"magic.extra_edit_{k}", "on": bool(i and i.active and i.price), "price": i.price if i else 0, "slab": bool(i and slab_of(db, i.code))})
    return {"on": f.get("magicEdit") is True, "tools": {t: {**cfg[t], "feature": k, "on": f.get(k) is True, "ready": t not in WAITING, "canVideo": t in VIDEO_OK, "counted": t in COUNTED} for t, k in TOOLS.items()},
            "plans": ["free", *db.scalars(select(M.Plan.id).order_by(M.Plan.id))], "sell": (r.value if r else None) or {}, "lines": lines}


@router.get("/admin/magic-edit")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _admin(db)


@router.put("/admin/magic-edit")
def admin_put(b: AdminIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if bad := set(b.tools) - set(TOOLS): raise HTTPException(400, f"Unknown tool {sorted(bad)[0][:40]}")
    if any(v.videos and t not in VIDEO_OK for t, v in b.tools.items()): raise HTTPException(400, "That tool works on photos only")
    if b.sell is not None:
        from .perms import user_perms
        if a.role != "owner" and "pricing.write" not in user_perms(db, a): raise HTTPException(403, "Choosing who pays needs the pricing permission")
        if bad := [p for p in b.sell if p != "free" and not db.get(M.Plan, p)]: raise HTTPException(400, f"Unknown plan {bad[0][:40]}")
        kv_lock(db, NS, "sell").value = {p: k for p, k in b.sell.items() if k}; audit(db, a.handle, "magic.sell", str(b.sell)[:300])
    if b.tools:
        row = kv_lock(db, NS, "tools"); cur = dict(row.value or {})
        for t, v in b.tools.items(): cur[t] = {**(cur.get(t) or {}), **v.model_dump(exclude_none=True)}
        row.value = cur; audit(db, a.handle, "magic.tools", str({t: v.model_dump(exclude_none=True) for t, v in b.tools.items()})[:300])
    db.commit(); return _admin(db)


def _who(db: Session, handle: str) -> M.User:
    u = db.scalar(select(M.User).where(M.User.handle == "@" + handle.lstrip("@")[:60]))
    if not u: raise HTTPException(404, "Nobody has this @ID")
    return u


@router.get("/admin/magic-edit/people/{handle}")
def person_get(handle: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    u = _who(db, handle); p = _person(db, u.id); return {"handle": u.handle, "free": p.get("free") is True, "perDay": p.get("perDay"), "usedToday": _used(db, u.id), "extraThisMonth": _extra(db, u.id)}


@router.put("/admin/magic-edit/people/{handle}")
def person_put(handle: str, b: PersonIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    u = _who(db, handle); kv_lock(db, PERSON, u.id).value = {"free": b.free, "perDay": b.perDay}
    audit(db, a.handle, "magic.person", f"{u.handle} free={b.free} perDay={b.perDay} {b.reason}"[:300]); db.commit()
    return person_get(handle, a, db)
