from app.config import CORS_ORIGINS


def test_preflight_allows_x_platform(client):
    for origin in (["http://localhost:5173", "http://localhost:5174"] if "*" in CORS_ORIGINS else CORS_ORIGINS[:3]):
        r = client.options("/app-config", headers={"Origin": origin, "Access-Control-Request-Method": "GET",
                                                    "Access-Control-Request-Headers": "x-platform, x-app-version"})
        assert r.status_code == 200, (origin, r.text)
        assert "x-platform" in r.headers.get("access-control-allow-headers", "").lower()


def test_preflight_allows_every_header_the_apps_send(client):
    """A browser refuses the whole call when one header isn't allowed: after unlocking private chats, every call."""
    import pathlib, re
    root = pathlib.Path(__file__).resolve().parents[2]
    sent = {h.lower() for d in ("mobile/src", "admin/src", "web/src") for f in (root / d).rglob("*.ts*") if f.name != "icons.tsx" for h in re.findall(r"""['"](x-[a-z0-9-]+)['"]\s*:(?!\s*[`'"]M)""", f.read_text(), re.I)}
    assert {"x-platform", "x-step-up", "x-chunk-sha256"} <= sent, sent
    origin = "http://localhost:5173" if "*" in CORS_ORIGINS else CORS_ORIGINS[0]
    r = client.options("/conv", headers={"Origin": origin, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": ", ".join(sorted(sent | {"x-private-unlock"}))})
    assert r.status_code == 200, r.text
