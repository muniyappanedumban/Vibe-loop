"""UX order (vibeloop1, 7 Dec), step 1: allowed media formats are admin settings, and the server refuses what is switched off.
Defaults are today's formats (every format the upload accepts now), so nothing changes until an admin narrows them."""
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff" + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 64


def setlim(client, admin, **limits):
    r = client.put("/admin/config/base", headers=admin, json={"limits": limits}); assert r.status_code == 200, r.text


def test_every_format_is_allowed_by_default(client, riya):
    for name, data, mime in (("a.jpg", JPG, "image/jpeg"), ("a.png", PNG, "image/png"), ("a.gif", GIF, "image/gif"), ("a.mp4", MP4, "video/mp4"), ("a.webm", WEBM, "video/webm")):
        assert client.post("/media", headers=riya, files={"file": (name, data, mime)}).status_code != 415, name


def test_an_admin_can_narrow_photo_formats_and_the_server_refuses_the_rest(client, riya, admin):
    setlim(client, admin, allowedPhotoFormats=["png"])
    assert client.post("/media", headers=riya, files={"file": ("a.jpg", JPG, "image/jpeg")}).status_code == 415
    assert client.post("/media", headers=riya, files={"file": ("a.gif", GIF, "image/gif")}).status_code == 415
    assert client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).status_code != 415


def test_an_admin_can_narrow_video_formats(client, riya, admin):
    setlim(client, admin, allowedVideoFormats=["mp4"])
    assert client.post("/media", headers=riya, files={"file": ("a.webm", WEBM, "video/webm")}).status_code == 415
    assert client.post("/media", headers=riya, files={"file": ("a.mp4", MP4, "video/mp4")}).status_code != 415


def test_a_format_list_that_names_nothing_real_is_refused(client, admin):
    r = client.put("/admin/config/base", headers=admin, json={"limits": {"allowedPhotoFormats": ["bmp"]}})
    assert r.status_code >= 400, r.text
