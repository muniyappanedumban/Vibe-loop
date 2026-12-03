"""Text that Postgres can't hold: a NUL character, or half of an emoji. In a text column it fails the save (a 500 for the person), inside a JSON value it is
stored but every later ->> and JSONB cast of that row fails. Each engine (db.make_engine) puts the replacement character there instead, for requests, file
names, imports and workers alike. Replaced and never left out: "ba<NUL>d" must not become a word that the word filter has already let through."""
import json, re
from sqlalchemy import event

BAD = re.compile(r"\\u0000|\\ud[89a-f]")      # in written JSON: a NUL, or any emoji (whole ones stay as they are)

def text(s: str) -> str:
    if "\x00" in s: s = s.replace("\x00", "\ufffd")
    if not s.isascii():
        try: s.encode()
        except UnicodeEncodeError: s = s.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")
    return s

def deep(v):
    if isinstance(v, str): return text(v)
    if isinstance(v, dict): return {text(k) if isinstance(k, str) else k: deep(x) for k, x in v.items()}
    return [deep(x) for x in v] if isinstance(v, (list, tuple)) else v

def dumps(v) -> str:
    s = json.dumps(v); return json.dumps(deep(v)) if BAD.search(s) else s

def _one(v): return text(v) if isinstance(v, str) else deep(v) if type(v) is list else v      # a list is one Postgres array, as in = ANY(:ids)

def _row(p):
    if isinstance(p, dict): return {k: _one(v) for k, v in p.items()}
    return type(p)(_one(v) for v in p) if type(p) in (list, tuple) else p

def guard(engine):
    @event.listens_for(engine, "before_cursor_execute", retval=True)
    def clean(conn, cursor, statement, params, context, many):
        if params: params = [_row(p) for p in params] if many else _row(params)
        return statement, params
    return engine
