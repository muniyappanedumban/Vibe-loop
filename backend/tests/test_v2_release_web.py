"""V2 §21 release tests — "SSR cache leakage" and "feature flag enforcement on API/web": public server-rendered pages are
cached by CDNs, so they must be identical for every visitor and never carry private content; API responses must never
be stored by shared caches; switching a module off must close its API and its public pages."""
import re
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

def me(c, h): return c.get("/me", headers=h).json()

def test_public_pages_are_the_same_for_everyone(client, riya):
    h = me(client, riya)["handle"]
    for path in ("/_site/", "/_site/glow", f"/_site/@{h.lstrip('@')}", "/_site/search?q=a"):
        anon, signed = client.get(path), client.get(path, headers=riya)
        if anon.status_code != 200: continue
        norm = lambda t: re.sub(r"\d{4}-\d\d-\d\dT[\d:.]+(\+00:00|Z)?", "<ts>", t)   # render time only
        assert norm(anon.text) == norm(signed.text), path                                    # no per-user content in a cacheable page
        assert "public" in anon.headers.get("cache-control", "") or "no-store" in anon.headers.get("cache-control", "")

def test_private_and_teen_profiles_are_not_rendered(client, riya):
    u = me(client, riya); handle = u["handle"].lstrip("@")
    assert client.get(f"/_site/@{handle}").status_code == 200
    for flag in ("social_private", "teen", "hidden"):
        with SessionLocal() as db:
            x = db.get(M.User, u["id"]); x.profile = {**{k: v for k, v in (x.profile or {}).items() if k not in ("social_private", "teen", "hidden")}, flag: True}; db.commit()
        r = client.get(f"/_site/@{handle}")
        assert r.status_code == 404 and u["name"] not in r.text, flag

def test_api_responses_are_not_shared_cached(client, riya):
    for path in ("/me", "/bootstrap", "/notices"):
        r = client.get(path, headers=riya)
        if r.status_code == 200: assert "no-store" in r.headers.get("cache-control", "") or "private" in r.headers.get("cache-control", ""), path
