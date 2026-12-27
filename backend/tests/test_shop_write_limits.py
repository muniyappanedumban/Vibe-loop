"""Every route of the shop and home services that writes carries a limit per person (ratelimit.write_limit), unless only staff (perm / owner_only) or a
business's own API key (shop_keys) may call it. Read from the source, so it names the function; vibeloop5, 27 Dec (38 routes had none)."""
import pathlib, re
APP = pathlib.Path(__file__).resolve().parents[1] / "app"
ROUTE = re.compile(r'@router\.(post|put|patch|delete)\(("[^"]+")[^\n]*\n(?:@[^\n]*\n)*def (\w+)\(([^\n]*)')
STAFF = re.compile(r'Depends\((perm\(|owner_only|OPS|STAFF|ADMIN|BA\.api_key)')

def test_every_shop_write_has_a_limit_or_is_staff_only():
    bare = []
    for p in sorted(APP.glob("*.py")):
        if not p.name.startswith(("shop_", "home_", "routes_shop")): continue
        for m in ROUTE.finditer(p.read_text()):
            sig = m.group(4)
            if "write_limit(" in sig or "Depends(WRITE)" in sig or STAFF.search(sig): continue
            bare.append(f"{p.name}:{m.group(3)} {m.group(1).upper()} {m.group(2)}")
    assert not bare, f"writes without a per-person limit: {bare}"
