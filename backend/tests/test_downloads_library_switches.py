"""UX order (vibeloop1, 7 Dec), step 2: when the admin switches downloads (mediaDownloads) or the library (library) OFF, the server refuses
every route of them, not only the screen. With the switch ON the route goes on to its own checks (here: a post that does not exist = 404)."""


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


DOWNLOAD_ROUTES = [("GET", "/posts/no_such/download"), ("GET", "/posts/no_such/download-settings"), ("PUT", "/posts/no_such/download-settings"),
                   ("GET", "/me/downloads-default"), ("PUT", "/me/downloads-default")]
LIBRARY_ROUTES = [("GET", "/me/library/history"), ("GET", "/me/library/saved")]      # reading and adding are gated; clearing your own history is not (below)


def call(client, riya, method, path):
    body = None
    if method == "PUT": body = {"downloads": True} if path.endswith("/download-settings") else {"allow": True}
    return client.request(method, path, headers=riya, json=body)


def test_downloads_off_refuses_every_download_route(client, riya, admin):
    switch(client, admin, mediaDownloads=False)
    for method, path in DOWNLOAD_ROUTES:
        r = call(client, riya, method, path)
        assert r.status_code == 403, (method, path, r.status_code)


def test_downloads_on_gets_past_the_switch(client, riya, admin):
    switch(client, admin, mediaDownloads=True)
    assert call(client, riya, "GET", "/posts/no_such/download").status_code == 404
    assert call(client, riya, "GET", "/posts/no_such/download-settings").status_code == 404


def test_library_off_refuses_every_library_route(client, riya, admin):
    switch(client, admin, library=False)
    for method, path in LIBRARY_ROUTES:
        r = call(client, riya, method, path)
        assert r.status_code == 403, (method, path, r.status_code)


def test_clearing_your_own_history_stays_open_when_the_library_is_off(client, riya, admin):
    """bg vibeloop2 (privacy and erasure): history kept while the library was on can always be deleted by the person whose it is."""
    from app.db import SessionLocal
    from app.models_signals import PostView
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "a post to view"}).json()["id"]
    with SessionLocal() as db:
        db.add(PostView(post_id=pid, viewer_id="usr_riya", day="2026-12-07", last_at=1_800_000_000_000)); db.commit()
    switch(client, admin, library=False)
    r = client.delete("/me/library/history", headers=riya)
    assert r.status_code == 200 and r.json()["removed"] >= 1, r.text
    with SessionLocal() as db:
        assert db.query(PostView).filter(PostView.viewer_id == "usr_riya").count() == 0
