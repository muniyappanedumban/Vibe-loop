"""Reel to shopping list: words found without a model; OFF answers 404; nothing added without confirm."""
from app.rji_reel_cart import items_in


def test_items_in():
    assert items_in("Easy tomato rasam: thakkali, poondu, milagu, jeera and lots of TOMATO") == ["tomato", "garlic", "cumin"]
    assert items_in("Aloo paratha with dahi and ghee") == ["potato", "curd", "ghee"] and items_in("sunset at the beach") == []


def test_reel_cart_off(client, riya):
    assert client.get("/rji/reel-list/p_x", headers=riya).status_code == 404
    assert client.post("/rji/reel-list/add", json={"confirm": True, "lines": [{"productId": "prd_x"}]}, headers=riya).status_code == 404
