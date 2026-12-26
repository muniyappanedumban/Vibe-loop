"""What the checks of a drawn person are called (tools/people3d/check.py gives only keys and numbers). Only words, so scripts/shipped_assets.py can use it without the app."""
SAYS = {"eyesSame": "Both eyes are alike", "eyesOpen": "The eyes are open", "lidsOnEyes": "The lids lie on the eyes", "eyesShut": "The eyes can shut", "mouthShut": "The mouth can shut", "mouthTalk": "The mouth opens to talk", "mouthLaugh": "The mouth opens to laugh",
        "even": "Left and right are alike", "finite": "Every point is a number", "flat": "No crushed faces", "adult": "A grown-up of 18 to 30", "dressed": "Dressed", "described": "Described in words", "frame": "The head has room",
        "skinPicture": "The picture of the skin is whole", "bones": "Every point hangs on a near bone", "movements": "All movements work on this body", "file3d": "The 3D file has bones, face shapes and the skin picture"}


def says(key: str, ok: bool) -> str:
    t = "The movement stays small" if key.startswith("moves_") else SAYS.get(key)
    return key if t is None else t if ok else "Not yet: " + t[0].lower() + t[1:]
