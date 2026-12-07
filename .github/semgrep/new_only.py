"""Semgrep gate (R114): fail only on findings that are not in the baseline (accepted findings, each with a reason).
A finding's key is rule + file + its trimmed source lines. Semgrep OSS without a login reports lines as "requires login", so the lines are
read from the file itself (start..end line) — otherwise the key would be only rule + file and a second finding of the same rule in a
baselined file would pass. Keys are counted (a multiset): the n-th identical finding in a file is "<key>#n", so two identical lines can't
hide behind one entry. Usage: python new_only.py results.json baseline.json [--write]   (--write keeps every reason; new keys get TODO)"""
import json, os, sys
from collections import Counter


def lines_of(r, root="."):
    got = (r.get("extra", {}).get("lines") or "").strip()
    if got and got != "requires login": return " ".join(got.split())
    try:
        with open(os.path.join(root, r["path"]), errors="replace") as f: src = f.read().splitlines()
        return " ".join(" ".join(src[r["start"]["line"] - 1:r["end"]["line"]]).split())
    except (OSError, KeyError, IndexError): return "?"


def keys(results, root="."):
    """Each finding's key, with #n for the n-th identical one (n > 1)."""
    seen, out = Counter(), []
    for r in sorted(results, key=lambda r: (r["path"], r["start"]["line"], r["check_id"])):
        k = f"{r['check_id']}|{r['path']}|{lines_of(r, root)}"; seen[k] += 1
        out.append((k if seen[k] == 1 else f"{k}#{seen[k]}", r))
    return out


def check(results, baseline: dict, root=".") -> list:
    """The findings that are not in the baseline."""
    return [r for k, r in keys(results, root) if k not in baseline]


def write(results, path, root="."):
    try: old = json.load(open(path)); old = old if isinstance(old, dict) else dict.fromkeys(old, "TODO: justify")
    except (OSError, ValueError): old = {}
    by_file = {}                                    # reasons written when keys ended "|requires login" carry over to the same rule + file
    for k, why in old.items():                     # only the one-time migration of "requires login" keys (vibeloop5 LOW): any other new key gets TODO
        if k.endswith("|requires login"): rule, p, *_ = k.split("|"); by_file.setdefault(f"{rule}|{p}", why)
    new = {}
    for k, r in keys(results, root):
        new[k] = old.get(k) or by_file.get(f"{r['check_id']}|{r['path']}") or "TODO: justify"
    json.dump(dict(sorted(new.items())), open(path, "w"), indent=1)
    return new


if __name__ == "__main__":
    res = json.load(open(sys.argv[1]))["results"]
    if "--write" in sys.argv: print(f"baseline written: {len(write(res, sys.argv[2]))} findings"); sys.exit(0)
    base = json.load(open(sys.argv[2])); base = base if isinstance(base, dict) else dict.fromkeys(base, "")
    new = check(res, base)
    for r in new: print(f"::error file={r['path']},line={r['start']['line']}::{r['check_id']}: {r['extra'].get('message', '')[:200]}")
    print(f"semgrep: {len(res)} findings, {len(res) - len(new)} in the baseline, {len(new)} new")
    sys.exit(1 if new else 0)
