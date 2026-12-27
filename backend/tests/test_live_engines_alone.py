"""The live engines of LoopVib15's list, each by itself: with every other one ON and this one OFF the phone isn't told of it and RAJI doesn't open it; with only this
one ON (and what it stands on) both do; and who put it away for themselves is refused while others keep it. test_engines27.py looks at the list as a whole."""
import pytest
from app import engines27 as E, rji_chat as C
from app.feature_registry import META
from tests.conftest import login
from tests.test_more_switches_alone import sw      # noqa: F401

KEYS = """liquidVote litWindows liveDial livingTicket livingWindow longExposure materialMe mindFloor multiMe nextBall nightCurve nightRide partyBox pauseShop peakRibbon petStar photoCuts photoTable photoTrailer
photoTunnel pointRoom productDuel rajiOrb replyGalaxy riderHud roomKey roomRadar roundTable routeFilm sceneWords scoreScene scratchDeck shadowPose shopAisle skillReel stageLights stepInside stickyMarks storyLamp
struckMedal studioLight surpriseDish thirdUmpire timeSlice towerOfUs trendStorm tripGlobe typedAlive unboxMoment voiceSculpture wallPaint washFloor wayRace weekAura
balconyView bassRoom beatRain blindPick brightWay bubbleStuff callStage cameraRail captionClash cartBeat chatCinema chromeName cinemagraph circleAsk clothTouch colourStorm colourWheels contextLens craveMap crowdCharge
crowdLights danceTrail dayInSixty dishApart dishTable dollyZoom doorClock doorEye dreamPlace dronePreview dropCurtain endlessDive filmChoices filmPoster findEachOther fitFilm fitsRide flameDial foleyPads frontRow
goldenSeat groupMosaic groupSkyline groupStreet hallSeat holdYes holoPass hotSeat innerWorld jewelLight kitchenCity lightMixer""".split()
NEEDS = {e[0]: e[4] for e in E.ENGINES}

def under(key):
    """Everything a switch stands on, to the bottom."""
    out, more = set(), list(META[key][3])
    while more:
        k = more.pop()
        if k not in out: out.add(k); more += META[k][3] if k in META else []
    return out


@pytest.mark.parametrize("key", KEYS)
def test_a_live_engine_by_itself(client, riya, dated, sw, key):      # noqa: F811
    told = lambda h: client.get("/app-config", headers=h).json()["features"]; other = login(client, "u4@demo.vibeloop.app")      # noqa: E731
    def raji(f):
        if key in E.IN_PLACE: return None      # it stands in a chat, a call or on a post: no page to open
        r = C.take_me("open " + E.WORDS[key][0], lambda k: f.get(k) is True) or {}; return r.get("route") == "Engines" and r["params"] == {"kind": key}
    sw("extensions", True)
    for k in {*E.NEW_KEYS, *(n for e in E.NEW_KEYS for n in under(e))}: sw(k, k != key)
    f = told(riya); assert f.get(key) is not True and not raji(f) and sum(f.get(k) is True for k in E.NEW_KEYS) >= 100
    for k in E.NEW_KEYS: sw(k, k in (key, *NEEDS[key]))
    f = told(riya); assert f[key] is True and raji(f) in (True, None) and [k for k in E.NEW_KEYS if f.get(k) is True and k not in NEEDS[key]] == [key]
    if NEEDS[key]: sw(NEEDS[key][-1], False); assert told(riya).get(key) is not True; sw(NEEDS[key][-1], True)      # what it stands on is off: so is this
    try:
        r = client.put(f"/me/extensions/{key}", headers=riya, json={"on": False}); assert r.status_code == 200, r.text
        assert told(riya).get(key) is not True and told(other)[key] is True      # put away by one person only
    finally: client.put(f"/me/extensions/{key}", headers=riya, json={"on": True})
