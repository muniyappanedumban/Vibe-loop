"""The kind of error, in a header beside the message. Off by default; the body never changes."""
from app import error_codes as E

def test_off_by_default(client):
    r = client.get("/me"); assert r.status_code == 401 and E.HEADER not in r.headers and client.get("/errors/catalog").status_code == 404

def test_on_the_body_stays(client, riya, monkeypatch):
    plain = client.get("/me").json(); monkeypatch.setenv("ERROR_CODES", "1"); r = client.get("/me"); assert r.json() == plain and r.headers[E.HEADER] == "auth_required"
    assert client.get("/no/such/route", headers=riya).headers[E.HEADER] == "not_found" and client.post("/auth/login", json=[]).headers[E.HEADER] == "invalid"
    assert E.HEADER not in client.get("/me", headers=riya).headers and {"rate_limited", "step_up_required"} <= {x["code"] for x in client.get("/errors/catalog").json()["items"]}

def test_which_code():
    assert [E.code_for(*x) for x in ((403, "Brand enquiries are turned off"), (403, "No"), (401, {"code": "step_up_required"}), (401, "x"), (418, "x"), (502, "x"))] == ["feature_off", "forbidden", "step_up_required", "auth_required", "bad_request", "server_error"]

def test_errors_from_middleware_have_one_too(monkeypatch):
    """They never reach the handlers: sent by an app that answers on its own."""
    from starlette.responses import JSONResponse
    from starlette.testclient import TestClient
    async def app(scope, receive, send): s = int(scope["path"][1:]); await JSONResponse({"detail": "x"}, status_code=s, headers={E.HEADER: "feature_off"} if s == 403 else None)(scope, receive, send)
    get = lambda s: TestClient(E.ErrorCodeMiddleware(app)).get(f"/{s}").headers.get_list(E.HEADER)      # noqa: E731
    assert get(503) == []; monkeypatch.setenv("ERROR_CODES", "1")
    assert [get(s) for s in (200, 403, 426, 503, 504)] == [[], ["feature_off"], ["update_required"], ["unavailable"], ["timeout"]]

def test_a_switched_off_feature_says_so(monkeypatch):
    from app import flags_enforce as F
    from starlette.testclient import TestClient
    monkeypatch.setattr(F, "flags_for", lambda *a: ["x"]); monkeypatch.setattr(F, "_state", lambda *a: (False, None)); c = TestClient(F.FeatureGateMiddleware(None))
    r = c.get("/x"); assert r.status_code == 403 and E.HEADER not in r.headers
    monkeypatch.setenv("ERROR_CODES", "1"); assert c.get("/x").headers[E.HEADER] == "feature_off"
