"""R114 port (vibeloop2), the non-ads half of 7739831b9: one rule for every place that counts people by place (small_groups), used by pulse.
The ads half (campaign_reports, the estimate, a narrow campaign not running) is ported in vibeloop8's ads lane."""
from app import small_groups as SG


def test_folding():
    f = SG.folded
    assert f({"TN": 60, "KA": 70}) == {"TN": 60, "KA": 70} and f({"TN": 49}) == {} and f({"TN": 50}) == {"TN": 50} and f({}) == {}
    assert f({"TN": 200, "KA": 60, "KL": 1}) == {"TN": 200, "other": 60} and f({"TN": 200, "KL": 60, "AP": 40, "GA": 30}) == {"TN": 200, "KL": 60, "other": 70}
    assert f({"TN": 60, "": 70, "unknown": 5, None: 1}) == {"TN": 60, "other": 80} and f({"TN": 60, "KL": 3}) == {"other": 60} and f({"TN": 55}) == {"TN": 60}


def test_hide_and_total():
    shown = SG.hide({"a": {"v": 100}, "b": {"v": 60}, "c": {"v": 3}})
    assert shown["c"] is None and shown["b"] is None and shown["a"] == {"v": 100}      # one hidden row alone would be one subtraction away
    assert SG.total(shown) == {"v": 100}


def test_pulse_by_state_never_shows_a_small_group(client, admin):
    r = client.get("/admin/pulse/overview", headers=admin)
    if r.status_code == 200:
        for k, n in (r.json().get("people", {}).get("byState") or {}).items(): assert n >= SG.FLOOR, (k, n)
