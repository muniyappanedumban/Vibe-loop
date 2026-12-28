"""R171 (owner approved the redesign preview, 5 Dec, tab vibeloop5): Make, camera and editor parts in tab vibeloop6's lane. Each OFF.
  makeOneTap      one-tap Camera and Gallery at the top of Make
  videoTools      colour sliders (brightness, contrast, saturation), rotate and export quality, applied when the video is rendered
  makeCuts        remove parts of a picked video (items {cut: true} on the one timeline, rendered by timeline_render)
  makeCamera      the Make camera: front/rear, flash, timer, zoom, 9:16/4:5/1:1 guide, photo or video 15/30/60 s
  cameraScript    the person's own words over the camera while they record, never in the video (owner, 16 Dec 2026); each person may switch it off
  postVolume      how loud a posted video is (mute, half, as filmed, louder), put into the file when it is rendered (owner, 15 Dec 2026)
  postBackground  a post or story with one photo or video goes on being sent while the person uses the app; Home shows how far it is (26 Dec 2026)
  delight         M87 (L1771): a greeting that changes with the time of day and the day, in the person's language
The filter and preset list is NOT here: tab vibeloop5's one catalog (features.filterCatalog, GET /filters)."""
from .config_resolver import BASE
from .feature_registry import META

for _k in ("makeOneTap", "makeCamera", "makeCuts", "videoTools", "delight", "paidHoods", "graphExport", "captionTracks", "creatorBridge", "collabMap", "creatorTrustCard", "trayGrid", "makeSwipe", "postVolume", "momentArt"):
    BASE["features"].setdefault(_k, False)
    META[_k] = ("glow", "vibeloop6", "normal", [])

from . import feature_center as _FC  # noqa: E402
BASE["features"].setdefault("cameraScript", False); META["cameraScript"] = ("glow", "vibeloop7", "normal", ["makeCamera"]); _FC.USER_OFF |= {"cameraScript"}
BASE["features"].setdefault("postBackground", False); META["postBackground"] = ("glow", "vibeloop3", "normal", [])   # one photo or video goes on being sent by the outbox while the person uses the app (mobile/src/lib/backPost.ts)
BASE["features"].setdefault("profileNotes", False); META["profileNotes"] = ("glow", "vibeloop2", "normal", []); _FC.USER_OFF |= {"profileNotes"}
BASE["features"].setdefault("newPostRecents", False); META["newPostRecents"] = ("glow", "vibeloop2", "normal", []); _FC.USER_OFF |= {"newPostRecents"}
BASE["features"].setdefault("feedLatest", False); META["feedLatest"] = ("glow", "vibeloop2", "normal", []); _FC.USER_OFF |= {"feedLatest"}
BASE["features"].setdefault("cameraModes", False); META["cameraModes"] = ("glow", "vibeloop2", "normal", ["makeCamera"]); _FC.USER_OFF |= {"cameraModes"}   # round D camera: post/story/clip/live + camera settings
BASE["features"].setdefault("homeSides", False); META["homeSides"] = ("glow", "vibeloop2", "normal", []); _FC.USER_OFF |= {"homeSides"}   # round D home: a big tile per side under the greeting
# Owner, 29 Dec 2026, in vibeloop6's chat ("yes do"): one-tap camera, comments over the post and slim pages are ON for everybody from here on.
# Each stays an admin switch with its plain line, and each person can still turn it off for themselves (USER_OFF).
BASE["features"].setdefault("snapFirst", True); META["snapFirst"] = ("both", "vibeloop6", "normal", ["trueFilters"]); _FC.USER_OFF |= {"snapFirst"}   # camera first (owner, 27 Dec 2026): a new post or story opens the camera over the whole screen; mobile/src/lib/snapFirst.ts
for _k in ("commentSheet", "slimPages"): BASE["features"].setdefault(_k, True); META[_k] = ("glow" if _k == "commentSheet" else "both", "vibeloop6", "normal", []); _FC.USER_OFF |= {_k}   # owner, 27 Dec 2026: comments over the post, not on a page of their own; less room round everything
