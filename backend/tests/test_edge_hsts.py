"""Every public site block in the staging edge sends HSTS (R94 security evidence; vibeloop5 GAP 'no test for HSTS')."""
import pathlib
import re

CADDY = pathlib.Path(__file__).resolve().parents[2] / "deploy" / "staging" / "Caddyfile"


def site_blocks(text: str):
    lines, blocks, depth, start, name = text.splitlines(), [], 0, None, None
    for i, line in enumerate(lines):
        s = line.split("#", 1)[0].rstrip()
        if depth == 0 and s.endswith("{") and s.strip() != "{":
            name, start = s[:-1].strip(), i
        depth += s.count("{") - s.count("}")
        if depth == 0 and start is not None:
            blocks.append((name, "\n".join(lines[start:i + 1])))
            start = None
    return blocks


def test_every_site_block_sets_hsts():
    blocks = site_blocks(CADDY.read_text())
    assert len(blocks) >= 3, blocks
    for name, body in blocks:
        m = re.search(r'header\s+Strict-Transport-Security\s+"max-age=(\d+)', body)
        assert m, f"{name} has no HSTS"
        assert int(m.group(1)) >= 15552000, f"{name} HSTS max-age under 180 days"
