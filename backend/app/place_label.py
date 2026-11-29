"""Place labels never show coordinates (owner, 29 Nov): "Near 12.91, 77.56" on a public post reveals where someone is.
A label that looks like coordinates is replaced by the poster's city (profile), else "Nearby". The coarse point itself
is stored as before (it is never shown as text)."""
import re
COORD = re.compile(r"-?\d{1,3}\.\d+\s*,\s*-?\d{1,3}\.\d+")


def is_coord(label: str | None) -> bool:
    return bool(label and COORD.search(label))


def safe(label: str | None, user=None) -> str | None:
    """For storing / returning: keep a real place name; turn a coordinate label into the city or "Nearby"."""
    if not label: return label
    if not is_coord(label): return label
    city = (getattr(user, "city", "") or "").strip() if user is not None else ""
    return city[:80] if city and not is_coord(city) else "Nearby"


def shown(label: str | None) -> str | None:
    """For rendering stored posts: an old coordinate label is hidden (no label)."""
    return None if is_coord(label) else label
