"""Does the server send what each page of the admin panel reads? Every read of the panel is asked once, with every part switched on, and the answer is compared with the fields
the page's own code expects (admin/scripts/panel-reads.mjs). Fails when an address does not exist, a list or a group of fields is missing, or the server breaks: that page would
break too. A single missing word or number is only told. (26 Dec: the RAJI page was open for staff, and half of the server's change was not there.)

On a throwaway database with the sample data only, in backend/:   ENV=dev python scripts/panel_reads.py reads.json
It only reads. The switches are put on in this process, nothing is saved."""
import json, os, re, sys
from collections import Counter
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

GAP = "\x01"; ID = ("id", "key", "handle", "name", "slug", "k")
TRY = ("2026-11", "2026-11-30", "2026", "2026-H1", "2026-Q1", "2026-27", "home", "MH", "A", "1")      # for a part of the question with a pattern: the first that fits it
SAY = {"month": "2026-11", "year": "2026", "upiId": "riya@okaxis"}


def wrong(want: dict, v, at: str = "") -> list:
    """[(what is wrong, does the page break)] of one answer."""
    k, here = want["k"], at or "the answer"
    if k == "any": return []
    if v is None: return [] if want.get("none") or want.get("opt") else [(f"{here} is null", k != "plain")]
    if k == "plain": return [(f"{here} is a {type(v).__name__}, one word or number expected", True)] if isinstance(v, (dict, list)) else []
    if not isinstance(v, list if k == "list" else dict): return [(f"{here} is a {type(v).__name__}, {'a list' if k == 'list' else 'fields'} expected", True)]
    if k in ("list", "record"): return sorted({x for y in (v if k == "list" else list(v.values()))[:30] for x in (wrong(want["of"], y, at + ("[]" if k == "list" else "{}")) if "of" in want else [])})
    out = []
    for name, f in want["has"].items():
        way = f"{at}.{name}" if at else name
        if name in v: out += wrong(f, v[name], way)
        elif not f.get("opt") and not f.get("none"): out.append((f"{way} is missing", f["k"] not in ("plain", "any")))
    return out


def first_id(v, deep: int = 0) -> str | None:
    """The first id in an answer, for the pages about one person, order or paper."""
    if isinstance(v, dict):
        if deep and (own := next((v[k] for k in ID if isinstance(v.get(k), (str, int)) and not isinstance(v.get(k), bool)), None)) is not None: return str(own)
        return next((i for x in v.values() if isinstance(x, (list, dict)) and (i := first_id(x, deep + 1))), None)
    return next((i for x in v if (i := first_id(x, deep + 1))), None) if isinstance(v, list) else None


def choice(name: str, v) -> str | None:
    """The first choice for a part of the question, out of an answer that lists them: brand, out of {"brands": {"one": "One"}}."""
    has = v.get(name + "s") if isinstance(v, dict) else None
    return next(iter(has), None) if isinstance(has, dict) else (str(has[0]) if isinstance(has[0], (str, int)) else first_id(has)) if isinstance(has, list) and has else None


def address(path: str) -> str:
    """The panel joins a whole question to some addresses ('/admin/audit' + '?q=…'): that is no part of the address."""
    return re.sub(rf"(?<=[\w{GAP}]){GAP}+$", "", path)


def better(path: str, errors) -> str:
    """The server said which part of the question it can't read (422), and what it takes: ask like that."""
    u = urlsplit(path); q = dict(parse_qsl(u.query, keep_blank_values=True))
    for e in errors if isinstance(errors, list) else []:
        if len(e.get("loc", [])) < 2 or e["loc"][0] != "query": continue
        name, kind, c = str(e["loc"][1]), e["type"], e.get("ctx") or {}; pattern = c.get("pattern", ""); words = re.findall(r"'([^']+)'", e.get("msg", ""))
        if kind in ("literal_error", "enum") and words: q[name] = words[0]
        elif kind == "string_pattern_mismatch": q[name] = m[1] if (m := re.search(r"\((?:\?:)?([A-Za-z0-9_-]+)[|)]", pattern)) else next((t for t in TRY if re.search(pattern, t)), "home")
        elif kind == "less_than_equal": q[name] = str(int(c["le"]))
        elif name in SAY: q[name] = SAY[name]
        elif re.search("int|float|greater", kind): q[name] = str(max(7, int(c.get("ge", 0) or 0)))
        else: q[name] = "true" if "bool" in kind else "2026-11-30" if "date" in kind else "usr_riya" if re.search("user|person|id$", name, re.I) else "riya"
    return u.path + "?" + urlencode(q)


def self_test():
    want = {"k": "object", "has": {"items": {"k": "list", "of": {"k": "object", "has": {"id": {"k": "plain"}, "note": {"k": "plain", "opt": True}}}}, "by": {"k": "record", "of": {"k": "plain"}}, "n": {"k": "plain"}}}
    assert wrong(want, {"items": [{"id": 1}, {"id": "b", "note": None}], "by": {"a": 1}, "n": 0}) == []
    assert wrong(want, {"items": [{}], "by": None}) == [("items[].id is missing", False), ("by is null", True), ("n is missing", False)] and wrong(want, [])[0][1] and wrong(want, {"items": {}, "by": {}, "n": {}}) == [("items is a dict, a list expected", True), ("n is a dict, one word or number expected", True)]
    assert first_id({"total": 3, "items": [{"id": 7}]}) == "7" and first_id({"id": "top"}) is None and first_id([{"on": True, "key": "x"}]) == "x"
    assert choice("brand", {"brands": {"one": "One"}}) == "one" and choice("brand", {"brands": ["a"]}) == "a" and choice("brand", {"brands": [{"id": "z"}]}) == "z" and choice("brand", {}) is None
    assert address(f"/admin/audit{GAP}") == "/admin/audit" and address(f"/admin/users/{GAP}{GAP}") == f"/admin/users/{GAP}" and address(f"/admin/users/{GAP}/x") == f"/admin/users/{GAP}/x"
    assert better("/a?x=", [{"loc": ["query", "x"], "type": "literal_error", "msg": "Input should be 'day' or 'week'"}]) == "/a?x=day" and better("/a", [{"loc": ["query", "m"], "type": "string_pattern_mismatch", "ctx": {"pattern": r"^\d{4}-\d{2}$"}}]) == "/a?m=2026-11" and better("/a", [{"loc": ["query", "userId"], "type": "missing"}]) == "/a?userId=usr_riya"


def main(file: str) -> int:
    if os.environ.get("ENV") not in ("dev", "test") or not re.search(r"@(localhost|127\.0\.0\.1)[:/]", os.environ.get("DATABASE_URL", "")): sys.exit("Only on a throwaway database on this computer (ENV=dev)")
    sys.path.insert(0, os.getcwd())
    from fastapi.testclient import TestClient
    from app.cache import cache
    from app.main import app
    from app.config_resolver import BASE
    from app.ratelimit import limiter
    for k, v in BASE["features"].items():      # after the server is loaded: most parts name their switch while loading
        if v is False: BASE["features"][k] = True
    c = TestClient(app, raise_server_exceptions=False); head = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "admin@vibeloop.app", "password": os.environ["SEED_PASSWORD"]}).json()["token"]}; put_on = set()

    def ask(path: str) -> tuple:
        """(status, answer). A part that is still closed names its switch: it is put on and asked again."""
        for _ in range(12):
            r = c.get(path, headers=head); off = r.headers.get("x-switch-off")
            if r.status_code == 429: limiter.reset()
            elif r.status_code == 422 and (new := better(path, r.json().get("detail"))) != path: path = new
            elif r.status_code >= 400 and off and off not in put_on: put_on.add(off); BASE["features"][off] = True; cache.clear()
            else: break
        return r.status_code, r.json() if "json" in r.headers.get("content-type", "") else None

    with open(file, encoding="utf-8") as f: reads = json.load(f)
    got: dict[str, tuple] = {}; pages: dict[str, list] = {}; no_id = bad = told = 0
    gets = [p for p, ways in app.openapi()["paths"].items() if "get" in ways]; there = re.compile("|".join(re.sub(r"\\\{.*?\\\}", "[^/]+", re.escape(p)) for p in gets))
    for r in sorted(reads, key=lambda r: GAP in r["path"].split("?")[0]):      # the lists first: the pages about one thing take their id from them
        path, _, q = r["path"].partition("?"); path = address(path); left = re.findall(rf"([^&=]+)={GAP}(?=&|$)", q); q = re.sub(rf"&?[^&=]*={GAP}(?=&|$)|{GAP}", "", q).strip("&")
        fits = [path] if there.fullmatch(path.replace(GAP, "1")) else [p for p in gets if re.fullmatch("[^/{}]+".join(map(re.escape, path.split(GAP))), p)]      # "/admin/quality/" + one of a few words
        if not fits: bad += 1; print(f"::error file={r['at'].split(':')[0]}::{r['at']} {path.replace(GAP, '…')}: the server has no such address")
        for path in fits:
            if GAP in path:
                up = path.split(GAP)[0].rstrip("/"); own = None
                while up.count("/") > 1 and not own: own = next((i for p, (s, v) in got.items() if s == 200 and urlsplit(p).path in (up, up + "/list") and (i := first_id(v))), None) or ("usr_riya" if "/users" in up else None); up = up.rsplit("/", 1)[0]
                if not own: no_id += 1; continue
                path = path.replace(GAP, quote(own, safe=""))
            p = path + ("?" + q if q else "")
            if p not in got: got[p] = ask(p)
            if got[p][0] == 200 and any(b for _, b in wrong(r["shape"], got[p][1])) and (more := {n: v for n in left if (v := choice(n, got[p][1]))}):      # the page always sends a brand; without one the answer is the list of brands
                p += ("&" if q else "?") + urlencode(more); got[p] = got.get(p) or ask(p)
            pages.setdefault(p, []).append(r)
    for p, rs in pages.items():
        status, v = got[p]
        if status >= 500: bad += 1; print(f"::error file={rs[0]['at'].split(':')[0]}::{rs[0]['at']} {p}: the server broke ({status})")
        for r in rs if status == 200 else ():
            for what, breaks in wrong(r["shape"], v):
                bad += breaks; told += not breaks; print(f"::{'error' if breaks else 'warning'} file={r['at'].split(':')[0]}::{r['at']} {p}: {what}")
    print("::group::Said no: not compared"); [print(got[p][0], p, rs[0]["at"], str(got[p][1])[:120]) for p, rs in pages.items() if got[p][0] != 200]; print("::endgroup::")
    n = Counter(s for s, _ in got.values()); print(f"{len(got)} addresses of the panel asked: {n[200]} answered, {len(got) - n[200]} said no {dict(n)}; {no_id} need something the sample data has not. {bad} would break a page, {told} words or numbers missing")
    if n[200] < 300: sys.exit("too few answers: this check is not looking at the panel")
    return 1 if bad else 0


if __name__ == "__main__": self_test(); sys.exit(main(sys.argv[1]))
