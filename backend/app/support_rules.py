"""R67 support rules: staff-made rules that tag, route or prioritise a new support ticket. They extend the Vibe Desk routing list (support_desk.py).
A rule can only add tags, pick a department and raise the priority. It can't close, refund, ban or write to anyone, and it never sees a Speak Up report.
A ticket that sounds like danger, self-harm or a child at risk skips every rule: urgent, no department, marked for a person first.
Switch: features.supportRules (OFF: the routing list works as before; tags, priorities and the danger check do nothing)."""
import re
from .config_resolver import BASE

BASE["features"].setdefault("supportRules", False)
# The ticket text is also read without punctuation. Too many matches cost a look by a person; a miss only leaves the ticket in the normal queue.
DANGER = re.compile(
    r"suicid|self ?harm|(kill|hurt|harm|cut)(ing)? (myself|himself|herself|themselves)|end (my|his|her|their) life|want(s|ed)? to die|better off dead"
    r"|child (abuse|porn|safety|sexual)|csam|groom(ed|ing)|paedo|pedo(ph|f)|molest|underage|(abus|touch|threaten|blackmail)\w* (a|my|the|our) (child|kid|son|daughter|minor)"
    r"|\brap(e|ed|ing|ist)\b|sextort|(nude|naked|intimate|private) (photo|pic|image|video)|blackmail|death threat|(kill|hurt|attack|stalk)\w* (me|us)\b|trafficking|kidnap"
    r"|khud ?kushi|aatma ?hatya|atma ?hatya|jaan se maar|marna chaht|आत्महत्या|खुदकुशी|जान से मार|मरना चाहत|बलात्कार|बाल शोषण|अपहरण", re.I)


def danger(text: str) -> bool:
    return bool(DANGER.search(text) or DANGER.search(" ".join(re.findall(r"[^\W_]+", text))))


def _hits(r: dict, category: str, module: str, text: str) -> bool:
    return r.get("on") is not False and (not r.get("category") or r["category"] == category) and (not r.get("module") or r["module"] == module) \
        and (not r.get("keyword") or r["keyword"].lower() in text.lower())


def apply(rules: list[dict], category: str, module: str, text: str) -> dict:
    """What the rules say about one new ticket: {personFirst} or {department, tags, high}."""
    if danger(text): return {"personFirst": True, "department": None, "tags": [], "high": False}
    hit = [r for r in rules if _hits(r, category, module, text)]
    return {"personFirst": False, "department": next((r["department"] for r in hit if r.get("department")), None),
            "tags": sorted({t for r in hit for t in r.get("tags") or []}), "high": any(r.get("priority") == "high" for r in hit)}


def words(r: dict) -> str:
    """One rule as the audit log shows it."""
    when = [f"{k}={r[k]}" for k in ("category", "module", "keyword") if r.get(k)]
    then = [f"department={r['department']}" if r.get("department") else "", f"priority={r['priority']}" if r.get("priority") else "", f"tags={'+'.join(r['tags'])}" if r.get("tags") else ""]
    return f"{'' if r.get('on', True) else '(off) '}{' '.join(when) or 'any ticket'} -> {' '.join(x for x in then if x)}"


def changes(old: list[dict], new: list[dict]) -> list[tuple[str, str]]:
    a, b = [words(r) for r in old], [words(r) for r in new]
    out = [("removed", x) for x in a if x not in b] + [("added", x) for x in b if x not in a]
    return out or ([("reordered", "the same rules in another order")] if a != b else [])
