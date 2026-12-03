"""E/091: parts of the Ads Manager that only its website obeyed. Off means the server refuses too; reading, ending a test and taking somebody out of the team stay open."""
import pytest
from app import flags_enforce as F
from app.config_resolver import BASE

GATED = [("get", "/business/campaigns/c1/audience", "adworks.audienceReport"), ("post", "/business/experiments", "adworks.abTests"), ("put", "/org/members/u9", "adworks.teamRoles")]


@pytest.mark.parametrize("method,path,key", GATED)
def test_off_is_refused_on_is_not(client, riya, monkeypatch, method, path, key):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "adNumbersFloor", True)      # two of them need it
    ask = lambda: getattr(client, method)(path, headers=riya, **({} if method == "get" else {"json": {}}))
    monkeypatch.setitem(BASE["features"], key, False); r = ask()
    assert r.status_code == 403 and r.json().get("feature") == key, r.text
    monkeypatch.setitem(BASE["features"], key, True); r = ask()
    assert r.json().get("feature") != key, r.text


def test_the_way_out_stays_open():
    for m, p in (("DELETE", "/org/members/u9"), ("POST", "/org/members"), ("GET", "/org")): assert F.flags_for(m, p) == [], p
    for m, p in (("GET", "/business/experiments"), ("POST", "/business/experiments/x1/end")): assert F.flags_for(m, p) == ["adsManager"], p
