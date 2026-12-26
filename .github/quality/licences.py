"""Licence gate: everything we ship (server, app, panel, website, web app) must have a licence that lets us sell the product and keep our own code closed.
npm packages name theirs in the lock files; for Python the package list (pypi.org) is asked; the few Android libraries are listed here. Packages used
only while building or testing don't count. A licence that is not in OK fails until somebody has read it: put it in OK, or the package in READ with the reason.
Usage: python licences.py [folder of the repository]. The longer review: docs/audit/DEPENDENCY_AND_LICENSE_AUDIT.md."""
import glob, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

OK = set("""MIT MIT-0 MIT-CMU HPND ISC 0BSD BSD BSD-2-Clause BSD-3-Clause Apache-2.0 PSF-2.0 Python-2.0 CNRI-Python Unlicense CC0-1.0 CC-BY-4.0 BlueOak-1.0.0 Zlib
OFL-1.1 MPL-2.0 LLVM-exception""".split())      # OFL: fonts. MPL: only a changed file of theirs would have to be shown, and we change none.
LIBRARY = "LGPL: used unchanged as a separate library on the server, which it allows; the notice stays in THIRD_PARTY_NOTICES"
READ = {"psycopg": LIBRARY, "psycopg-binary": LIBRARY}      # read by a person, with the reason
WORDS = {"mit license": "MIT", "mit": "MIT", "bsd license": "BSD", "apache software license": "Apache-2.0", "apache 2.0": "Apache-2.0", "apache license 2.0": "Apache-2.0", "apache 2": "Apache-2.0", "apache license, version 2.0": "Apache-2.0",
         "python software foundation license": "PSF-2.0", "isc license (iscl)": "ISC", "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0", "the unlicense (unlicense)": "Unlicense", "3-clause bsd license": "BSD-3-Clause", "new bsd": "BSD-3-Clause"}
ANDROID = {"androidx.": "Apache-2.0", "host.exp.exponent:": "MIT", "com.google.android.gms:": "Google's Android SDK terms", "com.android.billingclient:": "Google's Android SDK terms"}      # free to put into an app


def fine(expression: str) -> bool:
    """An SPDX line: with OR one side is enough, with AND (and WITH) every side has to be fine."""
    parts = re.findall(r"[()]|[^\s()]+", expression or ""); at = 0
    def side() -> bool:
        nonlocal at
        if at >= len(parts): return False
        word = parts[at]; at += 1
        if word != "(": return word in OK
        inside = either(); closed = at < len(parts) and parts[at] == ")"; at += 1
        return inside and closed
    def both() -> bool:
        nonlocal at; good = side()
        while at < len(parts) and parts[at].upper() in ("AND", "WITH"): at += 1; good = side() and good
        return good
    def either() -> bool:
        nonlocal at; good = both()
        while at < len(parts) and parts[at].upper() == "OR": at += 1; good = both() or good
        return good
    return either() and at == len(parts)


def npm(folder: str) -> list:
    """(where, package, licence) of what ships from the lock files of the app, the panel, the website and the web app."""
    out = []
    for lock in sorted(glob.glob(os.path.join(folder, "*", "package-lock.json"))):
        for path, p in json.load(open(lock, encoding="utf-8"))["packages"].items():
            if "node_modules/" in path and not p.get("dev") and not p.get("link"): out.append((os.path.basename(os.path.dirname(lock)), f'{path.split("node_modules/")[-1]} {p.get("version")}', str(p.get("license") or "")))
    return out


def unnamed(folder: str) -> list:
    """What we ship, but what stands in neither list of names and licence texts: landing/public/licences.txt (phones and browsers), THIRD_PARTY_NOTICES (server)."""
    read = lambda f: open(os.path.join(folder, f), encoding="utf-8").read(); plain = lambda n: re.sub(r"[-_.]+", "-", n).lower()  # noqa: E731
    known = set(re.findall(r"^(\S+) \d", read("landing/public/licences.txt"), re.M)); server = {plain(n) for n in re.findall(r"^### (\S+) ", read("THIRD_PARTY_NOTICES"), re.M)}; out = set()
    for lock in glob.glob(os.path.join(folder, "*", "package-lock.json")):
        for path, p in json.load(open(lock, encoding="utf-8"))["packages"].items():
            if "node_modules/" in path and not any(p.get(k) for k in ("dev", "devOptional", "optional", "link")): out.add(path.split("node_modules/")[-1])
    return sorted(out - known) + sorted(n for n in re.findall(r"^([\w.\-]+)(?:\[[^\]]*\])?==", read("backend/requirements.lock"), re.M) if plain(n) not in server)


def told(info: dict) -> str:
    """What a Python package says about itself: the exact line, else its class, else its short word."""
    if info.get("license_expression"): return info["license_expression"]
    classes = [WORDS.get(c.split(" :: ")[-1].lower(), c.split(" :: ")[-1]) for c in info.get("classifiers") or [] if c.startswith("License ::") and c not in ("License :: OSI Approved", "License :: DFSG approved")]
    if classes: return " AND ".join(c if c in OK else c.replace(" ", "-") for c in classes)
    word = (info.get("license") or "").strip(); return WORDS.get(word.lower(), word if len(word) <= 60 else "")


def pypi(name: str, version: str) -> str:
    for wait in (1, 4, 10, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://pypi.org/pypi/{name}/{version}/json", headers={"User-Agent": "licence-check"}), timeout=20) as r: return told(json.load(r)["info"])
        except OSError as e:
            if not wait: sys.exit(f"::error::pypi.org gave no answer for {name} {version}: {e}. Nothing was checked; run it again.")
            time.sleep(wait)


def python(folder: str) -> list:
    pins = re.findall(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==([^\s;\\]+)", open(os.path.join(folder, "backend/requirements.lock"), encoding="utf-8").read(), re.M)
    with ThreadPoolExecutor(8) as pool: return [("server", f"{n} {v}", licence) for (n, v), licence in zip(pins, pool.map(lambda p: pypi(*p), pins))]


def android(folder: str) -> list:
    out = []
    for f in sorted(glob.glob(os.path.join(folder, "mobile/modules/*/android/build.gradle"))):
        for lib in re.findall(r"""^\s*(?:implementation|api)\b.*?["']([\w.]+:[\w.-]+:[^"']+)["']""", open(f, encoding="utf-8").read(), re.M):
            out.append((f.split(os.sep)[-3], lib, next((v for k, v in ANDROID.items() if lib.startswith(k)), "")))
    return out


def bad(rows: list) -> list: return [r for r in rows if r[1].split(" ")[0] not in READ and not fine(r[2]) and r[2] not in ANDROID.values()]


def self_test():
    assert fine("MIT") and fine("(BSD-3-Clause OR GPL-2.0)") and fine("MIT AND OFL-1.1") and fine("Apache-2.0 WITH LLVM-exception") and fine("(MIT OR GPL-3.0) AND ISC")
    assert not any(map(fine, ["", "GPL-3.0", "MIT AND GPL-2.0-only", "AGPL-3.0-only OR SSPL-1.0", "SEE LICENSE IN LICENSE.md", "UNLICENSED", "(MIT", "MIT ISC", "BUSL-1.1", "CC-BY-NC-4.0"]))
    assert told({"license_expression": "MIT"}) == "MIT" and fine(told({"classifiers": ["License :: OSI Approved :: BSD License"]})) and fine(told({"license": "Apache 2.0"})) and told({"license": "x" * 900}) == ""
    assert fine(told({"classifiers": ["License :: DFSG approved", "License :: OSI Approved :: MIT License"]}))
    assert not fine(told({"classifiers": ["License :: OSI Approved :: MIT License", "License :: OSI Approved :: GNU General Public License v3 (GPLv3)"]})) and not fine(told({}))
    assert [r[1] for r in bad([("server", "psycopg 3", "LGPL-3.0-only"), ("server", "other 1", "LGPL-3.0-only"), ("tv", "androidx.x:y:1", "Apache-2.0"), ("tv", "a.b:c:1", "")])] == ["other 1", "a.b:c:1"]


if __name__ == "__main__":
    self_test(); folder = sys.argv[1] if len(sys.argv) > 1 else "."; rows = npm(folder) + python(folder) + android(folder); found = bad(rows)
    for where, name, licence in found: print(f"::error::{where}: {name} has the licence {licence or 'nobody named'}. Read it, then see the top of .github/quality/licences.py")
    if late := unnamed(folder): print(f"::warning::{len(late)} new packages are not in our lists of names and licence texts yet ({', '.join(late[:8])}). See the top of scripts/gen_third_party_notices.py")
    count = {}
    for where, *_ in rows: count[where] = count.get(where, 0) + 1
    if min(count.get("server", 0), count.get("mobile", 0)) < 40: sys.exit(f"::error::too few packages found, so the lock files were not read: {count}")
    print(f"licences: {len(rows)} packages ({', '.join(f'{k} {v}' for k, v in count.items())}), {len(found)} to read"); sys.exit(1 if found else 0)
