"""Writes the copies of the live engines' list (app/engines27.py) that the app, the admin page and the Feature Center read. Run from the repository's root after changing an engine; tests/test_engines27.py checks them."""
import json, re, sys
sys.path.insert(0, "backend/app"); import engines27 as E  # noqa: E402
SAME = "// Written by backend/scripts/live_lists.py from backend/app/engines27.py (tests/test_engines27.py checks they are the same): "
d = {k: {"id": i, "own": []} for k, i, *_ in E.ENGINES}
for k, s, c, _l, kind, de, _h, m, by in E.OPTIONS:
    d[k]["own"].append({"s": s, "c": c, "t": kind, "def": de} | ({"min": m["min"], "max": m["max"], "by": by} if kind == "int" else {"options": m["options"]} if kind == "enum" else {}))
c = E.CLIP
open("mobile/src/lib/liveEngines.data.ts", "w").write(SAME + "the live engines and what each does until the admin says otherwise.\nexport const LIVE = " + json.dumps(d, indent=1, ensure_ascii=False) + " as const;\nexport const CLIP = " + json.dumps({"s": c[0], "def": c[2], "min": c[3], "max": c[4]}) + " as const;\n")
rows = ",\n".join("    " + json.dumps({"k": e[0], "n": 0, "needs": e[4], "own": [o[1] for o in E.OPTIONS if o[0] == e[0]]}) for e in E.ENGINES)
open("admin/src/engineListLive.ts", "w").write(SAME + "the live photos, as one group of the engines page.\nimport type { EngineRow } from './engineList';\nexport const LIVE_GROUPS: [string, EngineRow[]][] = [\n  [\"Live photos\", [\n" + rows + "]]];\n")
p = "backend/app/data/switch_lines.json"; t = open(p).read(); have = json.loads(t)
for k, v in E.LINES.items():
    if have.get(k) == v: continue
    line = f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}'
    if k in have: t, n = re.subn(rf'^  "{k}": \{{"name".*?\}}(?=,?$)', lambda _m: line, t, flags=re.M); assert n == 1, k
    else: t = t.rstrip()[:-1].rstrip() + ",\n" + line + "\n}\n"
json.loads(t); open(p, "w").write(t)
p = "mobile/src/lib/sectionSwitches.ts"; t = open(p).read()
def gate(m):
    own = m[1].split("|"); return "Engines: ['" + "|".join(own + [k for k in E.NEW_KEYS if k not in own and k not in E.IN_PLACE]) + "']"
t, n = re.subn(r"Engines: \['([\w|]+)'\]", gate, t); assert n == 1; open(p, "w").write(t)
