"""R184 item 1 (vibeloop1, 7 Dec): saving a chat photo or video to the device. Viewing stays on. The media list says canDownload per item,
and the save path (GET /conv/{cid}/messages/{mid}/download) refuses with 403 while chatDownloads is OFF. Released = ON (saving works today).
Limit (in the docs): this limits the app's own save; it cannot stop a screenshot or screen capture."""
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

C = "cv_u1"
IMG = {"url": "/media/cccccccccccc.jpg", "kind": "image", "mime": "image/jpeg"}


def seed():
    with SessionLocal() as db:
        db.add(M.ChatMsg(id="cm_dl1", conv_id=C, sender="usr_riya", kind="file", text="", at=1_000, attachment=IMG)); db.commit()


def item(client, h):
    return next(x for x in client.get(f"/conv/{C}/media?kind=media", headers=h).json()["items"] if x["id"] == "cm_dl1")


def test_saving_is_on_by_default_and_the_media_list_says_so(client, riya):
    seed(); cache.clear()
    assert item(client, riya)["canDownload"] is True
    r = client.get(f"/conv/{C}/messages/cm_dl1/download", headers=riya)
    assert r.status_code == 200 and r.json()["url"].startswith("/media/"), r.text


def test_switch_off_hides_the_save_and_refuses_it(client, riya, monkeypatch):
    seed(); monkeypatch.setitem(BASE["features"], "chatDownloads", False); cache.clear()
    assert item(client, riya)["canDownload"] is False
    assert client.get(f"/conv/{C}/messages/cm_dl1/download", headers=riya).status_code == 403
    assert client.get(f"/conv/{C}/media?kind=media", headers=riya).status_code == 200      # viewing the list stays on
    cache.clear()
