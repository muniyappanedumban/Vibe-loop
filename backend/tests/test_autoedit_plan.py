"""R125 one-tap automatic edit: one plan from pauses, scene changes and the beat, never applied on the server; OFF behind its own switch."""
from app.video_ops import plan_of, PAD, SNAP


def test_pauses_become_cuts_untrimmed_because_the_app_leaves_the_air():
    assert PAD == 0.0                                                      # lib/timeline.ts addSuggested keeps 0.12 s on each side itself
    p = plan_of([{"at": 2.0, "until": 3.5}, {"at": 7.0, "until": 7.5}], [], [], 10.0)
    assert p["cuts"] == [{"at": 2.0, "until": 3.5}]                         # the 0.5 s pause is too short to cut
    assert p["keptSec"] == round(10.0 - (3.5 - PAD - 2.0 - PAD), 2)


def test_splits_move_to_a_close_beat_only():
    p = plan_of([], [4.1, 8.0], [4.0, 6.0, 9.0], 12.0)
    assert p["splits"] == [4.0, 8.0] and p["onBeat"] == 1                  # 8.0 has no beat within SNAP: it stays
    assert SNAP <= 0.25


def test_splits_inside_a_cut_or_too_close_are_dropped():
    p = plan_of([{"at": 1.0, "until": 3.0}], [2.0, 5.0, 5.3, 11.0], [], 10.0)
    assert p["splits"] == [5.0]                                            # 2.0 is in the cut, 5.3 too close, 11.0 past the end


def test_a_cut_never_runs_past_the_end_and_empty_input_is_an_empty_plan():
    assert plan_of([{"at": 8.0, "until": 12.0}], [], [], 10.0)["cuts"] == [{"at": 8.0 + PAD, "until": 10.0}]
    assert plan_of([], [], [], 0) == {"cuts": [], "splits": [], "onBeat": 0, "keptSec": None}


def test_one_tap_is_off_and_needs_its_own_switch(client, riya):
    from app.config_resolver import BASE
    assert BASE["features"]["autoEditOneTap"] is False and BASE["features"]["autoEdits"] is False
    from app.feature_registry import META
    assert META["autoEditOneTap"][3] == ["autoEdits", "videoTimeline"]


def test_on_beat_counts_only_kept_splits():
    p = plan_of([{"at": 1.0, "until": 3.0}], [2.1, 6.1], [2.0, 6.0], 10.0)   # 2.1 moves to 2.0 but lies in the cut, so it is dropped
    assert p["splits"] == [6.0] and p["onBeat"] == 1
