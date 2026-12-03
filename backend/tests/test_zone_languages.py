"""C/13: a country or zone offers fewer languages, never more than the whole app, and always the default one."""
from app import config_resolver as R

def offered(layers, zone="IN-SOUTH"): return R.resolve_with(layers, "IN", zone, "starter", "en", langs={"available": ["en", "hi", "ta", "te"], "default": "en"})["languages"]["available"]

def test_a_zone_offers_fewer_languages():
    z = {"zone:IN-SOUTH": {"languages": {"available": ["ta", "te", "bn"]}}}
    assert offered({}) == ["en", "hi", "ta", "te"] and offered(z) == ["en", "ta", "te"] and offered(z, "IN-NORTH") == ["en", "hi", "ta", "te"]
    assert offered({**z, "country:IN": {"languages": {"available": ["hi", "ta"]}}}) == ["en", "ta"]
    assert offered({"zone:IN-SOUTH": {"languages": {"available": []}}}) == ["en", "hi", "ta", "te"]      # empty: not set

def test_only_known_codes_are_accepted():
    bad = lambda v: R.validate_layer("zone:IN-SOUTH", {"languages": {"available": v}}, {})   # noqa: E731
    assert bad(["ta", "xx"]) and bad("ta") and bad(["ta"]) is None
    old = {"languages": {"available": ["xx"]}}; assert R.validate_layer("zone:IN-SOUTH", {**old, "features": {"polls": True}}, {"zone:IN-SOUTH": old}) is None      # saved earlier
