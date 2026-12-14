# Magic filters (vlq #329): each look really renders with our FFmpeg; own photos only; admin can turn looks off.
import shutil, subprocess, pytest
from app import magic_filters
from app.config_resolver import BASE

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

def test_off_by_default(client, riya):
    assert client.get("/media/magic/filters", headers=riya).status_code == 404

@need_ffmpeg
def test_every_filter_renders_and_rules(client, riya, admin, monkeypatch, tmp_path):
    monkeypatch.setitem(BASE["features"], "magicFilters", True)
    out = tmp_path / "p.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=96x64", "-frames:v", "1", str(out)], check=True)
    url = client.post("/media", headers=riya, files={"file": ("p.png", out.read_bytes(), "image/png")}).json()["url"]
    for f in magic_filters.FILTERS:
        r = client.post("/media/magic", headers=riya, json={"url": url, "filter": f}); assert r.status_code == 200, (f, r.text)
        assert r.json()["url"] != url and client.get(r.json()["url"], headers=riya).status_code == 200
        shown = r.json()["view"][r.json()["url"]]      # the phone shows a picture without a sign-in: its short link opens, the plain address doesn't
        assert client.get(shown).status_code == 200 and client.get(r.json()["url"]).status_code == 404
    assert client.post("/media/magic", headers=admin, json={"url": url, "filter": "noir"}).status_code == 404   # not your photo
    assert client.put("/admin/magic/filters", headers=admin, json={"off": ["sketch"]}).status_code == 200
    assert [f["id"] for f in client.get("/admin/magic/filters", headers=admin).json() if not f["on"]] == ["sketch"]
    assert "sketch" not in [x["id"] for x in client.get("/media/magic/filters", headers=riya).json()]
    assert client.post("/media/magic", headers=riya, json={"url": url, "filter": "sketch"}).status_code == 400
