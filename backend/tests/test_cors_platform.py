from app.config import CORS_ORIGINS


def test_preflight_allows_x_platform(client):
    for origin in (["http://localhost:5173", "http://localhost:5174"] if "*" in CORS_ORIGINS else CORS_ORIGINS[:3]):
        r = client.options("/app-config", headers={"Origin": origin, "Access-Control-Request-Method": "GET",
                                                    "Access-Control-Request-Headers": "x-platform, x-app-version"})
        assert r.status_code == 200, (origin, r.text)
        assert "x-platform" in r.headers.get("access-control-allow-headers", "").lower()
