"""The 25 parts around festivals and avatars, as plain data for the card Avatars on Studio Tools. Nothing here switches anything: each row points at the part that does the work, and shows that part's own switch.
now: "built"; "program": the code is there and waits for the program the owner puts on the server; "later": not built. listed() says "later" as well while a part's switch or file is not in this version, so a row never promises
what is missing. Files are named from the root of the repository."""
import pathlib

F, MV, W = "festivalLooks", "myAvatar", "avatarWorkshop"; D = "backend/app/data/"; T = "tools/people3d/"
# number, group, name, line, switch, file, now, page
PARTS = (
    (1, "Festivals", "Knows Indian festivals", "Which festivals there are, of which kind, and in which states.", F, "backend/app/festival_looks.py", "built", "festivals"),
    (2, "Festivals", "Holiday calendar", "National, bank and state days of the year, each with where it was read.", F, D + "festival_dates.json", "built", "festivals"),
    (3, "Festivals", "Customs by state", "Each state sees its own festivals and greets in its own languages.", F, D + "festivals.json", "built", "festivals"),
    (4, "Festivals", "Checks festival days", "A moving day shows only after staff confirmed it.", F, "backend/app/festival_looks.py", "built", "festivals"),
    (5, "Festivals", "Festival look of the app", "Colours made readable by day and by night.", F, "backend/app/festival_looks.py", "built", "festivals"),
    (6, "Festivals", "Same look on every screen", "One look for all screens, back to normal by itself.", F, "backend/app/config_resolver.py", "built", "festivals"),
    (7, "Festivals", "Ready festival words", "Greetings and captions that people can change before they post.", F, "backend/app/festival_looks.py", "built", "festivals"),
    (8, "Festivals", "Greetings in Indian languages", "Words we are not sure of wait for somebody who speaks the language.", F, D + "festivals.json", "built", "festivals"),
    (9, "Festivals", "Festival movement", "Petals, lights or rain for some seconds, then still.", F, "mobile/src/components/Theme.tsx", "built", "festivals"),
    (10, "Festivals", "Indian festival drawings", "Our own drawings. Nothing bought or copied.", F, "backend/app/assets/live/g_fest.js", "built", "festivals"),
    (11, "Avatars", "Ready 3D people", "Invented people of 18 to 30 for a profile picture.", "avatarPeople", "backend/app/assets/people/CREDITS.md", "built", "studioadmin"),
    (12, "Avatars", "Avatar from one's own photo", "The phone works it out. The photo is not sent.", MV, "backend/app/my_avatar.py", "built", "rjiai"),
    (13, "Avatars", "Shape of a face", "Points of one's own face, worked out on the phone.", MV, "backend/app/assets/eye/face_fit.mjs", "built", "rjiai"),
    (14, "Avatars", "3D body", "Our scripts shape an invented person from a free body.", W, T + "human.py", "program", "studioadmin"),
    (15, "Avatars", "Skin and cloth", "Made by our own formulas. As pictures for other programs they are not ready yet.", W, T + "look.py", "program", "studioadmin"),
    (16, "Avatars", "Bones and face shapes", "In the BLEND file: sliders for the face and bones for head and arms.", W, T + "look.py", "program", "studioadmin"),
    (17, "Avatars", "Moving face", "Blinks, laughs and talks on the phone.", "avatarMoods", "mobile/src/lib/moods.ts", "built", "rjiai"),
    (18, "Avatars", "Lips that follow the voice", "Needs a program the owner puts on the server.", "rjiStudio", "backend/app/rji_avatar.py", "program", "rjiai"),
    (19, "Avatars", "Walk, wave and dance", "Movements of the whole body.", "avatarMove", "backend/app/live27/move.py", "built", "studioadmin"),
    (20, "Avatars", "3D workshop", "Runs our 3D scripts on our server, one job at a time.", W, "backend/app/people3d.py", "program", "studioadmin"),
    (21, "Avatars", "3D files and short films", "PNG and BLEND today. GLB, GLTF, FBX, OBJ and MP4 are not ready yet.", W, "backend/app/people3d.py", "program", "studioadmin"),
    (22, "Avatars", "How near it is", "Says good, fair or weak, and what to do about it.", MV, "mobile/src/lib/myAvatar.ts", "built", "rjiai"),
    (23, "Avatars", "Rights of every picture", "Owner, licence, version and end of each picture we ship.", "", "backend/app/rights.py", "built", "rights"),
    (24, "Avatars", "Agreement and privacy", "A stored yes that can be taken back. Then the avatar is deleted.", "", "backend/app/consents.py", "built", "privacy"),
    (25, "Avatars", "Checks a 3D person", "Looks at eyes, lids, mouth, both halves and crushed faces.", W, T + "check.py", "program", "studioadmin"),
)


def listed() -> list[dict]:
    from .config_resolver import BASE
    app = pathlib.Path(__file__).resolve().parent
    def there(sw: str, f: str) -> bool: return (not sw or sw in BASE["features"]) and (not f.startswith("backend/app/") or (app / f[len("backend/app/"):]).exists())      # the phone app and the tools are not on the server: a test looks for those
    return [{"n": n, "group": g, "name": name, "line": line, "key": sw if sw in BASE["features"] else "", "file": f, "now": now if there(sw, f) else "later", "page": page} for n, g, name, line, sw, f, now, page in PARTS]
