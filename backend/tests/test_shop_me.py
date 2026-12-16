"""What one person wants to see of the shop (shop_me.py)."""
import pytest
from sqlalchemy import select
from app import models as M, shop_me as S, realtime as RT
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(monkeypatch):
    have = {"shop"} | set(S.PARTS.values()); real = RT.feature
    monkeypatch.setattr(RT, "feature", lambda db, u, f, side=None: f in have if f.startswith("shop") else real(db, u, f, side)); return have


def test_every_switch_starts_off(): assert all(BASE["features"][k] is False for k in ("shopNear", "shopVideos", "shopPriceDrop", "shopBack"))


def test_closed_while_the_shop_is_off(client, riya):
    assert client.get("/shop/me", headers=riya).status_code == 404 and client.put("/shop/me", json={"simple": False}, headers=riya).status_code == 404


def test_a_person_chooses_and_the_choice_stays_with_them(client, riya, on):
    d = client.get("/shop/me", headers=riya).json()
    assert d["simple"] is True and d["parts"]["near"] == {"allowed": True, "on": True}
    d = client.put("/shop/me", json={"simple": False, "parts": {"near": False}}, headers=riya).json(); assert d["simple"] is False and d["parts"]["near"]["on"] is False and d["parts"]["offers"]["on"] is True
    with SessionLocal() as db: assert S.wants(db, db.get(M.User, "usr_riya"), "near") is False and S.wants(db, db.scalar(select(M.User).where(M.User.id != "usr_riya")), "near") is True
    assert client.put("/shop/me", json={"parts": {"near": True}}, headers=riya).json()["simple"] is False


def test_a_part_that_admin_has_off_cannot_be_chosen(client, riya, on):
    on.discard("shopRewards"); assert client.get("/shop/me", headers=riya).json()["parts"]["rewards"]["allowed"] is False
    assert client.put("/shop/me", json={"parts": {"rewards": True}}, headers=riya).status_code == 404
    assert client.put("/shop/me", json={"parts": {"cart": False}}, headers=riya).status_code == 422 and client.put("/shop/me", json={"simple": "no"}, headers=riya).status_code == 422
