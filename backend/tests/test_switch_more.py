"""Switches of videos, profiles, chats, uploads and the website, each by itself: off and all the others on, it is closed; on, it works once; a person it isn't for is refused.
The second table: parts that live only in the app. The server's part is to tell each phone the right answer, and to let nobody but staff change it."""
import pytest
from app import config, models as M, profile_post_more as PP, videos_more as V, web_properties as W
from app.all_business import CLAIM
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_ad_creatives import PNG
from tests.test_social_more import apart, who
pytestmark = pytest.mark.usefixtures("dated")
NOBODY = {"Authorization": "Bearer nobody"}

@pytest.fixture
def x(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    class X: pass
    x = X(); x.c, x.riya = client, riya; x.put = lambda k, v: (monkeypatch.setitem(BASE["features"], k, v), cache.clear())
    for k in (*CASES, "sounds"): x.put(k, True)
    x.a, a = who(client, 1); x.b, _ = who(client, 2); apart("usr_riya", a, friends=True); x.cid = client.post("/conv", headers=riya, json={"members": [a]}).json()["id"]; x.handle = client.get("/me", headers=riya).json()["handle"]
    with SessionLocal() as db:
        for i in ("sw_a", "sw_b"): db.merge(M.Post(id=i, author_id="usr_riya", kind="motion", text=i, media_url=f"/media/{i}.mp4", media_kind="video", audience="public", at=M.now_ms()))
        db.merge(M.KV(ns=CLAIM, key="p1:usr_riya", value={"state": "yes", "place": "p1", "name": "Selvi Foods"})); db.commit()
    monkeypatch.setattr(PP, "place_of", lambda db, pid: {"id": pid, "name": "Hogenakkal", "kind": "sight"})
    yield x
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns == CLAIM, M.KV.key == "p1:usr_riya")); db.commit()
    cache.clear()

is_ = lambda *codes: lambda r: r.status_code in codes      # noqa: E731
OK, GONE = is_(200), is_(404)
def call(method, path, body=None): return lambda x, h: x.c.request(method, path.format(x=x), headers=h, **({"json": body} if body is not None else {}))
def send(kind): return lambda x, h: x.c.post("/media", headers=h, files={"file": ("a.png", PNG, "image/png") if kind == "image" else ("a.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64, "video/mp4")})
def site(x, h):
    with SessionLocal() as db: return W.landing_off(db)
shown = lambda key: (call("GET", "/posts/sw_a/video-more"), "riya", lambda r: key in r.json()["parts"], lambda r: r.status_code == 200 and key not in r.json()["parts"], call("GET", "/posts/sw_a/video-more"), None)      # noqa: E731
part = lambda name: (site, "riya", lambda r: name not in r, lambda r: name in r, call("PUT", "/admin/config/base", {}), "riya")      # noqa: E731
UPLOAD_OFF = lambda r: r.status_code == 403 and "switched off" in r.text      # noqa: E731
# switch: (what is done, who does it, works, closed, what the wrong person tries, who that is)
CASES = {
    "vidSpeedMemo": (call("PUT", "/me/videos/prefs", {"channel": "usr_riya", "speed": 1.5}), "a", OK, GONE, call("PUT", "/me/videos/prefs", {"channel": "usr_riya", "speed": 1.5}), None),
    "vidDataSaver": (call("PUT", "/me/videos/prefs", {"dataSaver": True}), "a", OK, GONE, call("PUT", "/me/videos/prefs", {"dataSaver": True}), None),
    "vidShelf": (call("POST", "/me/videos/shelf/sw_a"), "a", OK, GONE, call("POST", "/me/videos/shelf/sw_a"), None),
    "vidTrailer": (call("PUT", "/me/channel/trailer", {"postId": "sw_a"}), "riya", OK, GONE, call("PUT", "/me/channel/trailer", {"postId": "sw_a"}), "a"),
    "vidShortsLink": (call("PUT", "/posts/sw_a/long", {"longId": "sw_b"}), "riya", OK, GONE, call("PUT", "/posts/sw_a/long", {"longId": "sw_b"}), "a"),
    **{k: shown(k) for k in ("vidMuteCaps", "vidSameChannel", "vidTogether", "vidFeedSound")},
    "pinnedQ": (call("PUT", "/me/profile/more", {"question": "Tea or coffee?"}), "riya", OK, GONE, call("POST", "/people/{x.handle}/question/answer", {"text": "Tea"}), "riya"),
    "crowdVote": (call("POST", "/me/draft-votes", {"a": "Morning", "b": "Evening"}), "riya", OK, GONE, call("GET", "/draft-votes/dv_nobody"), "b"),
    "placeCard": (call("PUT", "/posts/sw_a/place", {"place": "tp1"}), "riya", lambda r: r.json()["place"]["name"] == "Hogenakkal", GONE, call("PUT", "/posts/sw_a/place", {"place": "tp1"}), "a"),
    "verifiedPlace": (call("GET", "/people/{x.handle}/more"), "a", lambda r: r.json()["verifiedPlace"]["name"] == "Selvi Foods", lambda r: r.status_code == 200 and "verifiedPlace" not in r.json(), call("GET", "/people/{x.handle}/more"), None),
    "allChatFiles": (call("GET", "/me/files/all"), "riya", OK, GONE, call("GET", "/me/files/all"), None),
    "listenTogether": (call("GET", "/conv/{x.cid}/listen"), "riya", OK, GONE, call("GET", "/conv/{x.cid}/listen"), "b"),
    "friendPhotos": (call("PUT", "/posts/sw_a/friend-photos", {"on": True}), "riya", OK, GONE, call("PUT", "/posts/sw_a/friend-photos", {"on": True}), "a"),
    "photoUploads": (send("image"), "riya", OK, UPLOAD_OFF, send("image"), None),
    "videoUploads": (send("video"), "riya", lambda r: "switched off" not in r.text, UPLOAD_OFF, send("video"), None),      # these bytes are no real film: what comes after the switch may still refuse them
    "copyrightFlow": (call("GET", "/me/copyright"), "riya", OK, is_(403, 404), call("GET", "/me/copyright"), None),
    "landingFaq": part("faq"), "landingLogin": part("login"), "landingTour": part("tour"), "landingOtherApps": part("otherApps"),
}

@pytest.mark.parametrize("key", CASES)
def test_closed_when_off_works_when_on_and_not_for_the_wrong_person(x, key):
    do, who_, works, closed, wrong, stranger = CASES[key]; head = lambda n: getattr(x, n) if n else NOBODY; tell = lambda r: (key, getattr(r, "status_code", r), getattr(r, "text", "")[:300])      # noqa: E731
    x.put(key, False); r = do(x, head(who_)); assert closed(r), tell(r)
    x.put(key, True); r = do(x, head(who_)); assert works(r), tell(r)
    r = wrong(x, head(stranger)); assert r.status_code in (401, 403, 404), tell(r)

APP = ("adCards", "adLeadForm", "adworks.guide21", "callFilters", "callEffects", "callSayName", "demoMode", "fontChoice", "handsFreeVideos", "homeDistrict", "linksOpened", "notifTypes",
       "playerAutoplay", "playerCaptions", "playerSoundOn", "playerSpeedChip", "proPassport", "uploadQualityEach", "videoControls", "watchHistory")

@pytest.mark.parametrize("key", APP)
def test_the_phone_is_told_and_only_staff_may_change_it(x, key):
    def told():
        f = x.c.get("/app-config", headers=x.riya).json()["features"]
        for k in ([key] if key in f else key.split(".")): f = f.get(k) if isinstance(f, dict) else None
        return f
    under = {"adCards": "ads", "adLeadForm": "ads", "adworks.guide21": "adsManager", "watchHistory": "library"}.get(key)      # the main switch it stands on
    if under: x.put(key, True); x.put(under, False); assert told() is not True; x.put(under, True)
    x.put(key, False); assert told() is not True
    x.put(key, True); assert told() is True, key
    assert x.c.put("/admin/config/base", headers=x.riya, json={"features": {key: False}}).status_code in (401, 403) and told() is True

def test_the_ten_video_parts_are_all_here(): assert set(V.PARTS) - {"vidClip"} <= set(CASES)      # vidClip: test_videos_more
