#!/usr/bin/env python3
"""Writes down whose free software we use, with the full licence texts. Run it again after packages were added (npm ci in the four folders first).

  python3 scripts/gen_third_party_notices.py [folder whose mobile, web, landing and admin hold node_modules; default: this repository]
      landing/public/licences.txt           what reaches people's phones and browsers. Shown on the website (/licences) and linked in the app
      landing/src/content/licences.json     the short numbers of that page
  python3 scripts/gen_third_party_notices.py --android <mobile/android/app/build/outputs/sdk-dependencies/release/sdkDependencies.txt>      after an app build, on the same computer:
      mobile/android-parts.json             the Android parts inside the app, as the build itself wrote them down; the first command puts them at the end of the list
  python3 scripts/gen_third_party_notices.py --server <pip-licenses json>      THIRD_PARTY_NOTICES: what only runs on our server
      python3.12 -m venv /tmp/lic && /tmp/lic/bin/pip install --require-hashes -r backend/requirements.lock pip-licenses
      /tmp/lic/bin/pip-licenses --from=mixed --with-urls --with-license-file --no-license-path --format=json --ignore-packages pip-licenses prettytable wcwidth > /tmp/py.json

The same licence text is printed once, with every part that uses it and its copyright line above. Nothing is made up: a part without a text of its own says so."""
import json, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; APPS = ("mobile", "web", "landing", "admin")
IMAGES = [  # (component, version/tag, license, where, note)
    ("python", "3.12-slim (Debian 13)", "PSF-2.0 (CPython); Debian packages: various OSS", "deploy/Dockerfile", ""),
    ("FFmpeg", "7.1.5 (Debian 13 package, built --enable-gpl --enable-libx264)", "GPL-2.0-or-later (this build)", "deploy/Dockerfile (apt-get install ffmpeg)",
     "Used as a separate program via subprocess (render worker, media metadata strip); not linked. Source: Debian (sources.debian.org/src/ffmpeg)."),
    ("PostgreSQL", "postgres:16-alpine", "PostgreSQL License", "deploy/staging/docker-compose.yml", ""),
    ("Valkey", "8 (replaces Redis 7.4 since #178)", "BSD-3-Clause", "deploy/docker-compose*.yml, deploy/staging/docker-compose.yml", ""),
    ("coturn", "coturn/coturn:4.6", "BSD-3-Clause", "deploy/staging/docker-compose.yml", ""),
    ("Caddy", "caddy:2-alpine", "Apache-2.0", "deploy/staging/Dockerfile.admin", ""),
    ("Node.js", "node:22-alpine / node:24-alpine (build only)", "MIT (Node.js); Alpine packages: various OSS", "landing/Dockerfile, deploy/staging/Dockerfile.admin", "Build stage only."),
    ("Alpine Linux base", "3.x", "Various OSS (musl MIT, BusyBox GPL-2.0)", "all *-alpine images", "Unmodified OS packages."),
    ("MediaPipe Tasks Vision", "1.5.0 and its hand sign, body position and face shape models (Google)", "Apache-2.0", "backend/app/engine_packs.py", "Fetched by the server from pinned addresses only when staff ask for it; runs in the camera page on the phone."),
    ("MediaPipe canonical face model", "the neutral head of 468 points (Google)", "Apache-2.0", "backend/app/assets/eye/head.json", "Turned into our own number list; the start of every 3D head in My avatar. No person was measured for it here."),
    ("Blender", "4.5 (not part of any image)", "GPL-3.0-or-later", "deploy/rji-engines/people3d_cli.py", "Only used when the owner puts it on the server for the 3D workshop: a separate program, started by itself; not linked, not handed out. Source: blender.org."),
]
FILE = re.compile(r"^(licen[cs]e|copying|notice|unlicense)([-._ ].*)?$", re.I); CODE = (".js", ".cjs", ".mjs", ".ts", ".json", ".html")
RIGHT = re.compile(r"^\W*(?:portions |parts )?(?:copyright\b|\(c\)|©).*", re.I)      # a line that says whose it is, not one of the terms ("copyright notice", "copyright holders", "copyright license")
TERMS = re.compile(r"copyright (?:notice|holder|owner|licen[cs]e|law|\[yyyy\]|\{yyyy\}|and (?:permission|related|similar))|the above copyright", re.I)


def split(text: str) -> tuple[list, str]:
    """(whose it is, the terms)."""
    mine, rest = [], []
    for l in text.replace("\r", "").replace("\ufeff", "").split("\n"):
        (mine if RIGHT.match(l) and not TERMS.search(l) and len(l) < 300 else rest).append(l.strip() if RIGHT.match(l) else l.rstrip())
    return [x for x in dict.fromkeys(mine) if x], re.sub(r"\n{3,}", "\n\n", "\n".join(rest)).strip()


def same(terms: str) -> str:
    """Two texts are the same when only the title, the marks, the line breaks and the case differ."""
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"^\W*(?:the )?(?:mit|isc|bsd|apache)[^\n]*licen[cs]e[^\n]*\n", "", terms.strip().lower())).strip()


def kind(j: dict) -> str:
    x = j.get("license") or j.get("licenses") or ""
    if isinstance(x, list): x = " OR ".join(y.get("type", "") if isinstance(y, dict) else str(y) for y in x)
    return (x.get("type", "") if isinstance(x, dict) else str(x)).strip("() ") or "see its text"


def parts(at: Path) -> dict:
    """{(name, version): (licence, whose it is, terms)} of everything the apps ship."""
    out = {}
    for app in APPS:
        for key, v in json.loads((ROOT / app / "package-lock.json").read_text())["packages"].items():
            if not key or v.get("dev") or v.get("devOptional") or v.get("link"): continue
            d = at / app / key; name = key.split("node_modules/")[-1]
            if not (d / "package.json").is_file():
                if v.get("optional"): continue      # made for another computer
                sys.exit(f"{app}: {name} is not installed. Run npm ci in {app} first")
            j = json.loads((d / "package.json").read_text(errors="replace"))
            if (name, j.get("version", "")) in out: continue
            mine, terms = [], []
            for f in sorted(d.iterdir()):
                if f.is_file() and FILE.match(f.name) and f.suffix.lower() not in CODE and f.stat().st_size < 200_000: a, b = split(f.read_text(errors="replace")); mine += a; terms += [b] if b else []
            a = j.get("author"); who = (a.get("name", "") if isinstance(a, dict) else str(a or "")).split("<")[0].split("(http")[0].strip()
            out[(name, j.get("version", ""))] = (kind(j), list(dict.fromkeys(mine)) or ([f"by {who}"] if who else []), "\n\n".join(terms))
    return out


def public(rows: dict) -> tuple[str, dict]:
    groups, texts, kinds = defaultdict(list), {}, defaultdict(int)
    for (name, ver), (lic, mine, terms) in rows.items():
        k = same(terms); texts.setdefault(k, terms); groups[k].append((name, ver, lic, mine)); kinds[lic] += 1
    first = {}      # the text most parts of a licence use, for the parts that only name it
    for k, g in sorted(groups.items(), key=lambda x: -len(x[1])):
        for lic in {x[2] for x in g} if k else (): first.setdefault(lic, k)
    for row in groups.pop("", []): groups[first.get(row[2], "none:" + row[2])].append((*row[:3], [*row[3], "(only names its licence)"]))
    out = ["Free software in LoopVib", "", "LoopVib is built with the free software below. Thank you to everybody who wrote it.", "Each part stays under its own licence, printed under the parts that use it.",
           f"{len(rows)} parts of the phone app, the web app, the website and the staff panel.", ""]
    for k, g in sorted(groups.items(), key=lambda x: (-len(x[1]), x[1][0][0].lower())):
        out += ["=" * 70, f"{' / '.join(sorted({x[2] for x in g}))}: {len(g)} part{'s' if len(g) > 1 else ''}", ""]
        for name, ver, lic, mine in sorted(g, key=lambda x: x[0].lower()): out += [f"{name} {ver}", *(f"    {x}" for x in mine[:12])]
        out += ["", texts.get(k) or "The part brings no licence text. See its page on npmjs.com.", ""]
    names = defaultdict(int)
    for lic, n in kinds.items(): names[lic if n > 3 else "Others"] += n
    return "\n".join(out).rstrip() + "\n", {"parts": len(rows), "kinds": sorted(([k, n] for k, n in names.items()), key=lambda x: (x[0] == "Others", -x[1]))}


def one(name: str) -> str:
    """One short name for the many ways a licence is written in the Android parts. Google's own terms are free to use, but no free software: said as it is."""
    n = name.lower()
    for word, short in (("lgpl", "LGPL-2.1-or-later"), ("ml kit", "Google ML Kit terms (free to use, not free software)"), ("software development kit", "Android SDK licence (free to use, not free software)"), ("apache", "Apache-2.0"), ("mit", "MIT"), ("bsd-3", "BSD-3-Clause"), ("bsd", "BSD")):
        if word in n: return short
    return name


def android(path: str, cache: Path = Path.home() / ".gradle/caches/modules-2/files-2.1") -> list:
    """[name, version, licence, whose it is, address of the licence] from the build's own list and the papers (pom) that came with each part. The parts of npm packages stand in the list already."""
    import xml.etree.ElementTree as ET
    def look(g, a, v, deep=0):
        f = next(iter((cache / g / a / v).glob("*/*.pom")), None)
        if not f: return [], ""
        r = ET.fromstring(re.sub(r'\sxmlns="[^"]+"', "", f.read_text(errors="replace"), count=1)); word = lambda x, k: (x.findtext(k) or "").strip()
        lic = [(word(x, "name"), word(x, "url")) for x in r.findall("licenses/license")]; who = word(r, "organization/name") or ", ".join(dict.fromkeys(w for w in (word(x, "name") for x in r.findall("developers/developer")[:4]) if w))
        up = [word(r, "parent/" + k) for k in ("groupId", "artifactId", "version")]
        if (not lic or not who) and all(up) and deep < 4: more = look(*up, deep + 1); lic = lic or more[0]; who = who or more[1]
        return lic, who
    out = []
    for g, a, v in sorted(set(re.findall(r'groupId: "([^"]+)"\s+artifactId: "([^"]+)"\s+(?:classifier: "[^"]*"\s+)?version: "([^"]+)"', Path(path).read_text()))):
        if g.startswith("expo.modules.") or g in ("host.exp.exponent", "app.notifee"): continue      # npm packages: expo-* and @notifee/react-native
        lic, who = look(g, a, v)
        if not lic: sys.exit(f"{g}:{a} {v} names no licence. Look it up before it is published")
        out.append([f"{g}:{a}", v, " or ".join(dict.fromkeys(one(n) for n, _ in lic)), who, lic[0][1]])
    return out


def phone(rows: list) -> str:
    """The Android parts at the end of the public list, one group for each licence."""
    groups = defaultdict(list)
    for r in rows: groups[r[2]].append(r)
    out = ["", "=" * 70, f"Parts of the Android app: {len(rows)}", "", "They come from Google's and other makers' libraries and are inside the app for Android phones. The words of Apache-2.0, MIT and BSD-3-Clause are printed above; every group names the address of its licence.", ""]
    for lic, g in sorted(groups.items(), key=lambda x: (-len(x[1]), x[0])):
        out += ["-" * 70, f"{lic}: {len(g)} part{'s' if len(g) > 1 else ''}", *sorted({r[4] for r in g if r[4]}), ""] + [f"{n} {v}" + (f"\n    by {who}" if who else "") for n, v, _, who, _ in g] + [""]
    return "\n".join(out).rstrip() + "\n"


def server(py_path: str) -> str:
    out = ["VibeLoop — Third-party notices", "=" * 30, "", "What runs on our server only. Each part remains under its own licence.",
           "What reaches people's phones and browsers, with its licence texts: landing/public/licences.txt.", "Both are made by scripts/gen_third_party_notices.py. Review: docs/audit/DEPENDENCY_AND_LICENSE_AUDIT.md.", "", "", "## Container images and system programs", ""]
    out += [f"- {name} {ver} — {lic} — {where}" + (f"\n  {note}" if note else "") for name, ver, lic, where, note in IMAGES]; py = json.loads(Path(py_path).read_text()); out += ["", f"## Python packages (backend API) — {len(py)}", ""]
    for p in sorted(py, key=lambda x: x["Name"].lower()):
        t = p.get("LicenseText") or ""; out.append(f"### {p['Name']} {p['Version']} — {p['License']}\n{p.get('URL') or ''}\n" + (f"\n{t.strip()}\n" if t and t != "UNKNOWN" else ""))
    return "\n".join(out) + "\n"


def self_test():
    assert split("MIT License\n\nCopyright (c) 2020 A B\n\nThe above copyright notice and this permission notice") == (["Copyright (c) 2020 A B"], "MIT License\n\nThe above copyright notice and this permission notice")
    assert same("The MIT License (MIT)\n\nPermission is\nhereby granted,") == same("MIT License\nPermission is hereby GRANTED") and same("ISC License\n\na") != same("ISC License\n\nb")
    text, n = public({("a", "1"): ("MIT", ["Copyright A"], "MIT License\n\nDo it"), ("b", "2"): ("MIT", ["Copyright B"], "do it"), ("c", "3"): ("MIT", ["by C"], ""), ("d", "4"): ("ISC", [], "")})
    assert text.lower().count("do it") == 1 and "MIT: 3 parts" in text and "c 3\n    by C\n    (only names its licence)" in text and "d 4\n    (only names its licence)\n\nThe part brings no licence text" in text and n == {"parts": 4, "kinds": [["Others", 4]]}

    assert one("The Apache Software License, Version 2.0") == one("APACHE-2") == "Apache-2.0" and "not free software" in one("ML Kit Terms of Service") and one("Simplified BSD License") == "BSD"
    p = phone([["a:b", "1", "MIT", "A", "https://x"], ["a:c", "2", "MIT", "", "https://x"]]); assert "MIT: 2 parts\nhttps://x\n\na:b 1\n    by A\na:c 2" in p


if __name__ == "__main__":
    self_test()
    if len(sys.argv) == 3 and sys.argv[1] == "--server": (ROOT / "THIRD_PARTY_NOTICES").write_text(server(sys.argv[2])); sys.exit()
    known = ROOT / "mobile/android-parts.json"
    if len(sys.argv) == 3 and sys.argv[1] == "--android":
        rows = android(sys.argv[2]); known.write_text("[\n" + ",\n".join(" " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n"); print(f"{len(rows)} Android parts"); sys.exit()
    text, n = public(parts(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT)); rows = json.loads(known.read_text()); text += phone(rows); n["android"] = len(rows)
    (ROOT / "landing/public/licences.txt").write_text(text); (ROOT / "landing/src/content/licences.json").write_text(json.dumps(n, indent=1, ensure_ascii=False) + "\n"); print(f"{n['parts']} parts, {len(text) // 1000} kB")
