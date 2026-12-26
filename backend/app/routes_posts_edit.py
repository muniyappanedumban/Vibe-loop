"""Edit your own Drop after posting (V7: edit/delete own posts, re-upload media).

  PATCH /posts/{pid}  {text?, place?, audience?, media?: [{url}], photos?: [...]}
    - media replaces the ordered photo/video list (add, remove, replace, reorder). Own uploads only, same limits as a
      new post. The first item becomes the cover; 2+ items make it a carousel.
    - photos (optional) are the per-item Darkroom edits for the new list. When the list changes without new edits,
      edits are kept for items that stayed (matched by URL) and dropped for the rest.
    - A video edit (trim/speed) only survives when the first item is unchanged.
  Thoughts and audio posts can change text/place/audience but not media."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_schedule import alt_words, check_media_list, with_alts

from .chosen_posts import ChosenIn      # noqa: E402
router = APIRouter()

class MediaRef(BaseModel): url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); alt: str | None = Field(default=None, max_length=420)      # as for a new post
class PostPatch(BaseModel):
    text: str | None = Field(default=None, max_length=10000)     # "" takes the caption away; only a post with media may be left without words. Over the caption length only a long thought (glow_profile.long_ok)
    place: str | None = Field(default=None, max_length=120)
    audience: Literal["public", "circle", "quiet", "members", "chosen"] | None = None; chosen: ChosenIn | None = None
    minTier: str | None = Field(default=None, max_length=40)      # R105: with audience "members"
    media: list[MediaRef] | None = Field(default=None, min_length=1, max_length=20)
    photos: list[dict | None] | None = Field(default=None, max_length=20)
    aiMade: bool | None = None
    coverUrl: str | None = Field(default=None, max_length=120, pattern=r'^/media/[\w.-]+$')   # R71 #19: one of /media/{id}/thumbnails' candidates
    lens: str | None = Field(default=None, pattern=r"^[a-z]{1,20}$")   # R125: a suggested look taken on a posted video; only while features.autoLook is on
    likesOff: bool | None = None; commentsOff: bool | None = None     # R44 item 6: author only, while features.postInteractionControls is on


def _own_post(db: Session, pid: str, b: PostPatch, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40], with_for_update={"key_share": True}, populate_existing=True)      # two edits, or an edit while it goes live: one after the other
    if not p or p.hidden: raise HTTPException(404, "Post not found")
    if p.author_id != u.id:      # R167-06 VibeForge: an editor the author invited may change the photo edits only, nothing that is the author's to decide
        from .vibe_forge import may_edit
        if not may_edit(db, p, u): raise HTTPException(404, "Post not found")
        if b.model_fields_set - {"photos"}: raise HTTPException(403, "Editors can change the photo edits only")
    return p


def _check_new_words(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    said = (b.text or "").strip()      # only what is new: an old caption sent back with another place is nobody's fault today
    if words := f"{said if said != (p.text or '').strip() else ''} {alt_words(db, u, b.media, p.media)}".strip():
        from .safety_rules import check as _safety; _safety(db, u, "flicks" if p.kind in ("motion", "flick") else "glow", words, [], "post")      # as a new post


def _interactions(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if b.likesOff is None and b.commentsOff is None: return
    from .realtime import feature
    if not feature(db, u, "postInteractionControls"): raise HTTPException(403, "Turning likes or comments off isn't available right now")
    if b.likesOff is not None: p.likes_off = b.likesOff
    if b.commentsOff is not None: p.comments_off = b.commentsOff


def _lens(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if b.lens is None: return
    from .realtime import feature
    if not feature(db, u, "autoLook"): raise HTTPException(403, "Changing the look isn't available right now")
    from .v2common import LENS_KEYS
    from . import filter_catalog as FC
    if b.lens not in LENS_KEYS and not FC.usable(db, u, b.lens): raise HTTPException(400, "Unknown look")
    if not FC.allowed(db, u, b.lens): raise HTTPException(400, "This look is turned off")      # the same list a new post is checked against (main.py): no look an app can't draw
    p.lens = b.lens
    if (p.edit or {}).get("recipe"): p.edit = {**p.edit, "recipe": {**p.edit["recipe"], "look": b.lens}}   # a recipe always names the post's own lens (look_recipe.py)


def _text(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if b.text is None: return
    from .user_app import setting as _setting; from .glow_profile import long_ok
    _tm = _setting(db, "limits.postTextMax", u)      # L1146 as on create: the admin's caption length holds; over it only a long thought while features.longThoughts is on
    long_ok(db, u, p.kind, b.text.strip(), min(2200, int(_tm)) if _tm is not None else 2200)
    if not b.text.strip() and not (p.media_url or p.media or p.poll): raise HTTPException(400, "A post without a photo, video or sound needs words")
    p.text = b.text.strip()
    from .language_pulse import detect as _lang      # L1151: an edited caption is read again, as at create
    p.lang = _lang(p.text)


def _place(b: PostPatch, p: M.Post) -> None:
    if "place" not in b.model_fields_set: return
    from .serial import no_coords
    new = no_coords((b.place or "").strip()) or None
    if new != p.place: p.place, p.lat, p.lng = new, None, None      # the old position doesn't belong to another name, and a removed place leaves none


def _audience(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if p.audience == "quiet" and b.audience not in (None, "quiet") and p.publish_at is None:
        from .v2common import publishing_open; publishing_open(db)      # others see it for the first time
    if b.audience == "quiet" and p.collab: raise HTTPException(400, "Remove the collaborator before making it \"Only me\"")
    from .chosen_posts import stays_closed; stays_closed(db, p, b.audience)
    if b.chosen and b.audience != "chosen": raise HTTPException(400, "People were picked, but the audience is not \"chosen\". Nothing was changed")
    if b.audience == "chosen":
        from . import chosen_posts as CP, members_posts as MP
        if p.collab: raise HTTPException(400, "Remove the collaborator before sharing it with chosen people only")
        if p.audience == "chosen" and b.chosen is None: return      # stays as it is, with its list
        v = CP.check(db, u, b.chosen, p.kind == "motion" or p.media_kind == "video"); p.audience = "chosen"; CP.remember(db, p, v); MP.remember(db, p, None); db.flush(); CP.tell(db, p, u); return
    if b.audience in (None, "members") and p.audience == "members" and "minTier" not in b.model_fields_set: pass      # stays as it is, with its tier
    elif b.audience == "members" or (b.audience is None and p.audience == "members"):
        from .members_posts import check_create, remember
        if p.collab: raise HTTPException(400, "Remove the collaborator before making it members-only")
        meta = check_create(db, u, b.minTier); p.audience = "members"; remember(db, p, meta); __import__("app.chosen_posts", fromlist=["x"]).remember(db, p, None)
    elif b.audience:
        p.audience = b.audience
        from .members_posts import remember; remember(db, p, None); __import__("app.chosen_posts", fromlist=["x"]).remember(db, p, None)


def _media(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if b.media is None: return
    from .user_app import setting
    if p.kind not in ("photo", "carousel", "motion"): raise HTTPException(400, "This post type has no photos or videos")
    from .voice_effects import not_waiting; not_waiting(p)
    urls = [m.url for m in b.media]
    old = [m["url"] for m in (p.media or ([{"url": p.media_url}] if p.media_url else []))]
    media = check_media_list(db, u, urls, setting(db, "limits.maxPhotosPerPost", u), setting(db, "limits.postVideoMaxSec", u), publish=p.publish_at is None, had=old) or []
    media = with_alts(db, u, media, b.media, p.media)
    if old[:1] != urls[:1]: p.edit = {k: p.edit[k] for k in ("recipe", *(("next",) if media[0]["kind"] == "video" else ())) if (p.edit or {}).get(k)} or None  # trim/speed belonged to the old first video; the lens stays
    p.media, p.media_url, p.media_kind, p.slides = media, media[0]["url"], media[0]["kind"], (len(media) if len(media) > 1 else None)
    if p.kind != "motion": p.kind = "carousel" if len(media) > 1 else "photo"
    cv = dict(p.canvas or {}); prev = cv.get("photos") or []
    kept = [prev[old.index(url)] if url in old and old.index(url) < len(prev) else None for url in urls]
    if any(kept): cv["photos"] = kept
    else: cv.pop("photos", None)
    if urls != old: cv.pop("dual", None); cv.pop("dualLook", None)   # other photos, or another order: an ordinary Drop
    p.canvas = cv or None


def _photos(db: Session, u: M.User, b: PostPatch, p: M.Post) -> None:
    if b.photos is None: return
    from .routes_signature import CanvasIn, _darkroom
    n = len(p.media or []) or 1
    if len(b.photos) > n: raise HTTPException(400, "More edits than photos")
    cv = dict(p.canvas or {}); cv.update(_darkroom(db, u, CanvasIn(photos=b.photos), cv)); p.canvas = cv or None


@router.patch("/posts/{pid}")
def edit_post(pid: str, b: PostPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The steps run in this order on purpose (complexity backlog split, no change in behaviour): the words are checked before anything
    changes; the audience is settled before the teen place rule and the media; the media before its photo edits."""
    from .serial import post_json
    from .security import audit
    p = _own_post(db, pid, b, u)
    _check_new_words(db, u, b, p)
    _interactions(db, u, b, p)
    _lens(db, u, b, p)
    if b.coverUrl is not None:
        from . import media_helpers
        media_helpers.set_cover(db, u, p, b.coverUrl)
    _text(db, u, b, p)
    _place(b, p)
    _audience(db, u, b, p)
    from .ai_label import set_by_author; set_by_author(db, u, p, b.aiMade)
    if p.audience == "public":
        from .layers import without_places; from .routes_trust import is_teen
        if is_teen(u): p.canvas = without_places(p.canvas)
    from . import post_versions as PV
    was = PV.before(db, u, p, [m.url for m in b.media] if b.media is not None else None)      # R187: the media as it was, when this replaces it
    _media(db, u, b, p)
    PV.after(db, u, p, was)
    _photos(db, u, b, p)
    editor = p.author_id != u.id      # R167-06: an editor changes photo edits only; the words stay the author's, so they are checked as the author's
    from . import safety_words; safety_words.post(db, db.get(M.User, p.author_id) if editor else u, p)
    audit(db, u.handle, "post.edit.as_editor" if editor else "post.edit", p.id); db.commit()
    return post_json(db, p, u)
