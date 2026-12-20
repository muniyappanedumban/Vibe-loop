"""Face lenses (owner 5 Dec 2026: build them, admin ON/OFF). features.faceLenses, OFF by default, plus one switch per lens
(features.faceLens_<id>, each OFF and needing faceLenses), so the admin can offer some lenses and not others, per layer
(all, region, city, plan, language, person) like every other switch.

The face is found ON THE PHONE (a face-detection package the owner still has to approve in tab vibeloop4); no picture,
face shape or landmark ever reaches the server, so there is nothing here to store, export or erase. Until the package is
in the app build, the app says lenses aren't available on this phone even with the switches on."""
from .config_resolver import BASE
from .feature_registry import META

LENSES = ("shades", "crown", "catEars", "bindi", "moustache", "halo", "flowerCrown", "stars", "laceMask", "sugarSkull", "roseCrown", "tiger")      # last four: 3D-look masks (owner 20 Dec)

BASE["features"].setdefault("faceLenses", False)
META["faceLenses"] = ("glow", "vibeloop6", "normal", [])
for _l in LENSES:
    BASE["features"].setdefault(f"faceLens_{_l}", False)
    META[f"faceLens_{_l}"] = ("glow", "vibeloop6", "normal", ["faceLenses"])
