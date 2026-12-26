"""The fourth batch of engines: the camera page, its files, hand signs in Videos. All OFF."""
import gzip, hashlib, json, re
import httpx, pytest
from app import engine_packs as EP, eye_page as EYE
from tests.test_engines26_b2 import ok

BIG = b"(module)" * 5000
def fake(monkeypatch, tmp_path, answer, files=None):
    """Two small packs instead of the real ones, and a pretend outside."""
    f = lambda n, b: {n: (f"https://files.example/{n}", len(b), hashlib.sha256(b).hexdigest())}      # noqa: E731
    monkeypatch.setattr(EP, "PACKS", {"eye": ("The eye itself", ("handSigns",), {**f("vision.wasm", BIG), **f("vision.mjs", b"export {}")}), "hands": ("Hand signs", ("handSigns",), f("hands.task", b"hand"))})
    monkeypatch.setattr(EP, "_dir", lambda: str(tmp_path)); monkeypatch.setattr(EP, "_whole", set()); monkeypatch.setattr(EP, "_transport", httpx.MockTransport(answer)); monkeypatch.setattr(EP, "begin", lambda packs: [EP.fetch(p) for p in packs])
def outside(r): return httpx.Response(200, content={"/vision.wasm": BIG, "/vision.mjs": b"export {}", "/hands.task": b"hand"}[r.url.path])

def test_staff_fetch_and_phones_get_the_checked_files(client, riya, admin, monkeypatch, tmp_path):
    fake(monkeypatch, tmp_path, outside); a = EP.address("eye", "vision.wasm")
    assert client.get("/admin/engine-packs", headers=riya).status_code == 403; assert client.post("/admin/engine-packs/hands", headers=riya, json={"on": True, "reason": "for a test"}).status_code == 403
    assert client.get(a).status_code == 404 and client.get("/eye?do=hand").status_code == 404; assert ok(client.get("/engine-packs", headers=riya))["hands"]["here"] is False; assert client.get("/engine-packs").status_code == 401
    assert client.post("/admin/engine-packs/hands", headers=admin, json={"on": True}).status_code == 422; r = ok(client.post("/admin/engine-packs/hands", headers=admin, json={"on": True, "reason": "for a test"}))["packs"]
    try:
        assert [(p["key"], p["on"], p["here"]) for p in r] == [("eye", True, True), ("hands", True, True)]; assert ok(client.get("/engine-packs", headers=riya))["hands"] == {"here": True, "bytes": 4}
        g = client.get(a, headers={"accept-encoding": "gzip"}); assert g.content == BIG and g.headers["content-encoding"] == "gzip" and "immutable" in g.headers["cache-control"] and g.headers["content-type"] == "application/wasm"
        assert client.get(a, headers={"accept-encoding": "identity"}).content == BIG; assert client.get(a.replace("/vision.wasm", "/x")).status_code == 404; assert client.get("/engine-packs/eye/000000000000/vision.wasm").status_code == 404
        e = client.get("/eye?do=hand"); h = e.headers; assert e.status_code == 200 and "camera=(self)" in h["permissions-policy"] and "default-src 'none'" in h["content-security-policy"] and "frame-ancestors" in h["content-security-policy"] and "unsafe-eval'" not in h["content-security-policy"].replace("wasm-unsafe-eval'", "")
        files = json.loads(re.search(r'<script type="application/json" id="c">(.*?)</script>', e.text)[1])["files"]; assert files["vision.wasm"] == {"url": a, "size": len(BIG), "sha": hashlib.sha256(BIG).hexdigest()} and "hands.task" in files
        js = re.search(r'src="(/eye/[^"]+)"', e.text)[1]; assert client.get(js).content == EYE.OWN["eye.mjs"][0]; assert client.get("/eye/000000000000/eye.mjs").status_code == 404
        ok(client.post("/admin/engine-packs/hands", headers=admin, json={"on": False, "reason": "for a test"})); assert client.get(EP.address("hands", "hands.task")).status_code == 404
    finally: [client.post(f"/admin/engine-packs/{k}", headers=admin, json={"on": False, "reason": "for a test"}) for k in ("eye", "hands")]

@pytest.mark.parametrize("answer,why", [(lambda r: httpx.Response(200, content=b"x" * len(BIG)), "not the file"), (lambda r: httpx.Response(200, content=BIG + b"!"), "bigger"), (lambda r: httpx.Response(302, headers={"location": "https://other.example"}), "302"), (lambda r: (_ for _ in ()).throw(httpx.ConnectError("no")), "could not be reached")])
def test_another_file_never_stays(monkeypatch, tmp_path, answer, why): fake(monkeypatch, tmp_path, answer); assert why in EP.fetch("eye"); assert not EP.here("eye") and [f.name for f in tmp_path.iterdir()] == ["lock"]

def test_a_host_that_lost_its_files_gets_them_again(monkeypatch, tmp_path):
    fake(monkeypatch, tmp_path, outside); monkeypatch.setattr(EP, "wanted", lambda db, p: p == "eye"); EP.sweep(None); assert EP.here("eye") and not EP.here("hands"); p = EP._path("eye", "vision.wasm"); assert gzip.open(f"{p}.gz").read() == BIG

def test_the_page_may_talk_to_nobody_else():
    # the free vision files try to send usage numbers to their maker: these rules stop it (seen in a browser, 26 Dec 2026)
    assert "connect-src 'self' blob:;" in EYE.RULES and "script-src 'self' 'wasm-unsafe-eval';" in EYE.RULES and "default-src 'none'" in EYE.RULES

def test_the_real_list_is_pinned():
    for name, _, files in EP.PACKS.values():
        for url, size, mark in files.values(): assert url.startswith("https://") and size > 1000 and re.fullmatch(r"[0-9a-f]{64}", mark) and "latest" not in url
