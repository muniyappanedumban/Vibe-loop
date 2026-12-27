"""Creator Studio 1.0, part 2: what is in a file, and the plan made from it."""
import os, pytest
from app import models as M, studio_jobs as SJ, studio_smart as SS, studio_project as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_studio_project import FF, engine, make, put, real, save, video  # noqa: F401


@pytest.fixture(autouse=True)
def smart(engine, monkeypatch):      # noqa: F811
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "studioSmart", True); cache.clear()


def said(*lines):
    """("text", from) → words of 0.3 s each"""
    return [{"w": w, "at": round(a + i * 0.3, 2), "until": round(a + i * 0.3 + 0.28, 2), "sure": 0.9} for t, a in lines for i, w in enumerate(t.split())]


U = "/media/a1.mp4"
def proj(**kw): return SP.read({"v": 2, "clips": [{"url": U, "end": 40}], **kw})


def test_quiet_is_measured_against_the_files_own_noise():
    loud, still = [-18.0] * 30, [-55.0] * 20
    assert SS.quiet_parts(loud + still + loud) == ([[3.0, 5.0]], False)
    assert SS.quiet_parts([x + 25 for x in loud] + [-32.0] * 20 + loud)[0] == [[3.0, 5.0]]      # a noisy street: its pauses are found too
    assert SS.quiet_parts([-30.0] * 100) == ([], False) and SS.quiet_parts([-70.0] * 100) == ([], True) and SS.quiet_parts([]) == ([], True)


def test_the_sentence_in_tamil_tanglish_hindi_and_english():
    assert SS.asked("Remove long pauses, keep the best take and add Tamil words, make it 12 seconds") == {"pauses": True, "takes": True, "words": True, "seconds": 12}
    assert SS.asked("music korai, reel ah maathu").keys() == {"softer", "tall"} and SS.asked("இசையை குறை")["softer"] and SS.asked("चुप हिस्से हटाओ")["pauses"] and SS.asked("2 minutes")["seconds"] == 120
    assert SS.asked("") == {} and SS.asked("$(rm -rf /); --exec") == {}


def test_best_take_fillers_and_a_word_that_is_hard_to_hear_stays():
    w = said(("the boat leaves at", 0), ("um the boat leaves at nine tomorrow.", 3), ("the boat leaves at nine tomorrow.", 7), ("we take the night train home.", 12)); w[-1]["sure"] = 0.05
    g = SS.takes_of(SS.lines_of(w)); assert len(g) == 1 and g[0]["lines"] == [0, 1, 2] and g[0]["keep"] == 2
    s = SS.plan_of(proj(), {U: {"words": w, "quiet": [[14, 20]], "sec": 40}}, {}, "", None); assert [x["kind"] for x in s] == ["takes", "pauses", "words"]
    cuts = [e for x in s for e in x["edits"] if e["op"] == "cut"]; assert not any(c["from"] < 13.4 and c["to"] > 12 for c in cuts)
    assert s[1]["saves"] == pytest.approx(5.6) and "um" not in " ".join(i["text"] for i in s[2]["edits"][0]["items"])
    assert "fillers" in [x["kind"] for x in SS.plan_of(proj(), {U: {"words": said(("so um we go home now.", 1)), "quiet": []}}, {}, "", None)]


def test_a_pause_with_a_word_in_it_is_not_cut_and_nothing_is_invented():
    assert SS.plan_of(proj(), {U: {"words": said(("hello", 5)), "quiet": [[3, 8]], "sec": 40}}, {}, "pauses", None) == []
    assert SS.plan_of(proj(), {}, {"/media/b1.mp4": "boat"}, "captions and b-roll", None) == []


def test_extra_clips_only_where_the_name_is_said_and_style_and_length():
    v = {U: {"words": said(("the boat leaves at nine.", 2)), "quiet": []}}; s = SS.plan_of(proj(), v, {"/media/b1.mp4": "boat-2", "/media/c1.mp4": "IMG_20251210", U: "x"}, "add extra clips, make it 20 seconds", {"id": "st_1", "name": "Calm", "capWords": 2})
    assert [x["kind"] for x in s] == ["extra", "style", "length"] and [e["src"] for e in s[0]["edits"]] == ["/media/b1.mp4"] and s[2]["saves"] == 20


def test_heard_words_from_the_readers_own_answer():
    d = {"transcription": [{"text": " Good", "offsets": {"from": 100, "to": 400}, "tokens": [{"text": "[_BEG_]", "p": 1}, {"text": " Good", "p": 0.5}]}, {"text": " [Music]", "offsets": {"from": 400, "to": 900}}, {"text": ".", "offsets": {}}]}
    assert SS.heard_words(d) == [{"w": "Good", "at": 0.1, "until": 0.4, "sure": 0.5}]


def test_styles_are_the_persons_own_and_count_up(client, riya):
    s = client.put("/studio/styles", headers=riya, json={"name": "Fast", "capWords": 3}).json(); s2 = client.put("/studio/styles", headers=riya, json={"id": s["id"], "name": "Fast", "capWords": 2}).json()
    assert (s["version"], s2["version"], s2["was"][0]["capWords"]) == (1, 2, 3) and client.put("/studio/styles", headers=riya, json={"id": "st_00000000", "name": "x"}).status_code == 404
    gone = client.delete(f"/studio/styles/{s['id']}", headers=riya)
    assert gone.status_code == 200 and client.get("/studio/styles", headers=riya).json()["items"] == []


def test_learning_says_how_sure_it_is():
    f = {"sec": 30, "shots": [2, 4, 6, 8, 10, 12, 14], "look": {"light": 115, "colour": 40}, "quiet": [], "silent": False}; got = {x["key"]: x for x in SS.learnt([f, f, f])}
    assert got["shotSec"] == {"key": "shotSec", "value": 2, "sure": "sure"} and "wordsPerMinute" not in got and SS.learnt([{"sec": 5, "shots": []}])[0]["sure"] == "unsure"


@real
def test_a_file_is_looked_through_once_and_only_by_its_owner(client, riya):
    a = video(6); theirs = video(2, owner="usr_admin"); d = save(client, riya, {"clips": [{"url": a, "end": 6}], "files": [{"url": a, "name": "a"}]}, "proj_look1")
    assert client.post("/studio/look", headers=riya, json={"urls": [theirs]}).status_code == 404 and client.post("/studio/look", headers=riya, json={"urls": ["/etc/passwd"]}).status_code == 400
    assert client.post("/studio/look", headers=riya, json={"urls": [a]}).json()["items"][a]["state"] == "queued"; client.post("/studio/look", headers=riya, json={"urls": [a]})
    with SessionLocal() as db: assert SJ.run_once(db) == 1
    v = client.get("/studio/look", params={"urls": a}, headers=riya).json()["items"][a]; assert v["state"] == "done" and v["strip"]["n"] == 6 and v["strip"]["img"].startswith("data:image/jpeg") and len(v["wave"]) >= 55 and v["silent"] is False and v["words"] is None
    assert not any(j["type"] == "project_look" for j in client.get("/studio/jobs", headers=riya).json()["items"])
    r = client.post(f"/studio/projects/{d['id']}/plan", headers=riya, json={"text": "tall please"}).json(); assert r["steps"] == [] and r["unseen"] == [] and r["speech"] is False
    with SessionLocal() as db: SJ.erase(db, "usr_riya"); db.commit(); assert db.get(M.KV, (SS.NS, a[7:].split(".")[0])) is None


def test_long_to_short_takes_lively_parts_and_never_half_a_word():
    wave = [20] * 60 + [90] * 25 + [20] * 35; w = [{"w": "hello", "at": 59.5, "until": 60.5, "sure": 1}]
    got = SS.shorts_of({"sec": 120, "wave": wave, "shots": [60, 85], "quiet": [], "silent": False, "words": w}); assert got and all(not (59.5 < g[k] < 60.5) for g in got for k in ("from", "to")) and any(g["from"] >= 59 and g["to"] <= 90 for g in got)
    assert SS.shorts_of({"sec": 20, "wave": [50] * 20, "silent": False}) == [] and SS.shorts_of({"sec": 200, "wave": [], "silent": True}) == []


def test_my_brand_takes_only_an_own_picture(client, riya):
    logo, hers = put("image", "png", "image/png", None), put("image", "png", "image/png", None, owner="usr_admin"); go = lambda **b: client.put("/studio/brand", headers=riya, json=b).status_code      # noqa: E731
    assert go(name="Clay", logo=logo, colours=["#112233"]) == 200 and client.get("/studio/brand", headers=riya).json()["logo"] == logo
    assert go(logo=hers) == 404 and go(colours=["red"]) == 400 and go(logo=put("video", "mp4", "video/mp4", None, 4)) == 400


def test_a_pause_that_was_taken_out_is_not_offered_again():
    u = "/media/a.mp4"; seen = {u: {"quiet": [[3, 6]], "words": [], "silent": False}}
    def steps(*clips): return [s for s in SS.plan_of(SP.read({"v": 2, "clips": [{"url": u, **c} for c in clips]}), seen, {}, "take out the pauses", None) if s["kind"] == "pauses"]
    assert steps({"start": 0, "end": 10})[0]["saves"] == 2.6 and steps({"start": 0, "end": 10, "speed": 2})[0]["saves"] == 1.3
    assert steps({"start": 0, "end": 3.2}, {"start": 5.8, "end": 10}) == [] and steps({"start": 4, "end": 10})[0]["saves"] == 1.8


def test_a_persons_no_to_smart_help_stops_reading_speech(client, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    def own(v):
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "aiEnabled": v}; db.commit()
    def reads():
        with SessionLocal() as db: return SS.reads(db, db.get(M.User, "usr_riya"))
    try: assert reads() is True; own(False); assert reads() is False
    finally: own(True)


def test_ready_made_films_are_a_part_only_while_they_are_on(client, riya, admin):
    from tests.test_v5 import set_features
    keys = lambda: [x["key"] for x in client.get("/studio/mine", headers=riya).json()["items"]]      # noqa: E731
    set_features(client, admin, studioTemplates=False); assert "templates" not in keys() and "words" in keys()
    set_features(client, admin, studioTemplates=True); assert "templates" in keys(); set_features(client, admin, studioTemplates=False)


@real
def test_shorts_and_learning_use_only_what_was_looked_through(client, riya):
    """GET /studio/shorts says "not ready" until the file was looked through; POST /studio/styles/learn takes only the owner's videos, at least three."""
    a, b, c = video(6), video(6), video(6)
    assert client.get("/studio/shorts", params={"url": a}, headers=riya).json() == {"ready": False, "items": []}
    assert client.get("/studio/shorts", params={"url": video(2, owner="usr_admin")}, headers=riya).status_code == 404
    assert client.post("/studio/styles/learn", headers=riya, json={"urls": [a, b]}).status_code == 422                                   # fewer than three
    assert client.post("/studio/styles/learn", headers=riya, json={"urls": [a, b, put("image", "jpg", "image/jpeg", None)]}).status_code == 400      # a photo
    r = client.post("/studio/styles/learn", headers=riya, json={"urls": [a, b, c]}).json(); assert sorted(r["waiting"]) == sorted([a, b, c]) and r["found"] == []
    client.post("/studio/look", headers=riya, json={"urls": [a, b, c]})
    with SessionLocal() as db: assert SJ.run_once(db) >= 1
    s = client.get("/studio/shorts", params={"url": a}, headers=riya).json(); assert s["ready"] is True and isinstance(s["items"], list)
    r = client.post("/studio/styles/learn", headers=riya, json={"urls": [a, b, c]}).json(); assert isinstance(r["waiting"], list) and isinstance(r["found"], list) and all(set(x) >= {"key", "value", "sure"} for x in r["found"])
