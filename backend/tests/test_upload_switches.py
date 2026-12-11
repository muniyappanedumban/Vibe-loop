"""UX order (vibeloop1), step 3: admin switches for photo uploads (photoUploads) and video uploads (videoUploads). Released = ON (uploads
work today); OFF = the server refuses the upload with 403 before anything is kept. Direct uploads: POST /media."""
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


def test_on_by_default_for_photos_and_videos(client, riya):
    assert client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).status_code != 403
    assert client.post("/media", headers=riya, files={"file": ("a.mp4", MP4, "video/mp4")}).status_code != 403


def test_photo_switch_off_refuses_a_photo(client, riya, admin):
    switch(client, admin, photoUploads=False)
    assert client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).status_code == 403


def test_video_switch_off_refuses_a_video_and_leaves_photos(client, riya, admin):
    switch(client, admin, videoUploads=False)
    assert client.post("/media", headers=riya, files={"file": ("a.mp4", MP4, "video/mp4")}).status_code == 403
    assert client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).status_code != 403
