"""Every module under app that registers SQLAlchemy listeners is loaded by `import app.main`. A listener added later, at a first import inside a request or a
worker, changes the list another thread may be walking in its commit: "deque mutated during iteration", a 500 after the change was saved.
Asked in a fresh process, with a spy on event.listen / listens_for, not by reading text. Needs no database."""
import os, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CODE = r"""
import sys, importlib, pathlib
from sqlalchemy import event
import sqlalchemy.event.api as api
seen = []; real, real_for = api.listen, api.listens_for
def listen(target, name, fn, *a, **k): seen.append(getattr(fn, '__module__', '?')); return real(target, name, fn, *a, **k)
def listens_for(target, name, *a, **k):
    def deco(fn): seen.append(fn.__module__); return real_for(target, name, *a, **k)(fn)
    return deco
api.listen = event.listen = listen; api.listens_for = event.listens_for = listens_for
import app, app.main
n = len(seen); root = pathlib.Path(app.__path__[0]); failed = []
for p in sorted(root.rglob('*.py')):
    if p.name == '__main__.py': continue
    parts = p.relative_to(root.parent).with_suffix('').parts; m = '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)
    if m in sys.modules: continue
    try: importlib.import_module(m)
    except SystemExit: pass
    except Exception as e: failed.append(f'{m}: {type(e).__name__}')
late = sorted({m for m in seen[n:] if m.split('.')[0] == 'app'})
print('AT START', len({m for m in seen[:n] if m.split('.')[0] == 'app'}), 'FAILED', failed, 'LATE', late); sys.exit(1 if late else 0)
"""

def _ask(root): return subprocess.run([sys.executable, "-c", CODE], cwd=root, env=os.environ.copy(), capture_output=True, text=True, timeout=240)


def test_every_module_with_listeners_is_loaded_at_the_start():
    r = _ask(ROOT); assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    assert int(r.stdout.split("AT START ")[1].split()[0]) > 0, "the spy saw no listener at all: it proves nothing"


def test_a_planted_late_listener_is_found(tmp_path):
    """The control: also one folder deep, also with the decorator and with the function."""
    for i, (where, how) in enumerate([("late_a.py", "@event.listens_for(Session, 'after_commit')\ndef f(s): pass"), ("deep/late_b.py", "def f(s): pass\nevent.listen(Session, 'after_commit', f)")]):
        root = tmp_path / str(i); shutil.copytree(ROOT / "app", root / "app", ignore=shutil.ignore_patterns("__pycache__"))
        p = root / "app" / where; p.parent.mkdir(exist_ok=True); (p.parent / "__init__.py").touch(); p.write_text(f"from sqlalchemy import event\nfrom sqlalchemy.orm import Session\n{how}\n")
        r = _ask(root); assert r.returncode == 1 and "late_" in r.stdout.split("LATE")[1], (r.stdout + r.stderr)[-800:]
