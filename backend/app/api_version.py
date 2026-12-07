"""Audit A (vibeloop3): a versioned API without a breaking change. /v1/<anything> is the same route as /<anything>: the prefix is taken
off before routing, every check (auth, switches, rate limits, flags_enforce) sees the plain path, and the answer carries
"API-Version: 1". Old clients that call /<anything> keep working unchanged. A future /v2 gets its own routes; /v1 stays."""


class ApiVersionMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        from .route_path import without_prefix
        if scope["type"] in ("http", "websocket") and (v1 := without_prefix(scope, "/v1")) is not None:   # decided by the route path, also behind a root_path (test_route_path)
            scope = v1

            async def send_v(msg):
                if msg.get("type") == "http.response.start":
                    msg = {**msg, "headers": [*msg.get("headers", []), (b"api-version", b"1")]}
                await send(msg)
            return await self.app(scope, receive, send_v)
        return await self.app(scope, receive, send)
