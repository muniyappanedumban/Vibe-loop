"""scripts/find_unreliable_tests.py: only a test that did both on the same code counts."""
import importlib.util, json, pathlib

def test_same_code_both_results():
    spec = importlib.util.spec_from_file_location("fut", pathlib.Path(__file__).parents[2] / "scripts" / "find_unreliable_tests.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    rows = [("a", "1", True), ("a", "1", False), ("a", "1", True), ("b", "1", True), ("b", "2", False), ("c", "1", False), ("c", "1", False)]
    lines = [json.dumps({"test": t, "code": c, "ok": ok}) for t, c, ok in rows] + ['{"test": "a", "co', "", "[]"]
    assert m.unreliable(lines) == [("a", 1, 3)]
