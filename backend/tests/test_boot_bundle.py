"""bootstrapBundle (OFF): /bootstrap?with=… returns the first-screen reads in the same answer, run with the caller's own auth."""
from urllib.parse import quote
from app import boot_bundle as B


def _q(paths): return "/bootstrap?with=" + ",".join(quote(p, safe="") for p in paths)


def test_off_by_default_no_bundle(client, riya):
    monkey = B._flag; monkey.update(at=-1e9)
    r = client.get(_q(["/me/consents"]), headers=riya)
    assert r.status_code == 200 and "bundle" not in r.json()


def test_on_bundles_allowed_paths_with_callers_auth(client, riya, monkeypatch):
    monkeypatch.setattr(B, "is_on", lambda: True)
    paths = ["/me/consents", "/me/hush-settings", "/admin/users", "/../x", "/apps/family?platform=android"]
    d = client.get(_q(paths), headers=riya).json()
    assert "user" in d and "social" in d                       # the normal answer is untouched
    b = d["bundle"]
    assert set(b) <= {"/me/consents", "/me/hush-settings", "/apps/family?platform=android"}
    assert "/admin/users" not in b and "/../x" not in b         # not on the list: never run
    for p in b: assert b[p] == client.get(p, headers=riya).json()   # same as asking directly


def test_on_without_auth_bundles_nothing_private(client, monkeypatch):
    monkeypatch.setattr(B, "is_on", lambda: True)
    assert client.get(_q(["/me/consents"])).status_code in (401, 403)


def test_whitelist_rules():
    assert B.allowed("/me/wellbeing/status?days=1") and not B.allowed("/me/wellbeingX")
    assert not B.allowed("//evil") and not B.allowed("http://x/status") and not B.allowed("/admin")
    assert len(B.wanted(",".join(["/status"] * 40 + [f"/pulse?{i}" for i in range(40)]))) == B.MAX_PATHS
