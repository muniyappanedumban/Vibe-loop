#!/usr/bin/env python3
"""EM-26-008: generate the navigation registry from the app code. Writes docs/registers/NAVIGATION_REGISTRY.csv.
Re-run after changes:  python3 scripts/gen_navigation_registry.py

Columns: route, kind (root | tab-glow | tab-hush | stack | addon), needs (the switch passed to needs(...), if any), extras
(title + module + flag when the route is listed in Glow/Hush Extras), callers (files that navigate to it), calls.
Every stack route is also wrapped in gate(route), so it can be turned off in Admin → Screen Switches.
Parsed with regular expressions, so it reads the code as written. A route reached through a computed name is not counted
as a caller. Routes with no callers and no Extras entry are listed as `orphan?` so they can be checked."""
import csv, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOB = os.path.join(ROOT, "mobile")
rd = lambda p: open(os.path.join(MOB, p), encoding="utf-8").read()


def keys_of(body: str):
    """Top-level keys of a JS object literal body: `Name`, `Name: x`, `...SPREAD` skipped."""
    depth, cur, out = 0, "", []
    for ch in body:
        if ch in "({[": depth += 1
        elif ch in ")}]": depth -= 1
        if ch == "," and depth == 0: out.append(cur); cur = ""
        else: cur += ch
    out.append(cur)
    res = []
    for part in out:
        part = re.sub(r"//[^\n]*", "", part).strip()
        m = re.match(r"([A-Za-z_]\w*)\s*(?::\s*(.*))?$", part, re.S)
        if m and not part.startswith("..."): res.append((m.group(1), m.group(2) or ""))
    return res


def block(src: str, start: str):
    i = src.index(start); j = src.index("{", i) + 1; d = 1; k = j
    while d:
        d += {"{": 1, "}": -1}.get(src[k], 0); k += 1
    return src[j:k - 1]


def main():
    app = rd("App.tsx"); rows = {}
    for k in re.findall(r'<Stack\.Screen name="(\w+)"', app): rows[k] = {"route": k, "kind": "root", "needs": ""}
    for name, kind in (("SOCIAL_TABS", "tab-glow"), ("CHAT_TABS", "tab-hush")):
        for k, _ in keys_of(block(app, f"const {name}")): rows[k] = {"route": k, "kind": kind, "needs": ""}
    for k, v in keys_of(block(app, "const STACK")):
        m = re.search(r"needs\(\s*'([^']+)'", v)
        rows.setdefault(k, {"route": k, "kind": "stack", "needs": m.group(1) if m else ""})
    ex = os.path.join(MOB, "src/screens/extras"); idx = rd("src/screens/extras/index.ts")
    addon = set()
    for f in sorted(os.listdir(ex)):
        if re.fullmatch(r"B\d+\.tsx", f):
            s = open(os.path.join(ex, f), encoding="utf-8").read()
            if "export const SCREENS" in s: addon |= {k for k, _ in keys_of(block(s, "export const SCREENS"))}
    for m in re.finditer(r"(?:Object\.assign\(ADDON_SCREENS,|ALL\.map\(b => b\.SCREENS\),)\s*\{([^}]*)\}", idx): addon |= {k for k, _ in keys_of(m.group(1))}
    for k in addon: rows.setdefault(k, {"route": k, "kind": "addon", "needs": ""})
    extras = {}
    for f in sorted(os.listdir(ex)):
        s = open(os.path.join(ex, f), encoding="utf-8").read()
        for m in re.finditer(r"route:\s*'(\w+)',\s*title:\s*'([^']*)'.*?module:\s*'(\w+)',\s*flag:\s*'([^']*)'", s):
            extras[m.group(1)] = f"{m.group(2)} ({m.group(3)}, {m.group(4)})"
    callers = {}
    nav = re.compile(r"""(?:navigate|push|replace|go|open)\(\s*['"]([A-Z]\w+)['"]""")
    for d, _, fs in os.walk(os.path.join(MOB, "src")):
        for f in fs:
            if not f.endswith((".ts", ".tsx")): continue
            p = os.path.join(d, f); rel = os.path.relpath(p, MOB)
            for r in nav.findall(open(p, encoding="utf-8").read()): callers.setdefault(r, {}).setdefault(rel, 0); callers[r][rel] += 1
    out = []
    for k in sorted(rows, key=lambda x: (rows[x]["kind"], x)):
        c = callers.get(k, {}); r = rows[k]
        r.update(extras=extras.get(k, ""), callers=" ".join(sorted(c)), calls=sum(c.values()))
        r["status"] = "ok" if (c or r["extras"] or r["kind"].startswith("tab") or r["kind"] == "root") else "orphan?"
        out.append(r)
    dst = os.path.join(ROOT, "docs/registers/NAVIGATION_REGISTRY.csv")
    with open(dst, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["route", "kind", "needs", "status", "extras", "calls", "callers"]); w.writeheader(); w.writerows(out)
    unk = sorted(set(callers) - set(rows))
    print(f"{len(out)} routes ({sum(r['kind'].startswith('tab') for r in out)} tabs), {sum(r['status']=='orphan?' for r in out)} orphan?, {len(unk)} navigated names with no route: {' '.join(unk[:40])}")


if __name__ == "__main__": main()
