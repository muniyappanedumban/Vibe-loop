"""UX order (vibeloop1, 7 Dec), step 2: when the admin switches downloads (mediaDownloads) or the library (library) OFF, the server refuses
every route of them, not only the screen. With the switch ON the route goes on to its own checks (here: a post that does not exist = 404)."""


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


DOWNLOAD_ROUTES = [("GET", "/posts/no_such/download"), ("GET", "/posts/no_such/download-settings"), ("PUT", "/posts/no_such/download-settings"),
                   ("GET", "/me/downloads-default"), ("PUT", "/me/downloads-default")]
LIBRARY_ROUTES = [("GET", "/me/library/history"), ("DELETE", "/me/library/history"), ("GET", "/me/library/saved")]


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
