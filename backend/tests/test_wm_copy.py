"""The free download carries the watermark in the picture itself. Off by default: the label only."""
import os, subprocess
import pytest
from app import config_resolver as R, models as M, render, wm_copy as W
from app.cache import cache
from app.db import SessionLocal

pytestmark = [pytest.mark.usefixtures("dated"), pytest.mark.skipif(not render.FFMPEG or not render.FFPROBE, reason="needs ffmpeg")]
MID = "a" * 20 + f"{int((os.environ.get('PYTEST_XDIST_WORKER') or 'gw0')[2:] or 0):04d}"      # one per worker: the media folder is shared by parallel workers

@pytest.fixture
def post(client, riya, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); [monkeypatch.setitem(R.BASE["features"], k, True) for k in ("mediaDownloads", "burnedWatermark")]; cache.clear()
    path = os.path.join(render.media_dir(), MID + ".png"); subprocess.run([render.FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:size=600x400", "-frames:v", "1", path], check=True)
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == W.NS).delete(); db.query(M.MediaFile).filter_by(scan_note=W.NOTE).delete(); db.merge(M.MediaFile(id=MID, owner_id="usr_riya", mime="image/png", size=1, kind="image", public=True, scan_status="clean"))
        p = M.Post(author_id="usr_riya", kind="photo", text="wm", hue=1, media=[{"url": f"/media/{MID}.png", "kind": "image"}]); db.add(p); db.commit(); pid = p.id
    client.put(f"/posts/{pid}/download-settings", json={"downloads": True}, headers=riya); yield pid
    cache.clear(); os.path.exists(path) and os.remove(path)

def get(client, h, pid): return client.get(f"/posts/{pid}/download", headers=h)
def row():
    with SessionLocal() as db: return dict(db.get(M.KV, (W.NS, MID)).value)

def test_off_the_label_only(client, admin, post, monkeypatch):
    monkeypatch.setitem(R.BASE["features"], "burnedWatermark", False); cache.clear(); r = get(client, admin, post).json(); assert r["burnedIn"] is False and MID in r["url"] and r["watermark"]

def test_made_once_and_served(client, admin, riya, post):
    r = get(client, admin, post); assert r.status_code == 409 and "being prepared" in r.json()["detail"] and "retry-after" not in r.headers and get(client, admin, post).status_code == 409
    assert W.run_pending() == 1 and W.run_pending() == 0; r = get(client, admin, post).json(); assert r["burnedIn"] is True and MID not in r["url"]
    f = client.get(r["url"]); assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg" and client.get(r["url"].split("?")[0]).status_code in (401, 403, 404)      # only by its signed link
    assert MID in get(client, riya, post).json()["url"]      # the author's own media: as it is
    with SessionLocal() as db: assert db.get(M.Post, post).media == [{"url": f"/media/{MID}.png", "kind": "image"}]

def test_a_new_name_makes_a_new_copy(client, admin, post):
    get(client, admin, post); W.run_pending(); old = row()["url"].split("/")[-1]
    with SessionLocal() as db: r = db.get(M.KV, (W.NS, MID)); r.value = {**r.value, "text": "@before · LoopVib"}; db.commit()
    assert "being prepared" in get(client, admin, post).json()["detail"] and not os.path.exists(os.path.join(render.media_dir(), old)); W.run_pending(); assert get(client, admin, post).json()["burnedIn"]

def test_a_broken_file_stops_after_three_tries(client, admin, post):
    get(client, admin, post); open(os.path.join(render.media_dir(), MID + ".png"), "w").close()
    assert W.run_pending(5) == 3 and row()["status"] == "failed" and get(client, admin, post).status_code == 409

def test_unused_copies_go_after_7_days(client, admin, post):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); assert W.sweep() == 0 and os.path.exists(f)
    with SessionLocal() as db: r = db.get(M.KV, (W.NS, MID)); r.value = {**r.value, "at": 1}; db.commit()
    assert W.sweep() == 1 and not os.path.exists(f)

def set_original(status):
    with SessionLocal() as db:
        f = db.get(M.MediaFile, MID)
        if status: f.scan_status = status
        else: db.delete(f)
        db.commit()

def test_a_blocked_original_takes_its_copy_with_it(client, admin, post):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); assert get(client, admin, post).status_code == 200
    set_original("blocked"); assert get(client, admin, post).status_code == 409 and not os.path.exists(f)

def test_blocked_while_it_is_made(client, admin, post, monkeypatch):
    get(client, admin, post); real = W.burn
    def burn(*a): real(*a); set_original("blocked")
    monkeypatch.setattr(W, "burn", burn); W.run_pending(5); assert not row().get("url")
    with SessionLocal() as db: assert db.query(M.MediaFile).filter_by(scan_note=W.NOTE).count() == 0

@pytest.mark.parametrize("status", ["blocked", None])
def test_the_clean_up_takes_it_when_the_original_is_blocked_or_gone(client, admin, post, status):
    get(client, admin, post); W.run_pending(); f = os.path.join(render.media_dir(), row()["url"].split("/")[-1]); set_original(status); assert W.sweep() == 1 and not os.path.exists(f)

def test_a_copy_takes_none_of_the_authors_space(client, admin, post):
    from app.transfer_limits import caps
    def used():
        with SessionLocal() as db: return caps(db, db.get(M.User, "usr_riya"))["used"]
    before = used(); get(client, admin, post); W.run_pending(); assert row()["status"] == "done" and used() == before

def _layer(client, admin): return client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}

def test_the_admin_decides_what_the_mark_says(client, admin, post):
    """Owner 16 Dec: name, @ID, date or time, place, design, days, and off, all from the admin panel."""
    from app import watermark as X
    b = _layer(client, admin); say = lambda **w: client.put("/admin/config/base", headers=admin, json={**b, "watermark": w}).status_code
    def text(at=1766572200000):      # 24 Dec 2025, 4:00 pm in India
        cache.clear()
        with SessionLocal() as db:
            p = db.get(M.Post, post); p.at = at; p.place = "Munnar, Kerala"; l = X.look_of(db, db.get(M.User, p.author_id), p); return l and X.text_of(l)
    try:
        assert text().endswith(" · LoopVib") and text().startswith("@")
        assert say(name="My Brand", person=False) == 200 and text() == "My Brand"
        assert say(name="மை பிராண்ட்", person=False, date="date") == 200 and text() == "மை பிராண்ட் · 24 Dec 2025"
        assert say(name="A", person=False, date="time", place="admin", placeText="Chennai") == 200 and text() == "A · 24 Dec 2025, 4:00 pm · Chennai"
        assert say(name="A", person=False, place="poster") == 200 and text() == "A"      # the creator's place: only if the creator says so
        assert say(**{"from": "2020-01-01", "to": "2020-01-02"}) == 200 and text() is None
        for bad in ({"name": ""}, {"name": "x" * 31}, {"name": "a\nb"}, {"name": "hi 🙂"}, {"name": 5}, {"design": "neon"}, {"date": "x"}, {"place": "gps"}, {"from": "25-12-2026"}, {"from": "2026-02-30"},
                    {"from": "2026-02-02", "to": "2026-02-01"}, {"placeText": "<b>"}, {"choice": 1}): assert say(**bad) in (400, 422), bad
        assert say(name="My Brand", person=False) == 200; cache.clear(); get(client, admin, post); W.run_pending(); r = get(client, admin, post).json()
        assert r["burnedIn"] and row()["text"] == "My Brand" and r["watermark"].startswith("My Brand · saved by")
        assert say(name="My Brand", person=False, design="stamp") == 200; cache.clear(); assert get(client, admin, post).status_code == 409      # a new design: a new copy
        assert say(enabled=False) == 200; cache.clear(); r = get(client, admin, post).json(); assert r["watermark"] is None and r["burnedIn"] is False
    finally: assert client.put("/admin/config/base", headers=admin, json=b).status_code == 200; cache.clear()

def test_a_creator_chooses_only_what_the_admin_opened(client, admin, riya, post):
    from app import watermark as X
    b = _layer(client, admin); U = "/me/watermark/choices"
    def say(**w): assert client.put("/admin/config/base", headers=admin, json={**b, "watermark": w}).status_code == 200; cache.clear()
    put = lambda **c: client.put(U, headers=riya, json=c)
    def text():
        with SessionLocal() as db: p = db.get(M.Post, post); p.place = "Munnar"; l = X.look_of(db, db.get(M.User, p.author_id), p); return l and X.text_of(l)
    try:
        assert client.get(U, headers=riya).json()["open"] is False and put(on=False).status_code == 404
        say(place="poster"); assert client.get(U, headers=riya).json()["parts"] == ["place"] and put(on=False).status_code == 422 and put(place=True).status_code == 200 and text().endswith(" · Munnar")
        say(choice=True, date="date"); assert set(client.get(U, headers=riya).json()["parts"]) == {"person", "date"} and put(place=True).status_code == 422 and put(design="neon").status_code == 422
        assert put(person=False, date=False, design="brand").json()["design"] == "brand" and text() == "LoopVib"
        assert put(on=False).status_code == 200 and text() is None and client.get(U, headers=riya).json()["on"] is False
        say(); assert text().startswith("@")      # no choice any more: the admin's mark again
    finally:
        client.put("/admin/config/base", headers=admin, json=b); cache.clear()
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {k: v for k, v in (u.settings or {}).items() if k != "watermark"}; db.commit()

def test_every_design_draws(tmp_path):
    from app import watermark as X; from PIL import Image
    for d in X.DESIGNS:
        for parts in (["LoopVib"], ["@riya.makes", "மை பிராண்ட்", "24 Dec 2025, 4:00 pm", "Munnar, Kerala"]):
            f = str(tmp_path / f"{d}{len(parts)}.png"); X.draw({"parts": parts, "design": d, "opacity": 0.6}, 400, f); i = Image.open(f); assert i.width == 400 and 20 < i.height < 300 and i.getextrema()[3][1] > 60, d
