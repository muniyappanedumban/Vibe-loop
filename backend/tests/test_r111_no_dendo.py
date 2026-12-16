"""R111 (owner, 2 Dec): the name "Dendo" appears nowhere a person reads from the server. Allowed, until the owner decides: the support
address support@dendo.store and the staging domains *.dendoadd.in (R111a). Everything else in backend/app and backend/tests is refused, code
names included; the retired app-family listing is "retired1" (migration a9b1c3d5e7f8 moves stored data), OFF."""
import pathlib, re

ALLOWED = re.compile(r"support@dendo\.store|dendoadd\.in", re.I)      # R111a: only the support address and the domains stay (owner)
GST = re.compile(r"gstLegalName|gst_legal_name", re.I)                    # R111b (owner): the GST invoice seller's legal name stays "DENDO" (legal.gstLegalName)

OWN = ("own_apps.py", "shop_own_apps.py", "test_own_apps.py", "test_shop_own_apps.py")      # owner, 16 Dec: our own apps Dendo and Nxa Ride are opened inside LoopVib; their rows and ids live in these files and in data/own_apps.json only


def test_no_dendo_in_server_text():
    bad = []
    for p in sorted([*pathlib.Path("app").rglob("*.py"), *pathlib.Path("tests").rglob("*.py"), *pathlib.Path("migrations").rglob("*.py")]):
        if p.name in OWN or p.name.startswith("test_r111_no_dendo") or p.name == "a9b1c3d5e7f8_r111_retire_listing_key.py": continue
        # (owner, 13 Dec: the one exception is RAJI's fixed answer when a person asks who made the app; its words live in app/data/raji_facts.json, not in any .py)      # the guards (this one and vibeloop8's scripts guard) and the migration name it to remove it
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if GST.search(line): continue                                   # a GST legal-name line: allowed by R111b
            if re.search("dendo", ALLOWED.sub("", line), re.I): bad.append(f"{p}:{i}: {line.strip()[:120]}")
    assert not bad, bad


def test_the_retired_listing_stays_off():
    from app import routes_app_family as AF
    import json
    src = pathlib.Path(AF.__file__).read_text(encoding="utf-8")
    assert '"retired1": {"name": "Retired listing"' in src and '"enabled": False, "order": 1' in src
