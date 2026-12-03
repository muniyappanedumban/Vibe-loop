"""A spreadsheet runs a cell that starts like a formula. Names, towns and notes are typed by people, so such a cell gets a ' in front; numbers stay numbers, but not one with a plus: that is a phone number."""
import re
_NUM = re.compile(r"-?\d+(\.\d+)?%?\Z")

def cell(v): return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") and not _NUM.match(v) else v
def row(r) -> list: return [cell(v) for v in r]
