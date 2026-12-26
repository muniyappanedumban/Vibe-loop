"""Makes app/data/raji_care_sorter.json, the second look of raji_care: LoopVib's own small counting sorter, learned from tests/raji_care_lines.py and texts of the app. No download, no outside service.
  backend/.venv/bin/python scripts/make_care_sorter.py [--check]      (from backend/). --check: five times, a fifth is held back; nothing is written"""
import glob, json, math, os, random, re, sys
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [HERE, os.path.join(HERE, "tests")]
import raji_care_lines as L
from app import raji_care as K

KEEP = 14_000

def rows() -> tuple[list, list, list]:
    bad = [x for n in dir(L) if n.endswith("CARE") for x in getattr(L, n)]; near = [x for n in dir(L) if n.endswith("HARMLESS") for x in getattr(L, n)]; seen = set()
    def walk(x):
        if isinstance(x, str) and " " in x and 8 < len(x) < 160 and not re.search("[\u0980-\u0b7f\u0c00-\u0fff\u0600-\u06ff]", x): seen.add(x)
        for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else (): walk(v)
    for p in sorted(glob.glob(os.path.join(HERE, "app", "**", "*.json"), recursive=True)):
        if "raji_care" not in p and "raji_topics" not in p:
            with open(p, encoding="utf-8") as f: walk(json.load(f))
    app = sorted(x for x in seen if not K._look(K.plain(x), x)); random.Random(5).shuffle(app); app.sort(key=lambda x: len(x) > 40)      # the short ones first: a short text is mistaken most easily
    return sorted(set(bad)), sorted(set(near)), app

def fit(data: list) -> tuple[dict, float]:
    P = [(K.pieces(K.usual(K.plain(x))), y) for x, y in data]; n: dict = {}
    for p, _ in P:
        for a in p: n[a] = n.get(a, 0) + 1
    at = {a: i for i, a in enumerate(sorted(a for a, c in n.items() if c > 1))}; w = np.zeros(len(at)); b = -1.0; heavy = min(3, len(P) / 2 / sum(y for _, y in P)); order = np.random.default_rng(1)
    D = [(np.array([at[a] for a in p if a in at], int), math.sqrt(len(p) or 1), y) for p, y in P]
    for turn in range(12):
        for i in order.permutation(len(D)):
            ix, q, y = D[i]; z = b + w[ix].sum() / q; g = 1 / (1 + math.exp(-max(-30, min(30, z)))) - y; st = 0.6 / (1 + 0.4 * turn) * (heavy if y else 1)
            w[ix] -= st * g / q + st * 0.0005 * w[ix]; b -= st * 0.1 * g
    top = sorted(at, key=lambda a: -abs(w[at[a]]))[:KEEP]; return {a: round(float(w[at[a]]), 2) for a in sorted(top)}, round(float(b), 3)

if __name__ == "__main__":
    bad, near, app = rows()
    if "--check" in sys.argv:
        data = [(x, 1) for x in bad] + [(x, 0) for x in near] + [(x, 0) for x in app[:6000]]; random.Random(2).shuffle(data); out = []; far = []
        for f in range(5):
            k, b = fit([r for i, r in enumerate(data) if i % 5 != f]); out += [(K.weigh(x, k, b), y, x) for i, (x, y) in enumerate(data) if i % 5 == f]
            if not f: far = [K.weigh(x, k, b) for x in app[6000:14000]]
        N = set(near)
        for th in (1, 1.5, 2, 2.25, 2.5, 3): print(th, "caught", round(sum(s > th for s, y, _ in out if y) / len(bad), 3), "look-alikes", round(sum(s > th for s, _, x in out if x in N) / len(near), 3), "app texts", sum(s > th for s in far), "of", len(far))
    else:
        data = [(x, 1) for x in bad] + [(x, 0) for x in near] + [(x, 0) for x in app[:6000]]; k, b = fit(data)
        for _ in range(3):      # what it still mistakes is shown to it again
            data += [(x, 0) for x in near + app if K.weigh(x, k, b) > 1.5]; k, b = fit(data)
        with open(K.SECOND, "w", encoding="utf-8") as f: json.dump({"b": b, "k": k}, f, ensure_ascii=False, separators=(",", ":"))
        print(len(k), os.path.getsize(K.SECOND))
