"""vlq #378: Short (Flick) vs Full video limits from config, measured after trim + speed; the server enforces them."""
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_hush_media import MP4
from app.db import SessionLocal
from app import models as M

def _vid(client, h, secs):
    v = upload(client, h, "clip.mp4", MP4, durationSec=secs)
    db = SessionLocal(); mf = db.get(M.MediaFile, v["url"].split("/")[-1].split(".")[0]); mf.duration_sec = secs; db.commit(); db.close()
    return v["url"]

def _post(client, h, url, **kw): return client.post("/posts", headers=h, json={"kind": "motion", "text": "len", "mediaUrl": url, **kw})

def test_short_and_full_limits(client, riya, admin):
    lim = lambda **v: client.put("/admin/config/base", headers=admin, json={"limits": v})
    lim(shortVideoMaxSec=30, postVideoMaxSec=120, videoMinSec=2)
    assert _post(client, riya, _vid(client, riya, 45), videoFormat="short").status_code == 400            # 45 s > Short 30
    r = _post(client, riya, _vid(client, riya, 45), videoFormat="full"); assert r.status_code == 200, r.text  # Full allows 120
    assert (r.json().get("canvas") or {}).get("videoFormat") == "full"
    # trimming a long source into the Short window is allowed (render cuts it)
    ok = _post(client, riya, _vid(client, riya, 90), videoFormat="short", edit={"trimStart": 10, "trimEnd": 35, "speed": 1, "captions": []})
    assert ok.status_code == 200, ok.text
    assert _post(client, riya, _vid(client, riya, 200), videoFormat="full").status_code == 400            # > 120
    # speed counts: 50 s window at 2× = 25 s fits a 30 s Short
    assert _post(client, riya, _vid(client, riya, 50), videoFormat="short", edit={"trimStart": 0, "trimEnd": 50, "speed": 2, "captions": []}).status_code == 200
    assert _post(client, riya, _vid(client, riya, 1), videoFormat="full").status_code == 400              # below min 2 s
    assert _post(client, riya, _vid(client, riya, 10), videoFormat="clip").status_code == 422
    client.put("/admin/config/base", headers=admin, json={})

def test_limits_validated(client, admin):
    assert client.put("/admin/config/base", headers=admin, json={"limits": {"shortVideoMaxSec": 999}}).status_code == 400
    client.put("/admin/config/base", headers=admin, json={})
