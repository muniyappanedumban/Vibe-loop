"""My own avatar (owner 26 Dec 2026, spec sections 34, 36, 39, 40, 42), tab LoopVib15. Pure data, no app imports, so config_resolver, feature_registry, feature_center, user_app, erase_extra,
export_kv and rji_chat can all read it. One switch, OFF; it needs the drawn avatar (avatarMoods). The work is in my_avatar.py and, on the phone, in assets/eye/face.mjs."""
KEY = "myAvatar"
META_ROWS = {KEY: ("glow", "LoopVib15", "privacy", ["avatarMoods"])}
STYLES, LEVELS = ["Soft", "Clay", "Comic"], ["light", "standard"]
P = "defaults.avatar."
# (setting, label, type, default, help, limits)
OPTIONS = [
    ("photos", "My own avatar: most photos of the person", "int", 5, "One is enough. Several from other sides make it closer.", {"min": 1, "max": 5}),
    ("styles", "My own avatar: styles people can choose", "multi", STYLES, "Soft, like clay, or like a comic.", {"options": STYLES}),
    ("levels", "My own avatar: how fine the head may be", "multi", LEVELS, "Both are drawn on the person's phone. Two finer ones would need a graphics server and are not offered.", {"options": LEVELS}),
    ("wear", "My own avatar: clothes and backgrounds for festivals", "bool", True, "The person picks them. None is ever put on by itself.", {}),
    ("keepDays", "My own avatar: days it is kept after the last use", "int", 365, "After that it is deleted. Each use starts the days again.", {"min": 30, "max": 1095}),
]
SETTINGS = [(P + s, "glow", label, kind, default, f"features.{KEY}: {help}", more) for s, label, kind, default, help, more in OPTIONS]
NS, NS_PICTURE = "myavatar", "myavatarpic"
BY_PERSON = {NS: "their own avatar: steps, colours, choices and words about the photos (no photo and no points of a face; its drawn pictures: avatar_use_keys)"}
BY_OWNER = {NS_PICTURE: "by"}      # key: the media file of a picture of it
GIVEN = {NS: (["{u}"], ("recipe", "wear", "level", "made", "quality", "at", "used")), NS_PICTURE: (["=by"], ("at",))}
CLOCK = ("my_avatar",)
NAV = {w: ("MyAvatar", "your avatar", KEY) for w in ("avatar", "own avatar", "3d avatar", "avatar from my photo", "avatar from photo")}
