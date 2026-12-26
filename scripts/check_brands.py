#!/usr/bin/env python3
"""Fails when another company's brand, or a name borrowed from another app, is in user-visible text (owner rule, 29 Nov 2026).

  python3 scripts/check_brands.py              check the working tree
  python3 scripts/check_brands.py --ref SHA    check a commit without checking it out
  python3 scripts/check_brands.py --new SHA    only what is new since that commit: fails for the app, the web app, the website and the store texts, a warning elsewhere
  python3 scripts/check_brands.py --self-test  prove the checker can fail

Reads the RAW source: mobile lexText changes words only at run time, so a word it would replace still counts here.
Looks at string literals and JSX/HTML text (not comments, docstrings, import lines or identifiers). Images, PDFs and
screenshots can't be read by it. ALLOW is short and every entry has a reason; add to it only with the owner's agreement."""
import ast, io, json, re, subprocess, sys, tarfile

BRANDS = r"instagram|insta|facebook|whats\s?app|snapchat|tik\s?tok|you\s?tube|twitter|telegram|linkedin|pinterest|reddit|discord|bereal|wechat|netflix|spotify|soundcloud|jiosaavn|saavn|gaana|shazam|canva|figma|capcut|tinder|bumble|hinge|clubhouse|twitch|patreon|onlyfans|tumblr|quora|sharechat|zomato|swiggy|uber|ola cabs|paytm|phonepe|google pay|gpay|amazon pay|polaroid|photoshop|imessage|facetime|skype|viber|snapstreak|fb messenger|meta platforms|meta\s*/|meta import|x \(twitter\)"
BORROWED = r"Snaps?|SNAPS?|Reels?|Story Highlights|Tweets?|Retweets?|Bitmoji|Boomerang|Subreddit|Shorts|Moments"   # capitalised: used as a feature name. "Stories" is our own plain word since 13 Dec (backend/app/data/plain_names.json)
B, N = re.compile(rf"(?<![\w.@/-])(?:{BRANDS})(?![\w])", re.I), re.compile(rf"(?<![\w.@/#-])(?:{BORROWED})(?![\w:(.=-])")
LIFEREEL = re.compile(r"Life ?Reels?(?![a-z])")
LOWER = re.compile(r"(?<![\w.@/#-])snaps?(?![\w:(.=/-]|\s+(?:to the|into|it)\b)")   # a sentence, not a key or CSS
ROOTS = ("mobile/", "admin/", "web/", "landing/", "backend/app/", "docs/booklets/", "docs/help", "store/", "scripts/make-booklets")
EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".py", ".html", ".json", ".md", ".txt", ".xml", ".svg", ".strings")
SKIP = re.compile(r"(^|/)(node_modules|dist|tests?|__tests__|migrations)/|lock\.json$|tsconfig|^mobile/scripts/|^mobile/README|/README")
ALLOW = [  # (path regex, text regex, reason)
    (r"^mobile/src/lib/lexicon\.ts$|^backend/app/.*lexicon", r".", "the list of words to replace; never shown as is"),
    (r"^backend/app/addons/routes_addons_b11\.py$|^mobile/src/screens/extras/B11\.tsx$", r"spotify|youtu|soundcloud|saavn|gaana|apple", "links to music services a person pins themselves"),
    (r"^(backend/app/public_site\.py|landing/|web/)", r"twitter:(card|title|description|image|site)", "link-preview meta tags, a web standard name"),
    (r"^admin/|^backend/app/(providers|routes_integrations|integrations|pay_methods|payouts)", r"razorpay|cashfree|payu|paytm|phonepe|google pay|gpay", "payment processors, admin and legal only"),
    (r"^THIRD_PARTY|licen[cs]e", r".", "licences"),
    (r"^backend/app/studio_fx\.py$", r"^polaroid$|^style: polaroid, film, border or split2$", "API value of the photo-frame style; the error names the accepted values"),
    (r"^backend/app/v2common\.py$", r"^none,warm,cool,", "LENS_KEYS: stored lens keys, never shown"),
    (r"^backend/app/data/catalog10k\.txt$", r"^Stories\|", "catalogue key: item ids depend on it"),
    (r"^mobile/src/(navigation/routes\.ts|chat/screens/(Chats|Me)\.tsx|screens/Money\.tsx)$", r"^LifeReel$", "the LifeReel screen's route name"),
    (r"^mobile/src/(screens/(Create|Loops)\.tsx|lib/templateLabel\.ts)$", r"^Shorts$", "stored Loop template value; shown through templateLabel as Flicks"),
    (r"^(mobile|admin|landing)/src/", r"^(Vibe Moments|Sound Moments\|.*|Voice Moments\|.*|Moments that .*)$", "ordinary English (decided 29 Nov)"),
    (r"^admin/src/store\.ts$", r"^spotify$", "stored connector key; shown with a neutral label"),
    (r"^landing/docs/", r"WhatsApp", "internal deployment notes"),
]


def js_strings(src):
    """(line, text) for string literals and JSX text; comments skipped."""
    i, n, line, depth = 0, len(src), 1, []
    out, text_from = [], None
    while i < n:
        ch = src[i]
        if ch == "\n": line += 1; i += 1; continue
        if src.startswith("//", i) and (i == 0 or src[i - 1] != ":"):
            i = src.find("\n", i); i = n if i < 0 else i; continue
        if src.startswith("/*", i):
            j = src.find("*/", i); j = n if j < 0 else j + 2; line += src.count("\n", i, j); i = j; continue
        if ch in "'\"`":
            prev = src[i - 1] if i else " "
            if ch == "'" and prev.isalpha(): i += 1; continue            # an apostrophe in JSX text
            j, start = i + 1, line
            while j < n and src[j] != ch:
                if src[j] == "\\": j += 1
                elif src[j] == "\n" and ch != "`": break
                j += 1
            s = src[i + 1:j]; line += s.count("\n"); out.append((start, re.sub(r"\$\{[^}]*\}", " ", s) if ch == "`" else s)); i = j + 1; continue
        i += 1
    src = re.sub(r"/\*.*?\*/", lambda m: " " if "\n" not in m[0] else "\n" * m[0].count("\n"), src, flags=re.S)   # a comment after a JSX tag is not text
    for m in re.finditer(r">([^<>{}=;()]*[A-Za-z][^<>{}=;()]*)(?=[<{])", src): out.append((src.count("\n", 0, m.start(1)) + 1, m[1]))
    for m in re.finditer(r"\}([^<>{}=;()\n]*[A-Za-z]{3}[^<>{}=;()\n]*)<", src): out.append((src.count("\n", 0, m.start(1)) + 1, m[1]))
    return out


def py_strings(src):
    t = ast.parse(src); doc = set()
    for x in ast.walk(t):
        if isinstance(x, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and x.body and isinstance(x.body[0], ast.Expr) and isinstance(x.body[0].value, ast.Constant): doc.add(id(x.body[0].value))
    return [(x.lineno, x.value) for x in ast.walk(t) if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in doc]


def json_strings(src):
    out = []
    def walk(v):
        if isinstance(v, str): out.append(v)
        elif isinstance(v, dict): [walk(x) for x in v.values()]
        elif isinstance(v, list): [walk(x) for x in v]
    walk(json.loads(src)); return [(0, s) for s in out]      # the line is looked up for a finding only: line_of
def line_of(src, s): return next((i for i, l in enumerate(src.split("\n"), 1) if json.dumps(s, ensure_ascii=False)[1:-1] in l), 1)


def strings(path, src):
    if path.endswith(".py"): return py_strings(src)
    if path.endswith(".json"): return json_strings(src)
    if path.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs")): return js_strings(src)
    return list(enumerate(re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), src, flags=re.S).split("\n"), 1))


IDENT = re.compile(r"^[a-z0-9_./:$?&=#@-]*$|^[A-Z][A-Za-z0-9]*(?:/|\.)\S*$")


def hits(path, src):
    out = []
    for line, s in strings(path, src):
        if re.fullmatch(r"app\.[\w.]+", s): continue      # the name of an app text; people see the text itself, which is checked
        key = bool(re.fullmatch(r"\S+", s)) and bool(re.search(r"[./_:]|[a-z][A-Z]", s))    # a path, key or route, not words
        found = [m[0] for m in B.finditer(s) if not (key and not re.search(r"https?:", s)) and not (s == m[0] and s.islower() and path.endswith((".ts", ".tsx", ".py")) and s in ("polaroid",))]
        if not key: found += [m[0] for m in N.finditer(s)] + [m[0] for m in LIFEREEL.finditer(s)]
        elif '/' not in s: found += [m[0] for m in LIFEREEL.finditer(s)]
        if ' ' in s.strip() and not key: found += [m[0] for m in LOWER.finditer(s)]
        for f in found:
            if not any(re.search(p, path) and re.search(t, s, re.I) for p, t, _ in ALLOW): out.append((path, line or line_of(src, s), f, " ".join(s.split())[:110]))
    return out


def git(*a): return subprocess.run(["git", *a], capture_output=True, check=True).stdout


def check(ref=None):
    top = git("rev-parse", "--show-toplevel").decode().strip()
    files = git("-C", top, *(["ls-tree", "-r", "--name-only", ref] if ref else ["ls-files", "-co", "--exclude-standard"])).decode().split("\n")
    tar = tarfile.open(fileobj=io.BytesIO(git("-C", top, "archive", ref, *sorted({f.split("/")[0] for f in files if f.startswith(ROOTS)})))) if ref else None      # all files at once
    out, n = [], 0
    for f in files:
        if not f.startswith(ROOTS) or not f.endswith(EXT) or SKIP.search(f): continue
        try: src = (tar.extractfile(f).read().decode() if ref else open(f"{top}/{f}", encoding="utf-8").read())
        except (FileNotFoundError, KeyError, AttributeError): continue      # deleted, or a link
        n += 1
        try: out += hits(f, src)
        except (SyntaxError, ValueError) as e: out.append((f, 0, "UNREADABLE", f"{type(e).__name__}: cannot check this file"))
    if n < 50: raise SystemExit(f"only {n} files read: the checker is not looking at the app")
    return n, sorted(set(out))


def fresh(old, now):
    """(finding, does it fail): what was not there before. The same words in another file or line are not new."""
    had = {(w, s) for _, _, w, s in old}
    return [(x, x[0].startswith(("mobile/", "web/", "landing/", "store/"))) for x in now if (x[2], x[3]) not in had]


def self_test():
    bad = [("mobile/a.tsx", "<Text>Share to Instagram</Text>"), ("mobile/a.tsx", "const t = 'Send a Snap';"), ("mobile/a.tsx", "<Text>{n} Shorts</Text>"),
           ("backend/app/a.py", 'x = "Open WhatsApp"'), ("backend/app/a.py", 'x = f"{n} Reels today"'), ("mobile/app.json", '{"d": "Like TikTok"}'), ("landing/i.html", "<p>Better than Facebook</p>"),
           ("mobile/a.tsx", "const a = `My LifeReel ${x}`;"), ("mobile/a.tsx", "<Row title=\"Polaroid\" />"), ("admin/a.ts", "label: 'Meta / Instagram import'"), ("mobile/a.tsx", "// don't\nconst t = 'Beat Snap';"),
           ("backend/app/a.py", 'f = f"LifeReel-{u}"'), ("backend/app/a.py", 'x = "Of your snap"'), ("mobile/a.tsx", "<Text>Tap a snap to open</Text>")]
    good = [("mobile/a.tsx", "// like Instagram\nconst t = 'Hi';"), ("mobile/a.tsx", "$t('app.screens.LifeReel.of_dreams_done', 'of {x} dreams done')"), ("mobile/a.tsx", "import x from './Reels';"), ("backend/app/a.py", '"""Like Snapchat."""\nx = 1'), ("mobile/a.tsx", "<Text>Zaps and Blinks</Text>"), ("mobile/a.tsx", "<View /> /* like Snaps */ <View />"),
            ("mobile/a.tsx", "nav('StoriesScreen'); const metadata = { meta: 1 };"), ("landing/i.html", '<meta name="twitter:card" content="x">'), ("mobile/a.tsx", "const k = 'polaroid';"), ("mobile/a.tsx", "<Text>Oops, a snapshot of super lovers</Text>"), ("mobile/a.tsx", "const t = 'Clips snap to the beat'; const k = 'snap';")]
    was = [("mobile/a.tsx", 1, "Snap", "Send a Snap")]; assert fresh(was, [("mobile/b.tsx", 9, "Snap", "Send a Snap"), ("web/a.tsx", 1, "Snap", "Snap"), ("backend/app/a.py", 1, "Reel", "Reel")]) == [(("web/a.tsx", 1, "Snap", "Snap"), True), (("backend/app/a.py", 1, "Reel", "Reel"), False)]
    err = [f"MISSED {p}: {s}" for p, s in bad if not hits(p, s)] + [f"FALSE ALARM {p}: {s} {hits(p, s)}" for p, s in good if hits(p, s)]
    print("\n".join(err) or f"self-test ok: {len(bad)} caught, {len(good)} left alone"); return 1 if err else 0


if __name__ == "__main__":
    if "--self-test" in sys.argv: sys.exit(self_test())
    if "--new" in sys.argv:
        if self_test(): sys.exit(1)
        rows = fresh(check(sys.argv[sys.argv.index("--new") + 1])[1], check()[1])
        for (p, l, w, s), stop in rows: print(f"::{'error' if stop else 'warning'} file={p},line={l}::{p}:{l}: another company's name or word, {w!r}, in: {s}. Use our own word (docs/NAMING_LEXICON.md)")
        print(f"{len(rows)} new"); sys.exit(any(stop for _, stop in rows))
    ref = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else None
    n, out = check(ref)
    for p, l, w, s in out: print(f"{p}:{l}: {w!r} in: {s}")
    print(f"{len(out)} finding(s) in {n} files"); sys.exit(1 if out else 0)
