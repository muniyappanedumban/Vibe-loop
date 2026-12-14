"""R171 Flicks "Use as template" (features.flicksTemplate, OFF): sound + speed + lens only, the author's remix choice, never a minor's video."""
import shutil, pytest
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_render import clip, video_post
from app import models as M
from app.db import SessionLocal

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_off_by_default(client, riya):
    assert client.get("/posts/nope/template", headers=riya).status_code == 404
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in ("flicksTemplate", "flicksMoreSheet", "glowProfileTabs"))


@need_ffmpeg
def test_template_rules(client, admin, riya, tmp_path):
    data = clip(tmp_path); orig, _ = video_post(client, riya, data)
    u1 = login(client, "u1@demo.vibeloop.app"); url = f"/posts/{orig['id']}/template"
    assert client.get(url, headers=u1).status_code == 404
    set_features(client, admin, flicksTemplate=True, duets=True)
    r = client.get(url, headers=u1).json()
    assert set(r) <= {"sound", "speed", "look"} and None not in r.values() and r.get("speed", 1) in (0.5, 0.75, 1, 1.25, 1.5, 2)
    with SessionLocal() as db:
        p = db.get(M.Post, orig["id"]); p.lens = "noir"; p.edit = {**(p.edit or {}), "speed": 1.5}; db.commit()
    assert client.get(url, headers=u1).json() == {"speed": 1.5, "look": {"lensId": "noir"}}
    with SessionLocal() as db:
        p = db.get(M.Post, orig["id"]); p.lens = "made-up"; p.edit = {**(p.edit or {}), "speed": 3}; db.commit()
    assert client.get(url, headers=u1).json() == {}                          # unknown lens and speed are left out, never null
    client.put(f"/posts/{orig['id']}/duet-settings", headers=riya, json={"allow": False})
    assert client.get(url, headers=u1).status_code == 403
    assert client.get(url, headers=riya).status_code == 200                 # the author may always reuse their own
    client.put(f"/posts/{orig['id']}/duet-settings", headers=riya, json={"allow": True})
    with SessionLocal() as db:
        r0 = db.get(M.User, client.get("/me", headers=riya).json()["id"]); r0.profile = {**(r0.profile or {}), "teen": True}; db.commit()
    assert client.get(url, headers=u1).status_code == 403                  # minors keep the Pairclip rule
    assert client.get("/posts/missing/template", headers=u1).status_code == 404
