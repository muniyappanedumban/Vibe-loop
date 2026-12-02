"""R61 (owner): what a person fills in is optional unless law or safety needs it. These fields were required and now aren't."""
from app.routes_advertisers import AdvIn, CampaignIn
from app.routes_groups import RoomIn
from app.glow_trails import TrailIn


def test_the_models_take_them_empty():
    assert AdvIn(businessName="Asha Sweets", email="a@b.in").category == "other"          # legal identity stays required, category doesn't
    assert CampaignIn(budget=150000, startAt=1, endAt=2).name == ""                       # creative/budget/dates stay required (R61 rule 3)
    assert RoomIn().title == "" and TrailIn(kind="trail", items=[]).title == ""


def test_still_required_where_law_needs_it():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError): AdvIn(email="a@b.in")                            # business name: advertiser identity
    with pytest.raises(ValidationError): CampaignIn(startAt=1, endAt=2)                    # budget


def test_the_org_role_defaults_to_member():
    from app.routes_org import MemberIn
    assert MemberIn(handle="@riya").role == "member"
