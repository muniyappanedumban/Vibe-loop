"""R184 item 1, posts: a per-surface switch postsDownloads (released surface, default ON) sits on top of mediaDownloads. With either OFF the server
refuses every post download route with 403; with both ON the route goes on to its own checks (a post that does not exist = 404).
mediaDownloads itself is not changed (vibeloop1)."""
from app.config_resolver import BASE


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


ROUTES = [("GET", "/posts/no_such/download"), ("GET", "/posts/no_such/download-settings"), ("PUT", "/posts/no_such/download-settings")]


def call(client, riya, method, path):
    body = {"downloads": True} if method == "PUT" else None
    return client.request(method, path, headers=riya, json=body)


def test_the_posts_switch_is_on_by_default_as_the_surface_is_released():
    assert BASE["features"]["postsDownloads"] is True


def test_posts_off_refuses_every_post_download_route(client, riya, admin):
    switch(client, admin, mediaDownloads=True, postsDownloads=False)
    for method, path in ROUTES:
        assert call(client, riya, method, path).status_code == 403, (method, path)


def test_posts_on_with_downloads_on_gets_past_the_switch(client, riya, admin):
    switch(client, admin, mediaDownloads=True, postsDownloads=True)
    for method, path in ROUTES:
        assert call(client, riya, method, path).status_code == 404, (method, path)
