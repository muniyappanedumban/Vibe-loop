"""deploy/production/publish-web.sh in folders of its own: nothing without --yes, the folder stays the same one, and the version before comes back."""
import hashlib, os, subprocess, tarfile
from pathlib import Path

SH = Path(__file__).resolve().parents[2] / "deploy/production/publish-web.sh"


def run(*a): return subprocess.run(["bash", str(SH), *map(str, a)], capture_output=True, text=True, timeout=60)


def made(tmp, n, files):
    src = tmp / f"src{n}"
    for k, v in files.items(): (src / k).parent.mkdir(parents=True, exist_ok=True); (src / k).write_text(v)
    f = tmp / f"vibeloop-app-{n}.tgz"
    with tarfile.open(f, "w:gz") as t: t.add(src, ".")
    Path(f"{f}.sha256").write_text(hashlib.sha256(f.read_bytes()).hexdigest() + "\n"); return f


def test_publish_and_back(tmp_path):
    d = tmp_path / "web-app"; d.mkdir(); node = os.stat(d).st_ino
    one, two, three = (made(tmp_path, n, {"index.html": f"page {n}", f"js/a b {n}.js": n}) for n in ("1", "2", "3"))
    assert "Nothing was changed" in run("install", one, d).stdout and not list(d.iterdir())
    for f in (one, two):
        r = run("install", f, d, "--yes"); assert r.returncode == 0, r.stderr
    assert (d / "index.html").read_text() == "page 2" and (d / "js/a b 1.js").exists() and os.stat(d).st_ino == node      # an open page of version 1 still works
    assert run("back", d).returncode == 0 and (d / "index.html").read_text() == "page 2"
    assert run("back", d, "--yes").returncode == 0 and (d / "index.html").read_text() == "page 1"
    assert run("back", d, "--yes").returncode == 0 and (d / "index.html").read_text() == "page 2"
    assert run("install", three, d, "--yes").returncode == 0 and not (d / "js/a b 1.js").exists() and (d / "js/a b 2.js").exists()
    assert not (tmp_path / "web-app.busy").exists()


def test_refuses(tmp_path):
    d = tmp_path / "web-app"; f = made(tmp_path, "1", {"index.html": "x"})
    assert run("back", d, "--yes").returncode == 1
    assert run("install", f, tmp_path / "ads-portal", "--yes").returncode == 1      # the app's files in the Ads Manager's folder
    Path(f"{f}.sha256").write_text("0" * 64); assert run("install", f, d, "--yes").returncode == 1
    e = made(tmp_path, "2", {"other.html": "x"}); assert run("install", e, d, "--yes").returncode == 1 and not d.exists()
    assert run("build", "app", tmp_path).returncode == 1      # no API_URL
