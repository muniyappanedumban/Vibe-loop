"""The assistant's name (owner, 13 Dec 2026): RAJI. "RJI" and "RJI AI" are written nowhere a person can see; code names stay."""
import importlib.util, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("rename_raji", ROOT / "scripts" / "rename_raji.py"); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)


def test_the_written_name_changes_and_drops_ai():
    assert R.renamed('title="RJI AI" · Ask RJI · "Hi\\nRJI AI\'s plan" · an RJI AI plan') == 'title="RAJI" · Ask RAJI · "Hi\\nRAJI\'s plan" · a RAJI plan'


def test_code_names_and_ai_labels_stay():
    for keep in ("RJI_ENGINES_DIR", "RJI1", "features.rji", "/rji/plans", "SCREENSHOTS/RJI-AI/x", "Made with AI", "AI-generated"):
        assert R.renamed(f'a = "{keep}"') == f'a = "{keep}"', keep


def test_nothing_a_person_sees_still_says_the_old_name():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "rename_raji.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:]
