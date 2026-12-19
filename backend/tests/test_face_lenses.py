"""Face lenses: every switch registered and OFF; each lens needs the main switch (the dependency rule cuts it)."""
from app.config_resolver import BASE
from app.feature_registry import META
from app.face_lenses import LENSES


def test_all_off_and_each_lens_needs_the_main_switch():
    assert BASE["features"]["faceLenses"] is False
    for l in LENSES:
        assert BASE["features"][f"faceLens_{l}"] is False and META[f"faceLens_{l}"][3] == ["faceLenses"]
    assert len(set(LENSES)) == len(LENSES) == 12      # 8 + four 3D-look masks (owner 20 Dec)
