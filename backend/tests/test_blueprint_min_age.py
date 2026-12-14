"""L1478: a layout with a minimum age is shown only to people whose birth date says they are old enough; no birth date is never enough."""
from types import SimpleNamespace
from app.routes_blueprint import _allowed_for

def person(**profile): return SimpleNamespace(profile=profile)
SPEC = {"access": {"minAge": 18}}

def test_no_birth_date_is_not_old_enough():
    assert _allowed_for(SPEC, person(), "9.9.9") is False
    assert _allowed_for(SPEC, person(age=30), "9.9.9") is False          # a bare "age" field isn't proof
    assert _allowed_for(SPEC, person(teen=False), "9.9.9") is False

def test_the_birth_date_decides():
    assert _allowed_for(SPEC, person(birthDate="1990-01-01"), "9.9.9") is True
    assert _allowed_for(SPEC, person(birthDate="2015-01-01"), "9.9.9") is False
    assert _allowed_for(SPEC, person(birthDate="1990-01-01", teen=True), "9.9.9") is False

def test_no_minimum_age_no_check():
    assert _allowed_for({}, person(), "9.9.9") is True
