"""Finishing a Studio film: a sound on every cut, a closing card, all shapes at once (studio_finish; switches studioCutSounds, studioEndCard, studioAllShapes, OFF)."""
import json, os, subprocess
import pytest
from app import models as M, studio_finish as SFN, studio_jobs as SJ, studio_project as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_studio_project import FF, engine, make, real, save, video  # noqa: F401  (engine: the autouse fixture of the project tests)

WISH = {"cutSound": "pop", "endCard": {"name": "Riya", "line": "See you at the river"}, "shapes": ["1:1", "16:9", "9:16"]}


def on(monkeypatch, *keys):
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)


def job_of(jid: str) -> dict:
    with SessionLocal() as db: return db.get(M.KV, (SJ.NS, jid)).value


def test_off_by_default_the_film_is_still_made_without_them(client, riya):
    a = video(); d = save(client, riya, {"shape": "9:16", "clips": [{"url": a, "end": 2}, {"url": a, "end": 1}]}, "proj_fin1")
    r = make(client, riya, d, **WISH); assert r.status_code == 200, r.text; j = r.json()
    assert "more" not in j; p = job_of(j["id"])["params"]; assert "cutSound" not in p and "endCard" not in p and "shapes" not in p


def test_the_other_shapes_are_their_own_jobs_and_the_wishes_travel_with_the_job(client, riya, monkeypatch):
    on(monkeypatch, *SFN.SW)
    a = video(); d = save(client, riya, {"shape": "9:16", "clips": [{"url": a, "end": 2}, {"url": a, "end": 1}]}, "proj_fin2")
    j = make(client, riya, d, **WISH).json(); assert len(j["more"]) == 2, j
    p = job_of(j["id"])["params"]; assert p["cutSound"] == "pop" and p["endCard"] == {"name": "Riya", "line": "See you at the river"} and p["shape"] == "9:16" and "shapes" not in p
    shapes = []
    for kid in j["more"]:
        k = job_of(kid); shapes.append(k["params"]["shape"]); assert k["type"] == "project" and k["status"] == "queued" and k["owner"] == "usr_riya" and not k.get("more") and k["params"]["cutSound"] == "pop"
        with SessionLocal() as db: assert db.get(M.KV, (SP.DOC, kid)).value["doc"]["shape"] == k["params"]["shape"]
        assert client.get(f"/studio/jobs/{kid}", headers=riya).json()["status"] == "queued"      # each can be looked at and stopped alone
    assert sorted(shapes) == ["16:9", "1:1"]
    assert client.get(f"/studio/jobs/{j['id']}", headers=riya).json()["more"] == j["more"]
    bad = make(client, riya, d, shapes=["3:4"]); assert bad.status_code == 422


def test_a_person_or_staff_hides_a_part_and_the_wish_is_left_out_without_a_word(client, riya, admin, monkeypatch):
    on(monkeypatch, *SFN.SW)
    a = video(); d = save(client, riya, {"shape": "9:16", "clips": [{"url": a, "end": 2}, {"url": a, "end": 1}]}, "proj_fin4")
    assert client.put("/studio/mine", headers=riya, json={"off": ["endCard", "allShapes"]}).status_code == 200      # the person, for themselves
    j = make(client, riya, d, **WISH).json(); p = job_of(j["id"])["params"]
    assert p["cutSound"] == "pop" and "endCard" not in p and "more" not in j
    r = client.put("/admin/config/base", headers=admin, json={"studioTools": {"project": {"parts": {"cutSounds": False}}}}); assert r.status_code == 200, r.text      # staff, for everyone
    assert client.post(f"/studio/jobs/{j['id']}/cancel", headers=riya).status_code == 200      # one video at a time: stop the first before the next
    d2 = save(client, riya, {"shape": "9:16", "clips": [{"url": a, "end": 2}, {"url": a, "end": 1}]}, "proj_fin5")      # a new project: the queued job above would be answered again for the same wish
    j = make(client, riya, d2, **WISH).json(); assert "cutSound" not in job_of(j["id"])["params"]
    lim = client.get("/studio/limits", headers=riya).json(); assert lim["parts"]["cutSounds"] is False and lim["parts"]["endCard"] is False and lim["parts"]["allShapes"] is False


def test_cut_sounds_lie_on_every_cut_but_the_first_and_the_card_is_drawn():
    p = SP.read({"v": 2, "shape": "9:16", "clips": [{"url": "/media/a1.mp4", "end": 2}, {"url": "/media/a1.mp4", "end": 1, "join": "fade"}, {"url": "/media/a1.mp4", "end": 1.5}]})
    starts, total = SP.starts_of(p); rows = SFN.cut_sounds(p, "/tmp/cut.wav")
    assert [r["at"] for r in rows] == starts[1:] and all(r["until"] <= total and r["gain"] < 0 and r["duck"] is False for r in rows) and len(rows) == 2
    for k in SFN.SOUNDS: assert SFN.cut_sound_args(k, "x.wav")[:2] == ["-f", "lavfi"] and "afade" in SFN.cut_sound_args(k, "x.wav")[3]
    with pytest.raises(KeyError): SFN.cut_sound_args("bang", "x.wav")
    class O: display_name = "Riya R"; handle = "riya"
    assert SFN.card_for({"endCard": {"name": "", "line": " hi "}}, O()) == {"name": "Riya R", "line": "hi"} and SFN.card_for({}, O()) is None
    from PIL import Image
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        f = SFN.draw_card({"name": "Riya", "line": "See you at the river, when the rain is over and the boats are back"}, 480, 854, os.path.join(t, "c.png"))
        with Image.open(f) as im:
            assert im.size == (480, 854); px = im.convert("L").getdata(); assert max(px) > 200 and min(px) < 60      # words on a dark ground
    c = SFN.card_clip(); assert c.kind == "photo" and c.url == SFN.CARD_URL and c.length == SFN.CARD_SEC


@real
def test_a_film_with_cut_sounds_and_a_card_is_three_seconds_longer(client, riya, monkeypatch):
    from app.render import media_dir
    on(monkeypatch, "studioCutSounds", "studioEndCard")
    a = video(3); d = save(client, riya, {"shape": "9:16", "clips": [{"url": a, "end": 2}, {"url": a, "start": 1, "end": 2.5}]}, "proj_fin3")
    j = make(client, riya, d, cutSound="ding", endCard={"name": "", "line": "Thanks for watching"}).json()
    with SessionLocal() as db: assert SJ.run_once(db) == 1, client.get(f"/studio/jobs/{j['id']}", headers=riya).json()
    r = client.get(f"/studio/jobs/{j['id']}", headers=riya).json(); assert r["status"] == "done", r
    assert {c["key"]: c["ok"] for c in r["checks"]} == {"length": True, "size": True, "black": True, "sound": True, "words": True}, r["checks"]
    f = os.path.join(media_dir(), r["out"][7:]); info = json.loads(subprocess.run([os.path.join(os.path.dirname(FF), "ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", f], capture_output=True, text=True).stdout)["streams"]
    want = SP.seconds(SP.read(d["body"])) + SFN.CARD_SEC; assert len(info) == 2 and all(abs(float(s["duration"]) - want) < 0.15 for s in info), (info, want)
    with SessionLocal() as db: assert db.get(M.KV, (SP.DOC, j["id"])) is None      # the card never lands in the person's project
    assert "endcard" not in json.dumps(client.get(f"/me/drafts/{d['id']}", headers=riya).json())
