"""R44 item 11 (server): India only. Business phone is an Indian mobile, tax id a PAN or GSTIN, ads target India only; sign-in refuses foreign numbers."""
import pytest
from app.auth_otp import normalize_phone
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")


@pytest.mark.parametrize("raw,out", [("+91 98765 43210", "+919876543210"), ("09876543210", "+919876543210"), ("+44 7700 900123", None), ("+15551234567", None), ("+91 5876543210", None)])
def test_phone_is_indian_mobile_only(raw, out):
    assert normalize_phone(raw) == out


def biz(client, h, **kw):
    return client.post("/business/account", headers=h, json={"businessName": "Asha Sweets", "email": "asha@example.in", "category": "food", **kw})


def ads_on(client, admin): client.put("/admin/money/settings", headers=admin, json={"money": True, "ads": True, "reason": "test setup"})   # ads on/off needs a reason (develop A13)


@pytest.mark.parametrize("field,value", [("phone", "+44 7700 900123"), ("phone", "12345"), ("taxId", "NOTAPAN"), ("taxId", "33ABCDE1234F1Z")])
def test_business_account_refuses_non_indian_details(client, admin, riya, field, value):
    ads_on(client, admin)
    r = biz(client, riya, **{field: value})
    assert r.status_code == 400, r.text


def test_business_account_keeps_indian_details_in_one_form(client, admin, riya):
    ads_on(client, admin)
    r = biz(client, riya, phone="98765 43210", taxId="abcde1234f")
    assert r.status_code == 200, r.text
    assert r.json()["taxId"] == "ABCDE1234F"
    from app.db import SessionLocal
    from app import models_ads as A
    with SessionLocal() as db: assert db.get(A.Advertiser, r.json()["id"]).phone == "+919876543210"


@pytest.mark.parametrize("countries,code", [(["US"], 400), (["IN", "AE"], 400), (["in"], 200), (["IN"], 200), ([], 200)])
def test_ads_target_india_only(client, admin, riya, countries, code):
    import time
    ads_on(client, admin); assert biz(client, riya).status_code == 200
    now = int(time.time() * 1000)
    r = client.post("/business/campaigns", headers=riya, json={"name": "India test", "type": "profile_promotion", "objective": "reach", "pricing": "cpm",
        "budget": 150000, "startAt": now + 3600_000, "endAt": now + 5 * 86400_000, "targeting": {"countries": countries}, "placements": ["feed"], "creative": {}})
    assert (r.status_code == 400) == (code == 400), r.text
    if code == 400: assert "India only" in r.text


@pytest.mark.parametrize("countries,code", [(["US"], 400), (["IN", "AE"], 400), (["in"], 200), ([], 200)])
def test_the_reach_estimate_is_india_only_too(client, riya, countries, code):
    r = client.post("/business/campaigns/estimate", headers=riya, json={"targeting": {"countries": countries}})
    assert r.status_code == code, r.text


def test_india_types():
    from pydantic import BaseModel, ValidationError
    from app.india_types import INState, INCountry, INR
    class X(BaseModel): s: INState; c: INCountry; m: INR
    assert X(s="tn", c="in", m="INR").model_dump() == {"s": "TN", "c": "IN", "m": "INR"}
    assert X(s="TS", c="IN", m="INR").s == "TS" and X(s="OR", c="IN", m="INR").s == "OR"     # the older codes still count
    for bad in ({"s": "ZZ", "c": "IN", "m": "INR"}, {"s": "TN", "c": "US", "m": "INR"}, {"s": "TN", "c": "IN", "m": "USD"}):
        with pytest.raises(ValidationError): X(**bad)


def test_staff_segments_and_money_forms_are_india_only(client, admin):
    assert client.post("/admin/campaigns/preview", json={"states": ["ZZ"]}, headers=admin).status_code == 422
    assert client.put("/admin/trends/curation", json={"pinned": [{"tag": "#Diwali", "states": ["XX"]}]}, headers=admin).status_code == 422


@pytest.mark.parametrize("addr,ok", [("12 Main Road, Dharmapuri, Tamil Nadu 636701", True), ("", True), ("12 Main Road, Dharmapuri", False),
                                     ("12 Main Road, Dharmapuri 036701", False), ("221B Baker Street, London NW1 6XE", False)])
def test_an_address_ends_with_an_indian_pin(addr, ok):
    from pydantic import BaseModel, ValidationError
    from app.india_types import INAddress
    class X(BaseModel): a: INAddress = ""
    if ok: assert X(a=addr).a == addr
    else:
        with pytest.raises(ValidationError): X(a=addr)
