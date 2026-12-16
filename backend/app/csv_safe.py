"""A spreadsheet runs a cell that starts like a formula. Names, towns and notes are typed by people, so such a cell gets a ' in front; numbers stay numbers, but not one with a plus: that is a phone number."""
def _num(v: str) -> bool:
    """A plain number like -12, 3.5 or -4%: a straight scan, no regex (CodeQL polynomial-redos)."""
    t = v[1:] if v[:1] == "-" else v
    if t.endswith("%"): t = t[:-1]
    whole, dot, frac = t.partition(".")
    return whole.isdigit() and whole.isascii() and (not dot or (frac.isdigit() and frac.isascii()))

def cell(v): return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") and not _num(v) else v
def row(r) -> list: return [cell(v) for v in r]
def sheet(rows) -> str:
    """The whole file, every cell made safe."""
    import csv, io
    f = io.StringIO(); csv.writer(f).writerows(row(r) for r in rows); return f.getvalue()


def as_asked(resp, fmt: str):
    """The same download as an Excel file when fmt is "xlsx": one place for every finance export (owner "OK all", 15 Dec)."""
    if fmt != "xlsx": return resp
    import csv, io, re
    from fastapi import Response
    from .lead_billing import _xlsx
    rows = list(csv.reader(io.StringIO(resp.body.decode("utf-8-sig")))) or [[""]]
    name = re.sub(r"\.csv(\"?)$", r".xlsx\1", resp.headers.get("content-disposition", 'attachment; filename="export.csv"'))
    return Response(_xlsx(rows[0], rows[1:], "Finance", numbers=True), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": name, "Cache-Control": "no-store"})
