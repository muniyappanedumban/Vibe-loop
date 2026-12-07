"""Audit A3: an ad can only target the topics people pick from."""
import pytest
from fastapi import HTTPException
from app.routes_advertisers import validate_targeting


def test_listed_interests_only():
    assert validate_targeting({"interests": ["food", "Travel"]})["interests"] == ["food", "Travel"]
    for x in ("religion", "HIV", "caste", "", 5, None):
        with pytest.raises(HTTPException) as e: validate_targeting({"interests": ["food", x]})
        assert e.value.status_code == 400 and e.value.detail.startswith("Pick interests from this list: Food, Travel")
