"""A phone that kept a picture asks if it is still the same: a short answer (304) instead of the whole file, by the same rules about who may open it."""
import os
from tests.test_media_sizes import fresh, made, on, pytestmark  # noqa: F401
from tests.test_storage_s3 import mdir, photo, row  # noqa: F401


def ask(client, url, mark, **h): return client.get(url, headers={"If-None-Match": mark, **h})

def test_kept_picture_isnt_sent_again(client, riya, mdir, tmp_path):
    name, _ = photo(client, riya, made(tmp_path)); a = client.get(f"/media/{name}"); mark = a.headers["etag"]
    b = ask(client, f"/media/{name}", mark)
    assert b.status_code == 304 and b.content == b"" and b.headers["etag"] == mark and b.headers["cache-control"] == a.headers["cache-control"]
    assert ask(client, f"/media/{name}", f'"x", W/{mark}').status_code == 304
    assert ask(client, f"/media/{name}", '"other"').content == a.content
    p = os.path.join(mdir, name); os.utime(p, (1, 1))                                 # written again since: the new one is sent
    assert ask(client, f"/media/{name}", mark).status_code == 200

def test_smaller_copy_has_its_own_mark(client, riya, admin, mdir, tmp_path):
    on(client, admin); name, _ = photo(client, riya, made(tmp_path)); full = client.get(f"/media/{name}").headers["etag"]
    small = client.get(f"/media/{name}?w=160").headers["etag"]; assert small != full
    assert ask(client, f"/media/{name}?w=160", small).status_code == 304 and ask(client, f"/media/{name}?w=160", full).status_code == 200

def test_the_mark_opens_nothing(client, riya, mdir, tmp_path):
    from app import models as M
    from app.db import SessionLocal
    name, _ = photo(client, riya, made(tmp_path)); mark = client.get(f"/media/{name}").headers["etag"]
    with SessionLocal() as db: db.get(M.MediaFile, name.split(".")[0]).public = False; db.commit()
    assert ask(client, f"/media/{name}", mark).status_code == 404                    # no longer open to everybody
