"""Audit A (vibeloop3): a versioned API without a breaking change. /v1/<anything> is the same route as /<anything>: the prefix is taken
off before routing, every check (auth, switches, rate limits, flags_enforce) sees the plain path, and the answer carries
"API-Version: 1". Old clients that call /<anything> keep working unchanged. A future /v2 gets its own routes; /v1 stays."""


class ApiVersionMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and (scope.get("path") == "/v1" or scope.get("path", "").startswith("/v1/")):
            path = scope["path"][3:] or "/"
            raw = scope.get("raw_path") or b""
            scope = {**scope, "path": path, "raw_path": raw[3:] if raw.startswith(b"/v1") else path.encode()}

            async def send_v(msg):
                if msg.get("type") == "http.response.start":
                    msg = {**msg, "headers": [*msg.get("headers", []), (b"api-version", b"1")]}
                await send(msg)
            return await self.app(scope, receive, send_v)
        return await self.app(scope, receive, send)
