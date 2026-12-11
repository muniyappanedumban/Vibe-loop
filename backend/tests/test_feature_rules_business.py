"""R169: Feature Centre levels by business category and business id (features.featureRulesBusiness, OFF). Asked directly, no database."""
from types import SimpleNamespace as NS
import pytest
from app import feature_center as F, realtime
from tests.test_feature_center import K, viewer


def v(biz=None):
    x = viewer(); x.__dict__["business"] = biz; return x

FOOD, SHOP = NS(id="adv_food", category="Food"), NS(id="adv_shop", category="retail")


@pytest.fixture
def on(monkeypatch): monkeypatch.setattr(realtime, "feature", lambda db, u, key, *a, **k: key == "featureRulesBusiness")


def test_off_by_default_the_levels_are_not_asked(monkeypatch):
    monkeypatch.setattr(realtime, "feature", lambda *a, **k: False)
    assert F.why(K, {"notBizCategories": ["food"]}, v(FOOD)) is None      # never-lists aren't asked while OFF
    for rule in ({"bizCategories": ["food"]}, {"bizIds": ["adv_food"]}):
        assert F.why(K, rule, v(FOOD)) == "business"      # vibeloop4 FIX 1: an only-list closes while OFF; OFF never opens a feature wider


@pytest.mark.parametrize("rule,biz,out", [
    ({"bizCategories": ["food"]}, FOOD, None), ({"bizCategories": ["food"]}, SHOP, "business"), ({"bizCategories": ["food"]}, None, "business"),   # only: nobody without a business
    ({"notBizCategories": ["FOOD"]}, FOOD, "business"), ({"notBizCategories": ["food"]}, None, None),                                             # never: only those named
    ({"bizIds": ["adv_shop"]}, SHOP, None), ({"bizIds": ["adv_shop"]}, FOOD, "business"), ({"notBizIds": ["adv_food"]}, FOOD, "business"),
    ({"bizCategories": ["food"], "notBizIds": ["adv_food"]}, FOOD, "business")])
def test_each_level(on, rule, biz, out): assert F.why(K, rule, v(biz)) == out


def test_the_rule_model_takes_them_and_the_order_holds(on):
    assert F.Rule(bizCategories=["food"], notBizIds=["adv_x"]).bizCategories == ["food"]
    assert F.why(K, {"regions": ["north"], "bizCategories": ["food"]}, v(SHOP)) == "region"      # region is asked first; business after it
    assert "bizIds" in F.ABOUT_PEOPLE      # a switch the server asks for itself can't get one (it would close it for everybody)
