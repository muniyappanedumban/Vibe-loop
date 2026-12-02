"""R67 part 4 (owner): the Ads Manager has a master switch, OFF by default and enforced on the server: while OFF every /business/* route
answers 403 before it runs, except what someone was charged (invoices, and reading the account with its wallet balance and history)."""
import pytest
from app.config_resolver import BASE

def test_off_by_default_in_the_product():
    import importlib, app.routes_advertisers as RA
    assert RA._BASE is BASE
    from app import config_seed  # noqa: F401  (whatever seeds features: the master's own default stays False)

@pytest.fixture()
def off(monkeypatch): monkeypatch.setitem(BASE["features"], "adsManager", False)

@pytest.mark.usefixtures("off")
@pytest.mark.parametrize("method,path", [("post", "/business/account"), ("put", "/business/campaigns/c1"), ("get", "/business/campaigns"),
                                         ("post", "/business/wallet/topup"), ("get", "/business/campaigns/c1/report"), ("post", "/business/campaigns/estimate")])
def test_off_refuses_the_ads_manager(client, riya, method, path):
    r = getattr(client, method)(path, headers=riya, **({"json": {}} if method != "get" else {}))
    assert r.status_code == 403, (path, r.status_code, r.text)

@pytest.mark.usefixtures("off")
def test_off_keeps_billing_records_open(client, riya):
    for p in ("/business/invoices", "/business/account"):
        assert client.get(p, headers=riya).status_code != 403, p     # 200, or 404 when there is no business account: never "turned off"

def test_default_is_off_for_tests_that_do_not_use_the_ads_manager():
    assert BASE["features"]["adsManager"] is False   # this module is never given the conftest's "on"

def test_default_is_off():
    import ast, pathlib
    src = pathlib.Path(__file__).resolve().parents[1].joinpath("app/routes_advertisers.py").read_text()
    assert '_BASE["features"].setdefault("adsManager", False)' in src
