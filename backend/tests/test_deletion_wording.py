"""While ERASURE_HOLD is on, nothing we show promises a date for the erasure (vibeloop1/vibeloop6, 30 Nov): the public page, the
API the app reads, and the notice staff send all say "after a review, within the period the law allows". With it off, the date stays."""
import pytest


@pytest.mark.parametrize("held", [True, False])
def test_public_delete_page(client, monkeypatch, held):
    monkeypatch.setenv("ERASURE_HOLD", "1" if held else "0")
    t = client.get("/_site/delete-account").text
    assert ("after a review, within the period the law allows" in t) is held
    assert "hidden from everyone at once" in t      # true since 33817f7c (hidden while the deletion waits)
    assert ("days</b> after you ask" in t) is (not held)


@pytest.mark.parametrize("held", [True, False])
def test_the_app_is_told(client, riya, monkeypatch, held):
    monkeypatch.setenv("ERASURE_HOLD", "1" if held else "0")
    r = client.get("/me/deletion", headers=riya); assert r.status_code == 200 and r.json()["erasureHeld"] is held


def test_staff_notice_names_no_date_while_held():
    import inspect
    from app import privacy_act
    src = inspect.getsource(privacy_act)
    assert 'if held() else f"You asked for it. On the day {days} days from now' in src      # the dated text only when not held
