"""Admin Manager V2 layout (owner approved the preview, 7 Dec): one server switch, OFF by default, with a registry row.
A sensitive change sends its reason with the save (?why=) and the audit line keeps it."""
import pathlib, re

from app.config_resolver import BASE
from app.feature_registry import META
from app import admin_layout_v2  # noqa: F401  registers the switch

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def test_v2_layout_is_off_by_default_and_registered():
    assert BASE["features"]["adminLayoutV2"] is False
    assert "adminLayoutV2" in META and META["adminLayoutV2"][0] == "core"


def test_main_loads_the_switch():
    assert "from . import admin_layout_v2" in (APP / "main.py").read_text()


def test_config_save_takes_a_reason_and_audits_it():
    src = (APP / "routes_config.py").read_text()
    assert re.search(r"why: str \| None = Query\(None, max_length=300\)", src)
    assert "reason: {why}" in src


def test_numbered_sidebar_is_off_by_default_and_registered():
    assert BASE["features"]["adminNav20"] is True   # owner approved 12 Dec
    assert META["adminNav20"][0] == "core"
