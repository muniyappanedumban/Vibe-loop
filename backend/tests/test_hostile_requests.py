"""What an attacker sends first (owner's text of 26 Dec, S11): a quote attack, a script, a zero byte, a number no table can hold, an address header of their own.
Each rule is checked on the whole code or on every address, so a new route or a new query is covered on the day it is written."""
import ast, pathlib, re
from urllib.parse import quote, urlencode
import pytest
from app import ratelimit
from app.main import app

APP = pathlib.Path(ratelimit.__file__).parent; REPO = APP.parents[1]
WORDS = "\x00' OR 1=1 --<script>alert(1)</script>%_\\"
HUGE = "99999999999999999999"      # above 2**63: no whole-number column holds it
# Not asked here: answers that never end (streams), files, and addresses that ask another server.
SKIP = re.compile(r"stream|/events$|/sse|/live/|download|/media/|/hls/|/print-file/")


def _kinds(s: dict) -> set:
    return {k for x in s["anyOf"] for k in _kinds(x)} if "anyOf" in s else {s.get("type", "string")}


def _asks():
    """Every read address of the API with a hostile value in every place that takes one."""
    for path, ops in app.openapi()["paths"].items():
        op = ops.get("get"); ps = (op or {}).get("parameters", [])
        if not op or SKIP.search(path) or not any(p["in"] in ("query", "path") for p in ps): continue
        val = lambda p: HUGE if _kinds(p["schema"]) & {"integer", "number"} else "true" if _kinds(p["schema"]) == {"boolean"} else WORDS
        url = path
        for p in ps:
            if p["in"] == "path": url = url.replace("{%s}" % p["name"], quote(val(p), safe=""))
        q = {p["name"]: val(p) for p in ps if p["in"] == "query"}
        yield path, url + ("?" + urlencode(q) if q else "")


def test_no_read_address_breaks_on_hostile_words_and_numbers(client, admin):
    asks = list(_asks()); assert len(asks) > 600, len(asks); bad = []
    for path, url in asks:
        try: r = client.get(url, headers=admin)
        except Exception as e:      # the test client passes a fault of the server on; every address is asked all the same
            if getattr(e, "name", "") != "cv2": bad.append(f"{type(e).__name__} {path}: {str(e)[:90]}")      # cv2 is in the server's image; a computer without it can't draw that one QR
            continue
        if r.status_code >= 500 and r.status_code != 503: bad.append(f"{r.status_code} {path}")      # 503: a part that is off or has no key, in its own words
        if "<script>alert(1)" in r.text and "html" in r.headers.get("content-type", ""): bad.append(f"runs a script: {path}")
    assert not bad, bad


@pytest.mark.parametrize("url", ["/towns?offset=" + HUGE, "/admin/reports?offset=" + HUGE, "/me/likes?cursor=" + HUGE, "/admin/lawful/" + "b" * 300])
def test_what_no_table_can_hold_is_refused_in_words(client, admin, url):
    """These answered 500 until 26 Dec. One rule in main.py (_too_large) now answers for every address."""
    r = client.get(url, headers=admin); assert r.status_code == 422 and "too large" in r.json()["detail"], r.text


def test_a_date_outside_any_calendar_is_refused(client, admin):
    r = client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": "9999-12-31", "amount": 100}]}); assert r.status_code == 422, r.text


# ---- SQL: values always travel beside the text (bound), never inside it. The few texts that are put together are named here with what goes into them.
BUILT = {
    "gst.py:freeze_sellers": "one of our own fixed queries, the values bound",
    "jobs.py:_ask": "three fixed lock commands of the same file",
    "server_bridge.py:_write": "one fixed INSERT joined from constants at import (_INSERT_SQL: the database clock expression), the values bound",
    "server_bridge.py:sweep": "the same for the DELETE of old rows (_SWEEP_SQL), the values bound",
    "kvutil.py:kv_by": "a namespace and a field name written in our code (the value is compared as a bound one)", "kvutil.py:kv_ms_col": "the same",
    "ledger.py:creator_lock": "wait or don't wait: two fixed texts", "media_closing.py:counts": "a fixed number of milliseconds",
    "models.py:": "the conditions of partial indexes", "plan_extras.py:seat_rows": "the text of a partial index", "post_upgrade.py:backfill_last_at": "one fixed command",
    "routes_analytics.py:retention": "one of our own fixed queries, the dates bound", "routes_bi.py:overview": "int(start) and a constant",
    "routes_trust.py:erase_steps": "table and column names of our own list, the person bound", "routes_trust.py:raw": "fixed queries of the same function, the person bound",
    "routes_vitals.py:_backlogs": "table names of the list above it", "search_all.py:_posts": "the conditions of two partial indexes, the words searched for are bound",
    "shop_late_desk.py:late": "a field name written in our code", "studio_jobs.py:_where": "a field name of a fixed choice (Literal)",
}


def _put_together(a: ast.AST) -> bool:
    if isinstance(a, ast.JoinedStr): return any(isinstance(v, ast.FormattedValue) for v in a.values)
    if isinstance(a, ast.BinOp): return _put_together(a.left) or _put_together(a.right) or not all(isinstance(x, (ast.Constant, ast.BinOp, ast.JoinedStr)) for x in (a.left, a.right))
    return not isinstance(a, ast.Constant)


def built_sql() -> set:
    """file:function for each SQL text that is not one fixed text: text(), literal_column() (as imported from sqlalchemy, under any name) and exec_driver_sql()."""
    out = set()
    for f in APP.rglob("*.py"):
        s = f.read_text()
        if not re.search(r"import[^\n]*\b(?:text|literal_column)\b|exec_driver_sql", s): continue
        tree = ast.parse(s)
        mine = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("sqlalchemy") for a in n.names if a.name in ("text", "literal_column")}
        def walk(n, fn):
            for c in ast.iter_child_nodes(n):
                if isinstance(c, ast.Call) and c.args and _put_together(c.args[0]):
                    if (isinstance(c.func, ast.Name) and c.func.id in mine) or (isinstance(c.func, ast.Attribute) and c.func.attr == "exec_driver_sql"): out.add(f"{f.relative_to(APP).as_posix()}:{fn}")
                walk(c, c.name if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn)
        walk(tree, "")
    return out


def test_sql_is_put_together_only_at_the_named_places():
    now = built_sql()
    assert not (now - set(BUILT)), f"SQL text that is not fixed: bind the value (:name) or name the place here with what goes into it: {sorted(now - set(BUILT))}"
    assert not (set(BUILT) - now), f"no longer there, remove: {sorted(set(BUILT) - now)}"


# ---- a foreign website cannot act for a person who is signed in
def test_a_sign_in_is_never_a_cookie(client, admin):
    """A browser adds cookies to a request another site starts; it never adds our Authorization header. So no route may read or set a cookie, and answers never allow them across sites."""
    uses = [f"{f.name}: {m[0]}" for f in APP.rglob("*.py") for m in re.finditer(r"set_cookie\(|\.cookies\b|\bCookie\(|allow_credentials\s*=\s*True", f.read_text())]
    assert not uses, uses
    tok = admin["Authorization"].split()[1]
    for name in ("Authorization", "token", "session", "vibeloop.admin.token"):
        assert client.get("/admin/me/permissions", headers={"cookie": f"{name}={tok}"}).status_code == 401
    r = client.options("/me", headers={"origin": "https://evil.example", "access-control-request-method": "GET", "access-control-request-headers": "authorization"})
    assert "access-control-allow-credentials" not in r.headers


# ---- one person cannot look like thousands
@pytest.mark.parametrize("hops,sent,seen", [
    (1, "203.0.113.9", "203.0.113.9"), (1, "1.1.1.1, 2.2.2.2, 203.0.113.9", "203.0.113.9"), (2, "1.1.1.1, 203.0.113.9, 10.0.0.4", "203.0.113.9"), (2, "203.0.113.9", "203.0.113.9"), (1, " , ", "testclient")])
def test_the_callers_own_address_header_is_not_believed(monkeypatch, hops, sent, seen):
    from starlette.requests import Request
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True); monkeypatch.setattr(ratelimit, "TRUST_PROXY_HOPS", hops)
    ask = lambda hs: Request({"type": "http", "headers": [(b"x-forwarded-for", h.encode()) for h in hs], "client": ("testclient", 1)})
    assert ratelimit.client_ip(ask([sent])) == seen
    if sent.count(",") + 1 >= hops and sent.strip(" ,"): assert ratelimit.client_ip(ask(["9.9.9.9", sent])) == seen      # the caller's own one sent as a header before ours
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", False); assert ratelimit.client_ip(ask([sent])) == "testclient"


# ---- text of a person never becomes a part of a page
RAW = {
    "admin/src/App.tsx": 1,      # a VibeMoji drawn from a number (vibemojiSvg(id: number))
    "web/src/exporters.ts": 1,      # the page to print: every value goes through escXml (web/test)
}


def test_raw_html_stands_only_at_the_named_places():
    now = {}
    for part in ("admin/src", "web/src", "landing/src"):
        for f in (REPO / part).rglob("*.ts*"):
            n = len(re.findall(r"dangerouslySetInnerHTML|\.(?:inner|outer)HTML\s*=[^=]|insertAdjacentHTML|document\.write\(", f.read_text(errors="ignore")))
            if n: now[str(f.relative_to(REPO))] = n
    assert now == RAW, "text of a person must be shown as text; name a new place here with the reason"
