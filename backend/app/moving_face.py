"""The drawn face that moves on a Glow profile (features.avatarMoods, OFF). A person who makes the drawn avatar their Glow photo may let it blink and smile there.
What is kept is five small choices (hair, two colours by number, an extra, a mood), in the person's own profile beside the photo they belong to: no photo, nothing of a real face.
Another Glow photo, and it is gone. The phone draws it (components/engines/MoodFace.tsx) and shows the photo on weak phones and with less motion."""
from typing import Literal
from pydantic import BaseModel, Field

KEY = "moving_face"


class MovingFace(BaseModel):
    hair: Literal["Long", "Waves", "Bob", "Bun", "Curls", "Short", "Fade", "Headscarf"]; colour: int = Field(ge=0, le=5); skin: int = Field(ge=0, le=4)
    extra: Literal["None", "Glasses", "Earrings", "Beard"]; mood: Literal["Happy", "Wow", "Wink", "Calm"]
    model_config = {"extra": "forbid"}


def put(db, u, d: dict, photo_before: str | None) -> None:
    """Part of PATCH /me/profile, after the photo was set: the face belongs to that photo alone."""
    from .realtime import feature
    new = d.pop(KEY, False)
    if new: new = {**new, "of": u.avatar_social} if u.avatar_social and feature(db, u, "avatarMoods") else None
    elif new is False and u.avatar_social == photo_before: return      # nothing was said about it and the photo is the same
    u.profile = {k: v for k, v in (u.profile or {}).items() if k != KEY}
    if new: d[KEY] = new


def shown(db, t, viewer=None) -> dict | None:
    """The choices, for the person themselves and for whoever may see the photo; None when the photo is another one, or the switch is off for either of them."""
    v = (t.profile or {}).get(KEY)
    if not isinstance(v, dict) or not t.avatar_social or v.get("of") != t.avatar_social or db is None: return None
    from .realtime import feature
    return {k: v.get(k) for k in MovingFace.model_fields} if feature(db, t, "avatarMoods") and (viewer is None or viewer.id == t.id or feature(db, viewer, "avatarMoods")) else None
