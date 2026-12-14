"""R179 Media Library list (features.mediaLibrary, OFF): own uploads and media received in chats, from existing tables only. Never a
sealed (end-to-end) file, a view-once file, one held for its safety scan, or one from a sender who is blocked, leaving, suspended or erased;
and nothing from a chat the person isn't in."""
import pytest
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal

ME, OTHER = "usr_riya", "u1"


def put(*rows):
    with SessionLocal() as db:
        for r in rows: db.merge(r)
        db.commit()


@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "mediaLibrary", True)


def ids(client, who, **q):
    r = client.get("/me/media-library", headers=who, params=q); assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


def test_off_by_default(client, riya):
    assert BASE["features"]["mediaLibrary"] is False and BASE["features"]["inAppPlayer"] is False and BASE["features"]["downloadManager"] is False
    assert client.get("/me/media-library", headers=riya).status_code == 404


def test_created_is_own_media_only_and_never_sealed_view_once_or_held(client, riya, on):
    put(M.MediaFile(id="ml_mine", owner_id=ME, mime="image/jpeg", size=10, kind="image"),
        M.MediaFile(id="ml_vid", owner_id=ME, mime="video/mp4", size=10, kind="video"),
        M.MediaFile(id="ml_sealed", owner_id=ME, mime="application/octet-stream", size=10, kind="sealed"),
        M.MediaFile(id="ml_once", owner_id=ME, mime="image/jpeg", size=10, kind="image", view_once=True),
        M.MediaFile(id="ml_held", owner_id=ME, mime="image/jpeg", size=10, kind="image", scan_status="pending"),
        M.MediaFile(id="ml_copy", owner_id=ME, mime="image/jpeg", size=10, kind="image", scan_note="watermark copy"),      # made for saving, not by the person
        M.MediaFile(id="ml_theirs", owner_id=OTHER, mime="image/jpeg", size=10, kind="image"))
    got = ids(client, riya)
    assert "ml_mine" in got and "ml_vid" in got and not {"ml_sealed", "ml_once", "ml_held", "ml_theirs", "ml_copy"} & set(got)
    assert "ml_vid" not in ids(client, riya, kind="image")
    one = next(i for i in client.get("/me/media-library", headers=riya).json()["items"] if i["id"] == "ml_mine")
    assert one["url"] == "/media/ml_mine.jpg" and one["kind"] == "image"


def test_received_only_from_my_chats_and_never_from_someone_gone(client, riya, on):
    put(M.Conv(id="ml_c1", members=[ME, OTHER]), M.Conv(id="ml_c2", members=[OTHER, "u2"]),
        M.MediaFile(id="ml_in", owner_id=OTHER, mime="image/png", size=10, kind="image"),
        M.MediaFile(id="ml_notmine", owner_id=OTHER, mime="image/png", size=10, kind="image"),
        M.MediaFile(id="ml_sent", owner_id=ME, mime="image/png", size=10, kind="image"),
        M.MediaGrant(media_id="ml_in", conv_id="ml_c1"), M.MediaGrant(media_id="ml_notmine", conv_id="ml_c2"), M.MediaGrant(media_id="ml_sent", conv_id="ml_c1"))
    got = ids(client, riya, section="received")
    assert got == ["ml_in"]                                          # not another chat's, not my own sent file
    r = client.get("/me/media-library", headers=riya, params={"section": "received"}).json()["items"][0]
    assert r["convId"] == "ml_c1" and r["from"]
    with SessionLocal() as db:
        db.get(M.User, OTHER).suspended = True; db.commit()
    assert ids(client, riya, section="received") == []
    with SessionLocal() as db:
        u = db.get(M.User, OTHER); u.suspended = False; db.add(M.Edge(user_id=ME, kind="block", target=OTHER)); db.commit()
    assert ids(client, riya, section="received") == []


def test_every_listed_file_comes_with_the_address_that_opens_it(client, riya, on):
    """Seen on a phone: pictures shared with some people only, drafts and chat pictures were empty squares in the list."""
    put(M.Conv(id="ml_v1", members=[ME, OTHER]),
        M.MediaFile(id="mlvdraft", owner_id=ME, mime="image/jpeg", size=10, kind="image"),
        M.MediaFile(id="mlvsent", owner_id=ME, mime="image/jpeg", size=10, kind="image"),
        M.MediaFile(id="mlvsome", owner_id=ME, mime="image/jpeg", size=10, kind="image", public=True, scope="audience"),
        M.MediaFile(id="mlvall", owner_id=ME, mime="image/jpeg", size=10, kind="image", public=True, scope="everyone"),
        M.MediaFile(id="mlvin", owner_id=OTHER, mime="image/jpeg", size=10, kind="image"),
        M.MediaGrant(media_id="mlvsent", conv_id="ml_v1"), M.MediaGrant(media_id="mlvin", conv_id="ml_v1"))
    view = client.get("/me/media-library", headers=riya).json()["view"]
    for i in ("mlvdraft", "mlvsent", "mlvsome"): assert view[f"/media/{i}.jpg"].startswith(f"/media/{i}.jpg?"), i
    assert "/media/mlvall.jpg" not in view
    got = client.get("/me/media-library", headers=riya, params={"section": "received"}).json()["view"]
    assert got["/media/mlvin.jpg"].startswith("/media/mlvin.jpg?") and "/media/mlvdraft.jpg" not in got
