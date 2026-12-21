"""vl9 22 Dec VibeMap rows: crowd marks expire, hours need words, each kind has its own switch (OFF)."""
from app import map_marks as MM, config_resolver as CR


def test_kinds_have_own_switches_off():
    assert MM.OWN == {"crowd": "mapCrowds", "hours": "mapHours"} and set(MM.OWN) <= set(MM.KINDS)
    for k in ("mapCrowds", "mapHours", "mapOfflineSize", "mapFlyThrough", "photo360", "speedAlert", "landingCounter", "landingLanguages", "landingStories"):
        assert CR.BASE["features"].get(k) is False, k
    assert MM.CROWD_MS == 6 * 3600 * 1000
