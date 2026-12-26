"""What people make with an avatar or one of our drawn people (owner 26 Dec 2026, spec sections 31, 36, 39), tab LoopVib15. Pure data, no app imports, read where avatar_keys.py is read.
Two switches, both OFF: avatarUse (people in films, clips, stickers, stories and pictures; avatar_use.py) and studioVoice (words read aloud in Studio; studio_voice.py).
On purpose no setting: the small word in a film with one's own avatar or a made voice. A story has no other label."""
KEY, VOICE = "avatarUse", "studioVoice"
META_ROWS = {KEY: ("glow", "LoopVib15", "privacy", ["aiLabels"]), VOICE: ("glow", "LoopVib15", "normal", ["studioJobs", "aiLabels"])}
P = "defaults.avatar."
PLACES = {"films": "Films", "clips": "Talking clips", "stickers": "Stickers", "stories": "Stories", "pictures": "Ad pictures"}; WHO = {"mine": "My avatar", "ours": "Our people"}
# (setting, label, type, default, help, limits)
_USE = [
    ("places", "People in what you make: where", "multi", list(PLACES.values()), "Each place also needs its own switch.", {"options": list(PLACES.values())}),
    ("who", "People in what you make: whom", "multi", list(WHO.values()), "My avatar also needs the switch My own avatar.", {"options": list(WHO.values())}),
    ("most", "People in one film, at most", "int", 2, "How many drawn people may stand in one film.", {"min": 1, "max": 4}),
    ("sets", "Own avatar: kinds of clothes kept as pictures", "int", 4, "For each our server keeps 4 drawn pictures for that person alone. The oldest goes first.", {"min": 1, "max": 8}),
    ("fallMost", "Falling shapes on a film at once, at most", "int", 24, "Petals, stars, rain. 0 means never.", {"min": 0, "max": 60}),
]
_VOICE = [
    ("voiceLetters", "Words to voice: letters in one go, at most", "int", 1500, "A long text takes our server longer.", {"min": 200, "max": 5000}),
    ("voiceGap", "Words to voice: pause between two sentences", "int", 35, "In hundredths of a second.", {"min": 0, "max": 150}),
]
SETTINGS = [(P + s, "glow", label, kind, default, f"features.{k}: {help}", more) for k, rows in ((KEY, _USE), (VOICE, _VOICE)) for s, label, kind, default, help, more in rows]
NS = "avataruse"
BY_PERSON = {NS: "which drawn pictures of their own avatar our server keeps for them, and when they said yes"}
GIVEN = {NS: (["{u}"], ("yes", "words", "sets", "at"))}
NAV = {w: ("StudioTemplates", "ready-made films", KEY) for w in ("film with a person", "video with a person", "talking film", "film with my avatar", "video with my avatar")}
