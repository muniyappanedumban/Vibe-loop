"""vl5 biz_money: four shop parts, OFF by default (404), registered as shop switches."""
from app import biz_money as BM
from app.config_resolver import BASE
from app.feature_registry import META


def test_parts_off_and_registered():
    for k in BM.PARTS: assert BASE["features"][k] is False and k in META, k


def test_off_means_404(client, riya):
    for p in ("/shop/stores/x/morning", "/shop/stores/x/gst-month?month=2026-12", "/shop/stores/x/closing"):
        assert client.get(p, headers=riya).status_code == 404, p
    assert client.post("/shop/stores/x/khata/usr_asha/remind", headers=riya).status_code == 404
