"""R185: a setting's rule can limit it to free or paid plans, and to a stable percentage of people."""
import pytest
from fastapi import HTTPException
from types import SimpleNamespace
from app import settings_registry as SR
from app import admin_settings_registry as AR

ROW = {"id": "shield.private", "name": "Private", "kind": "yesno", "store": "x", "gate": None, "default": True, "allowed": None, "change": "anyone",
       "platform": None, "high": False}


def _state(monkeypatch, rule, plan="", uid="u1"):
    monkeypatch.setattr(SR, "plan_of", lambda db, u: plan)
    monkeypatch.setattr(SR, "_read", lambda u, store: None)
    return SR.state(None, SimpleNamespace(id=uid), ROW, {ROW["id"]: rule}, None)


def test_paid_only_hides_from_free_users(monkeypatch):
    s = _state(monkeypatch, {"access": "paid"}, plan="")
    assert s["may"] is False and s["why"] == "paid plan only"


def test_paid_only_open_to_paid_users(monkeypatch):
    assert _state(monkeypatch, {"access": "paid"}, plan="plus")["may"] is True


def test_free_only_hides_from_paid_users(monkeypatch):
    s = _state(monkeypatch, {"access": "free"}, plan="plus")
    assert s["may"] is False and s["why"] == "free only"


def test_any_access_is_open(monkeypatch):
    assert _state(monkeypatch, {"access": "any"}, plan="")["may"] is True


def test_zero_percent_rollout_excludes_everyone(monkeypatch):
    assert _state(monkeypatch, {"rolloutPct": 0})["may"] is False


def test_full_rollout_includes_everyone(monkeypatch):
    assert _state(monkeypatch, {"rolloutPct": 100})["may"] is True


def test_rollout_is_stable_for_one_person(monkeypatch):
    a = _state(monkeypatch, {"rolloutPct": 50}, uid="same-person")["may"]
    b = _state(monkeypatch, {"rolloutPct": 50}, uid="same-person")["may"]
    assert a == b


def test_clean_refuses_unknown_access():
    with pytest.raises(HTTPException) as e:
        AR._clean({"shield.private": {"access": "gold"}})
    assert e.value.status_code == 422


@pytest.mark.parametrize("bad", [-1, 101, 2.5, True, "50"])
def test_clean_refuses_bad_rollout(bad):
    with pytest.raises(HTTPException) as e:
        AR._clean({"shield.private": {"rolloutPct": bad}})
    assert e.value.status_code == 422


def test_clean_keeps_valid_access_and_rollout():
    out = AR._clean({"shield.private": {"access": "paid", "rolloutPct": 25, "junk": 1}})
    assert out == {"shield.private": {"access": "paid", "rolloutPct": 25}}
