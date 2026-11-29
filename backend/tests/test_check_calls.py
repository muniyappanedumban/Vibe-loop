"""scripts/check_calls.py itself: it finds the planted faults and only those, and says so when it has gone blind. No database."""
import importlib.util, pathlib
import pytest

P = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "check_calls.py"
def load(src=None):
    s = importlib.util.spec_from_file_location("check_calls", P); m = importlib.util.module_from_spec(s)
    exec(compile(src or P.read_text(), str(P), "exec"), m.__dict__); m.__dict__["ROOT"] = P.parent.parent; return m

def test_the_control_holds(): assert load().control() == []
def test_this_tree_is_clean(): assert load().main([]) == 0
@pytest.mark.parametrize("fault", ["def zz():\n    from . import makerchecker as MC\n    MC.gate(None, 1, 2, 3, {}, nope=True)\n", "from .ledger import held\nheld()\n"])
def test_a_planted_fault_in_the_real_tree_is_found(monkeypatch, capsys, fault):
    m = load(); real = m.tree_files(); m.tree_files = lambda: {**real, "backend/app/zz_planted.py": fault}
    assert m.main([]) == 1 and "app.zz_planted" in capsys.readouterr().out
def test_too_few_calls_is_a_failure(capsys):
    m = load(); m.tree_files = lambda: {"backend/app/a.py": "def f(): pass\nf()\n"}; assert m.main([]) == 1 and "blind" in capsys.readouterr().out
def test_a_blind_check_stops_before_it_says_anything_is_clean(capsys):
    m = load(); m.run = lambda files: (10**6, []); assert m.main([]) == 2 and "CONTROL FAILED" in capsys.readouterr().out
