"""R171 (owner approved the redesign preview, 5 Dec, tab vibeloop5): Make, camera and editor parts in tab vibeloop6's lane. Each OFF.
  makeOneTap      one-tap Camera and Gallery at the top of Make
  videoTools      colour sliders (brightness, contrast, saturation), rotate and export quality, applied when the video is rendered
  makeCuts        remove parts of a picked video (items {cut: true} on the one timeline, rendered by timeline_render)
  makeCamera      the Make camera: front/rear, flash, timer, zoom, 9:16/4:5/1:1 guide, photo or video 15/30/60 s
  postVolume      how loud a posted video is (mute, half, as filmed, louder), put into the file when it is rendered (owner, 15 Dec 2026)
  delight         M87 (L1771): a greeting that changes with the time of day and the day, in the person's language
The filter and preset list is NOT here: tab vibeloop5's one catalog (features.filterCatalog, GET /filters)."""
from .config_resolver import BASE
from .feature_registry import META

for _k in ("makeOneTap", "makeCamera", "makeCuts", "videoTools", "delight", "paidHoods", "graphExport", "captionTracks", "creatorBridge", "collabMap", "creatorTrustCard", "trayGrid", "makeSwipe", "momentArt", "postVolume"):
    BASE["features"].setdefault(_k, False)
    META[_k] = ("glow", "vibeloop6", "normal", [])
