"""Photo Maker (owner 14 Dec 2026): OFF by default, the photo never comes here, staff choose themes, the Design maker's counting."""
import base64, io
import pytest
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, photo_maker as P

@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setitem(BASE["features"], "photoMaker", True); cache.clear(); yield
    with SessionLocal() as db: db.query(M.KV).filter((M.KV.ns == "maker_use") | (M.KV.key.in_(("photoThemes", "maker")))).delete(); db.commit()
    cache.clear()

def test_off(client, riya):
    assert BASE["features"]["photoMaker"] is False and client.get("/maker/photo", headers=riya).status_code == 403 and client.post("/maker/use", headers=riya, json={"tool": "photo"}).status_code == 403

def test_themes_names_quotes(client, riya, admin, on):
    d = client.get("/maker/photo", headers=riya).json(); assert [t["key"] for t in d["themes"]] == [k for k in P.THEMES if k != "number"] and d["quotes"] == [] and d["status"]["on"]
    put = lambda t, q=(): client.put("/admin/maker/photo", headers=admin, json={"themes": t, "quotes": list(q)})
    assert put([{"key": "film", "name": "Cinema"}, {"key": "comic", "name": "Comic", "on": False}], ["  Go  slow ", "Go slow"]).status_code == 200
    d = client.get("/maker/photo", headers=riya).json(); assert d["themes"][0] == {"key": "film", "name": "Cinema"} and "comic" not in [t["key"] for t in d["themes"]] and len(d["themes"]) == len(P.THEMES) - 2 and d["quotes"] == ["Go slow"]
    assert put([{"key": "x", "name": "No"}]).status_code == 422 and put([{"key": "film", "name": "A1"}, {"key": "film", "name": "B1"}]).status_code == 422 and put([], ["x" * 91]).status_code == 422
    assert client.put("/admin/maker/photo", headers=riya, json={"themes": []}).status_code in (401, 403)

def test_count_and_old_rules_keep(client, riya, admin, on):
    rule = {"freePerDay": 1, "paid": False, "slab": None, "ads": False, "plans": []}
    assert client.put("/admin/maker", headers=admin, json={"design": rule, "story": rule, "photo": rule}).status_code == 200
    assert client.put("/admin/maker", headers=admin, json={"design": rule, "story": rule}).json()["rules"]["photo"]["freePerDay"] == 1      # a save without the photo part leaves it alone
    use = lambda: client.post("/maker/use", headers=riya, json={"tool": "photo"}).status_code
    assert use() == 200 and use() == 429

def test_pdf(client, riya, on):
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (1080, 1350), "navy").save(b, "PNG"); r = client.post("/maker/design/pdf", headers=riya, json={"kind": "look", "png": base64.b64encode(b.getvalue()).decode()}); assert r.status_code == 200 and base64.b64decode(r.json()["pdf"])[:4] == b"%PDF"

def test_short_video(client, riya, on, monkeypatch):
    import os, subprocess, tempfile
    from PIL import Image
    from app.render import FFMPEG, FFPROBE
    b = io.BytesIO(); Image.effect_noise((1080, 1350), 60).convert("RGB").save(b, "PNG"); assert len(b.getvalue()) > 1_000_000; body = {"png": base64.b64encode(b.getvalue()).decode()}
    go = lambda j: client.post("/maker/photo/video", headers=riya, json=j)
    assert BASE["features"]["photoVideo"] is False and go(body).status_code == 404 and client.get("/maker/photo", headers=riya).json()["video"] is False
    monkeypatch.setitem(BASE["features"], "photoVideo", True); cache.clear(); assert client.get("/maker/photo", headers=riya).json()["video"] is True
    assert go({"png": base64.b64encode(b"<svg>" * 40).decode()}).status_code == 422 and go({**body, "sec": 60}).status_code == 422
    r = go(body)
    if not FFMPEG: assert r.status_code == 503; return
    assert r.status_code == 200, r.text; mp4 = base64.b64decode(r.json()["mp4"]); assert r.json()["seconds"] == 6 and mp4[4:8] == b"ftyp"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "v.mp4"); open(p, "wb").write(mp4)
        if FFPROBE:
            got = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "csv=p=0", p], capture_output=True, text=True, timeout=30).stdout
            assert "720,900" in got and "audio" not in got and 5.8 <= float(got.strip().splitlines()[-1]) <= 6.2, got
        subprocess.run([FFMPEG, "-v", "error", "-i", p, "-vf", "select=eq(n\\,0)+eq(n\\,149)", "-fps_mode", "passthrough", os.path.join(d, "f%d.png")], check=True, timeout=30)
        one, two = (Image.open(os.path.join(d, f)).tobytes() for f in ("f1.png", "f2.png")); assert one != two      # it really moves
    monkeypatch.setitem(BASE["features"], "photoMaker", False); cache.clear(); assert go(body).status_code == 404

def test_birthday_number_has_its_own_switch(client, riya, on, monkeypatch):
    assert BASE["features"]["birthdayNumber"] is False; monkeypatch.setitem(BASE["features"], "birthdayNumber", True)
    assert "number" in [t["key"] for t in client.get("/maker/photo", headers=riya).json()["themes"]]
